# Installing Corel MCP for Windows (for AI agents)

Corel MCP for Windows is a local stdio MCP server that controls a licensed CorelDRAW
installation on the same Windows PC. It is Windows-only; there is no macOS/Linux or
remote/HTTPS version. The preview executable is unsigned — use only a build the user
trusts, and remind the user to keep backups of drawings before edits.

## Steps

1. Download the portable ZIP from the newest release at
   https://github.com/Asaad-Siddiqui/corel-mcp/releases — under Assets, the file starts
   with `Corel-MCP-Windows-` and ends with `.zip`. No GitHub sign-in is needed.
2. Extract the whole folder to a permanent location and open `CorelMcp.exe` once.
   Requires Windows x64 and .NET Framework 4.8. No Python installation is needed.
3. Start CorelDRAW and confirm the app shows the connected version.
4. Add a local stdio MCP server named `corel-desktop` to the client's MCP settings:
   command = full path to `CorelMcp.exe`, args = `["--stdio"]`. The app's
   **Copy config** button generates this entry for Claude Desktop, Cursor, VS Code
   and Codex. Merge it into existing config; preserve other servers.
5. Reconnect/restart the client, then verify by calling `corel_status` (connected
   CorelDRAW version and window), `design_guide` with topic `overview`, and
   `list_open_documents`. No open documents is a valid result. Verify the intended
   drawing before allowing edits.
