# Connect your AI client

Use **Copy config** in the Windows app. It supplies the actual absolute path on this computer. Copy only the new server entry into an existing configuration. Preserve existing servers, user preferences and top-level settings. If a Corel entry already exists, inspect its command first. Reconnect the client after editing.

| Client | Where to put the generated entry |
| --- | --- |
| Claude Desktop | Choose Claude Desktop. Use its developer settings to open `claude_desktop_config.json`. Merge under `mcpServers` and restart Claude Desktop. |
| Cursor | Choose Cursor. Merge under `mcpServers` in the trusted project's `.cursor/mcp.json` and enable the server. |
| VS Code | Choose VS Code. Merge under `servers` in the project's `.vscode/mcp.json`. Start the MCP server. |
| Codex | Choose Codex TOML. Put the new server table after existing top-level options in `config.toml` and start a fresh session. |
| Other local clients | Add a stdio server named `corel-desktop`. The command is the full path to `CorelMcp.exe` and the sole argument is `--stdio`. Use project scope if supported. |

### Standard JSON

Replace the path with your own. JSON needs doubled backslashes. A client that presents separate command and argument fields needs the plain path and the single argument, without JSON quotes.

```json
{
  "mcpServers": {
    "corel-desktop": {
      "command": "C:\\Tools\\CorelMcp\\CorelMcp.exe",
      "args": ["--stdio"]
    }
  }
}
```

### Codex TOML

```toml
[mcp_servers.corel_desktop]
command = 'C:\Tools\CorelMcp\CorelMcp.exe'
args = ["--stdio"]
```

TOML keys belong to the most recent table. Keep global settings such as `notify` above the server table. Avoid duplicate tables. The app can also generate a TOML double-quoted path with escaped backslashes.

### Verify

Ask the agent to call `corel_status` and `design_guide` with topic `overview`. Verify the connected version and window, then ask for `list_open_documents`. Tool names may have a client-specific prefix. No open documents is valid. If the client only accepts a URL, it cannot launch this desktop server directly.

The desktop entry does not use Python environment options. See [Python compatibility](legacy-python.md) for that server. Never share sessions or use both to edit the same drawing concurrently.
