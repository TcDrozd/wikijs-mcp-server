"""The five Wiki.js 2 page operations the tools use, over its GraphQL API."""
import httpx
from fastmcp.exceptions import ToolError

from .config import Config

SEARCH = """
query ($query: String!, $locale: String!) {
  pages { search(query: $query, locale: $locale) {
    results { id path title description }
    totalHits
  } }
}"""

GET = """
query ($path: String!, $locale: String!) {
  pages { singleByPath(path: $path, locale: $locale) {
    id path title description content updatedAt tags { tag }
  } }
}"""

CREATE = """
mutation ($path: String!, $title: String!, $content: String!, $description: String!, $tags: [String]!, $locale: String!) {
  pages { create(
    path: $path, title: $title, content: $content, description: $description, tags: $tags, locale: $locale,
    editor: "markdown", isPublished: true, isPrivate: false
  ) {
    responseResult { succeeded message }
    page { id path title }
  } }
}"""

SETTINGS = """
query ($id: Int!) {
  pages { single(id: $id) {
    title description isPublished isPrivate publishStartDate publishEndDate scriptCss scriptJs tags { tag }
  } }
}"""

UPDATE = """
mutation (
  $id: Int!, $content: String!, $title: String!, $description: String!, $tags: [String]!,
  $isPublished: Boolean!, $isPrivate: Boolean!, $publishStartDate: Date, $publishEndDate: Date,
  $scriptCss: String, $scriptJs: String
) {
  pages { update(
    id: $id, content: $content, title: $title, description: $description, tags: $tags,
    isPublished: $isPublished, isPrivate: $isPrivate,
    publishStartDate: $publishStartDate, publishEndDate: $publishEndDate,
    scriptCss: $scriptCss, scriptJs: $scriptJs
  ) {
    responseResult { succeeded message }
    page { id path title }
  } }
}"""

DELETE = """
mutation ($id: Int!) {
  pages { delete(id: $id) { responseResult { succeeded message } } }
}"""


async def _ask(request: str, /, **variables) -> dict:
    """Send one request and return the answer under `pages`. Failures become messages the model can read."""
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                f"{Config.WIKIJS_URL}/graphql",
                json={"query": request, "variables": variables},
                headers={"Authorization": f"Bearer {Config.WIKIJS_API_KEY}"},
            )
        answer = response.json()
    except httpx.RequestError as error:
        raise ToolError(f"Could not reach Wiki.js: {type(error).__name__}") from error
    except ValueError as error:
        raise ToolError(f"Wiki.js did not answer with JSON (HTTP {response.status_code})") from error

    if errors := answer.get("errors"):
        raise ToolError(f"Wiki.js: {errors[0].get('message', 'unknown error')}")
    if not answer.get("data"):
        raise ToolError(f"Wiki.js sent no data (HTTP {response.status_code})")
    return answer["data"]["pages"]


def _checked(outcome: dict) -> dict:
    """Wiki.js reports a refused change inside a successful response, so look for it."""
    result = outcome["responseResult"]
    if not result["succeeded"]:
        raise ToolError(f"Wiki.js refused: {result['message']}")
    return outcome


def _tags(page: dict) -> list[str]:
    return [tag["tag"] for tag in page["tags"] if tag]


async def search(query: str) -> dict:
    return (await _ask(SEARCH, query=query, locale=Config.WIKIJS_LOCALE))["search"]


async def get(path: str) -> dict:
    page = (await _ask(GET, path=path.strip("/"), locale=Config.WIKIJS_LOCALE))["singleByPath"]
    if not page:
        raise ToolError(f"There is no page at {path}")
    return {**page, "tags": _tags(page)}


async def create(path: str, title: str, content: str, description: str, tags: list[str]) -> dict:
    answer = await _ask(
        CREATE, path=path.strip("/"), title=title, content=content, description=description, tags=tags,
        locale=Config.WIKIJS_LOCALE,
    )
    return _checked(answer["create"])["page"]


async def update(page_id: int, content: str) -> dict:
    # Wiki.js treats a setting left out of an update as cleared: the page would lose
    # its tags and be unpublished. Read the current settings and send them back.
    page = (await _ask(SETTINGS, id=page_id))["single"]
    if not page:
        raise ToolError(f"There is no page with ID {page_id}")
    answer = await _ask(UPDATE, **{**page, "tags": _tags(page), "id": page_id, "content": content})
    return _checked(answer["update"])["page"]


async def delete(page_id: int) -> dict:
    _checked((await _ask(DELETE, id=page_id))["delete"])
    return {"deleted": page_id}
