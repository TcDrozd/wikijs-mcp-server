# Wiki.js MCP server

Lets an MCP client, such as Claude Desktop or Cursor, work with the pages of a Wiki.js 2 wiki.

| Tool | What it does |
|---|---|
| `search_pages` | Finds pages by text |
| `get_page` | Reads one page by its path |
| `create_page` | Creates a published Markdown page |
| `update_page` | Replaces a page's content, and keeps its title, tags and publishing settings |
| `delete_page` | Deletes a page |

Whoever uses the server gets the access its API key has. To rule out edits, create the key in Wiki.js with read permissions only.

## Set up

You need Python 3.11 or later, and an API key from **Administration > API Access** in Wiki.js.

```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt
cp .env.example .env   # then fill in WIKIJS_URL and WIKIJS_API_KEY
```

Then add it to your client's MCP settings, with your own path:

```json
{
  "mcpServers": {
    "wikijs": {
      "command": "/path/to/wikijs-mcp-server/venv/bin/python",
      "args": ["-m", "mcp_server.server"],
      "env": { "PYTHONPATH": "/path/to/wikijs-mcp-server" }
    }
  }
}
```

The client starts the server itself and talks to it over stdin and stdout. There is no port to open.

To use Docker instead, see the command in `docker/docker-compose.yml`. Inside the container, `localhost` is the container, so set `WIKIJS_URL` to an address it can reach.

## Test

```bash
venv/bin/pip install -r requirements-dev.txt
venv/bin/python -m pytest
```

The tests run every tool against a small stand-in for Wiki.js, so they need no wiki.

## License

MIT
