"""Wiki.js MCP server: search, read, create, update and delete pages."""
from fastmcp import FastMCP

from . import wiki
from .config import Config
from .utils import get_logger

logger = get_logger()
mcp = FastMCP("Wiki.js", version="0.2.0")

READS = {"readOnlyHint": True}
ADDS = {"readOnlyHint": False, "destructiveHint": False}
REPLACES = {"readOnlyHint": False, "destructiveHint": True}


@mcp.tool(annotations=READS)
async def search_pages(query: str) -> dict:
    """Search the wiki. Returns each match's ID, path, title and description."""
    return await wiki.search(query)


@mcp.tool(annotations=READS)
async def get_page(path: str) -> dict:
    """Read one page by its path, such as homelab/backups. Includes its content and ID."""
    return await wiki.get(path)


@mcp.tool(annotations=ADDS)
async def create_page(
    path: str, title: str, content: str, description: str = "", tags: list[str] | None = None
) -> dict:
    """Create a published page. Write the content in Markdown."""
    logger.info("Creating %s", path)
    return await wiki.create(path, title, content, description, tags or [])


@mcp.tool(annotations=REPLACES)
async def update_page(id: int, content: str) -> dict:
    """Replace a page's whole content. Read the page first, and send back everything you want to keep."""
    logger.info("Updating page %s", id)
    return await wiki.update(id, content)


@mcp.tool(annotations=REPLACES)
async def delete_page(id: int) -> dict:
    """Delete a page by its ID."""
    logger.info("Deleting page %s", id)
    return await wiki.delete(id)


def main() -> None:
    if not Config.WIKIJS_URL or not Config.WIKIJS_API_KEY:
        raise SystemExit("Set WIKIJS_URL and WIKIJS_API_KEY in .env first.")
    mcp.run()


if __name__ == "__main__":
    main()
