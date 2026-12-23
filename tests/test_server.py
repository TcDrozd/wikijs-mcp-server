"""Runs every tool against a small stand-in for Wiki.js.

The stand-in checks each request against the parts of the Wiki.js 2 schema used here,
so a query with a wrong field or type fails the test.
"""
import asyncio
import json

import httpx
import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError
from graphql import build_schema, graphql_sync

from mcp_server import wiki
from mcp_server.server import mcp

SCHEMA = build_schema("""
scalar Date
type Query { pages: PageQuery }
type Mutation { pages: PageMutation }
type PageQuery {
  search(query: String!, path: String, locale: String): PageSearchResponse!
  single(id: Int!): Page
  singleByPath(path: String!, locale: String!): Page
}
type PageMutation {
  create(content: String!, description: String!, editor: String!, isPublished: Boolean!, isPrivate: Boolean!,
    locale: String!, path: String!, tags: [String]!, title: String!): PageResponse
  update(id: Int!, content: String, description: String, isPrivate: Boolean, isPublished: Boolean,
    publishEndDate: Date, publishStartDate: Date, scriptCss: String, scriptJs: String,
    tags: [String], title: String): PageResponse
  delete(id: Int!): DefaultResponse
}
type PageResponse { responseResult: ResponseStatus!, page: Page }
type DefaultResponse { responseResult: ResponseStatus }
type ResponseStatus { succeeded: Boolean!, message: String }
type PageSearchResponse { results: [PageSearchResult]!, totalHits: Int! }
type PageSearchResult { id: String!, title: String!, description: String!, path: String! }
type PageTag { tag: String! }
type Page {
  id: Int!, path: String!, title: String!, description: String!, content: String!, updatedAt: Date!
  isPublished: Boolean!, isPrivate: Boolean!, publishStartDate: Date!, publishEndDate: Date!
  scriptCss: String, scriptJs: String, tags: [PageTag]!
}
""")

OK = {"succeeded": True, "message": "done"}
REFUSED = {"succeeded": False, "message": "This page does not exist."}


class FakeWiki:
    """Keeps pages in memory. Like Wiki.js, an update clears any setting it is not given."""

    def __init__(self):
        self.pages = {7: {
            "id": 7, "path": "homelab/backups", "title": "Backups", "description": "What runs when",
            "content": "Nightly.", "updatedAt": "2026-01-01", "isPublished": True, "isPrivate": False,
            "publishStartDate": "", "publishEndDate": "", "scriptCss": ".x{}", "scriptJs": "",
            "tags": [{"tag": "homelab"}],
        }}

    def search(self, _info, query, **_):
        found = [{**p, "id": str(p["id"])} for p in self.pages.values() if query.lower() in p["title"].lower()]
        return {"results": found, "totalHits": len(found)}

    def single(self, _info, id):
        return self.pages.get(id)

    def singleByPath(self, _info, path, locale):
        for page in self.pages.values():
            if page["path"] == path:
                return page
        raise ValueError("This page does not exist.")

    def create(self, _info, tags, **fields):
        page = {"id": 8, "updatedAt": "", "publishStartDate": "", "publishEndDate": "",
                "tags": [{"tag": t} for t in tags], **fields}
        self.pages[8] = page
        return {"responseResult": OK, "page": page}

    def update(self, _info, id, tags=(), isPublished=False, scriptCss="", **fields):
        self.pages[id].update(fields, tags=[{"tag": t} for t in tags], isPublished=isPublished, scriptCss=scriptCss)
        return {"responseResult": OK, "page": self.pages[id]}

    def delete(self, _info, id):
        return {"responseResult": OK if self.pages.pop(id, None) else REFUSED}

    def answer(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        result = graphql_sync(SCHEMA, body["query"], {"pages": self}, variable_values=body["variables"])
        return httpx.Response(200, json=result.formatted)


@pytest.fixture
def fake(monkeypatch):
    fake = FakeWiki()
    real_client = httpx.AsyncClient
    monkeypatch.setattr(wiki.Config, "WIKIJS_URL", "http://wiki.test")
    monkeypatch.setattr(
        wiki.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(fake.answer), **kw)
    )
    return fake


def call(tool, **arguments):
    async def run():
        async with Client(mcp) as client:
            return (await client.call_tool(tool, arguments)).data
    return asyncio.run(run())


def test_offers_the_five_tools():
    async def names():
        async with Client(mcp) as client:
            return {tool.name for tool in await client.list_tools()}
    assert asyncio.run(names()) == {"search_pages", "get_page", "create_page", "update_page", "delete_page"}


def test_search_and_read(fake):
    assert call("search_pages", query="back")["results"][0]["path"] == "homelab/backups"
    page = call("get_page", path="/homelab/backups")
    assert (page["content"], page["tags"]) == ("Nightly.", ["homelab"])


def test_create(fake):
    page = call("create_page", path="homelab/ups", title="UPS", content="# UPS", tags=["power"])
    assert page == {"id": 8, "path": "homelab/ups", "title": "UPS"}
    assert fake.pages[8]["tags"] == [{"tag": "power"}]


def test_update_changes_only_the_content(fake):
    before = dict(fake.pages[7])
    call("update_page", id=7, content="Hourly.")
    assert fake.pages[7] == {**before, "content": "Hourly."}


def test_delete(fake):
    assert call("delete_page", id=7) == {"deleted": 7}
    assert fake.pages == {}


def test_failures_reach_the_model(fake):
    with pytest.raises(ToolError, match="does not exist"):
        call("get_page", path="nope")
    with pytest.raises(ToolError, match="no page with ID 99"):
        call("update_page", id=99, content="x")
    with pytest.raises(ToolError, match="refused: This page does not exist"):
        call("delete_page", id=99)
