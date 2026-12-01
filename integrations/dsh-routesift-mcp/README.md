# routesift-mcp

Configuration-only [DeepSeek Harness](https://…) bundle that registers the local
RouteSift dashboard as a stdio MCP server via the built-in
`@deepseek-ai/dsh-mcp-client` plugin.

## What it does

Starts `routesift/mcp_server.py` with the repo's virtualenv Python and points it
at the local dashboard at `http://127.0.0.1:18765`. No environment variables are
needed — the endpoint is passed as `--url` in `args`, so DSH's scrubbing of
`KEY|PASSWORD|SECRET|TOKEN` and `DSH_*` variables does not affect it.

| Tool | Mode | Purpose |
| --- | --- | --- |
| `get_review_context` | read-only | Totals, sampling coverage, top unreviewed candidates |
| `list_review_candidates` | read-only | Paged targets by volume or recency |
| `get_domain_detail` | read-only | Timeline, policies and matched rules for one host/IP |
| `list_decisions` | read-only | Existing decisions and notes |
| `save_decision` | **writes** | Upsert a decision; refreshes loaded Mihomo providers |
| `undo_decision` | **writes** | Delete a decision by id; refreshes loaded Mihomo providers |

Tools appear to the agent as `mcp__routesift__<tool>`.

## Requirements

- RouteSift running locally on port 18765 (`launchctl list | grep -i routesift`).
- MCP dependencies installed into the venv:

  ```sh
  .venv/bin/python -m pip install -r requirements-mcp.txt
  ```

## Install

```sh
# from the profile, or through the plugin panel
plugin_manager install_bundle target=/Users/jaye/Documents/workspace/RouteSift/integrations/dsh-routesift-mcp
```

The directory is **linked** into the profile, not copied, so edits to
`cordis.patch.yml` take effect without reinstalling.

## Verify

```sh
.venv/bin/python tests/test_mcp.py          # protocol-level end-to-end
```

Then check `list_mcp_resources(server: "routesift")` returns
`serverInfo: RouteSift`.

## Caveat

`mcp__*` tools are fixed before a session's first turn, so a session that was
already running when the bundle was installed will not see them. **Open a new
session** to use the tools. Also: if the dashboard is stopped, the tools are
simply unavailable; `failOnStartupError: false` keeps DSH itself healthy.

⚠️ `save_decision` / `undo_decision` change stored routing conclusions and
trigger a Mihomo rule-provider refresh. Use them only for decisions the user
explicitly asked for.