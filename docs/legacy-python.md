# Python compatibility server 0.2.3

Keep this entry point if you already rely on Python sessions or specialized legacy tools. New desktop installations can use [Corel MCP for Windows](https://github.com/Asaad-Siddiqui/corel-mcp/blob/main/docs/user-guide.md) directly. No LLM API key is required for the local MCP server.

## Local installation

From the repository root on Windows, use Python 3.11 or newer with compatible pywin32 wheels. The following commands use Python 3.12 and do not require activating a shell environment.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -u server\server.py --transport stdio
```

The last command waits for a client on stdin. Close that test process before configuring the client. See [JSON configuration](claude_desktop_config.example.json). Substitute the absolute locations of both files.

## Version 26 and COM discovery

Default `COREL_ATTACH_POLICY=existing_only` only looks for a running automation object. Some releases can be visible on screen while `GetActiveObject` returns `MK_E_UNAVAILABLE`. Try the exact registered ProgID first. When it is acceptable for CorelDRAW to start or bind another instance, change only that server's policy to `attach_or_launch`. The following optional Codex configuration illustrates the version 26 case. Replace the paths. Do not add the same table twice.

```toml
[mcp_servers.coreldraw_live]
command = 'C:\Tools\corel-mcp\.venv\Scripts\python.exe'
args = ['-u', 'C:\Tools\corel-mcp\server\server.py', '--transport', 'stdio']

[mcp_servers.coreldraw_live.env]
PYTHONUNBUFFERED = "1"
FASTMCP_SHOW_SERVER_BANNER = "false"
COREL_TOOL_PROFILE = "compact"
COREL_CORELDRAW_APP_NAME = "CorelDRAW.Application.26"
COREL_ATTACH_POLICY = "attach_or_launch"
```

Keep top-level TOML settings above these tables. Restart the client. Verify `corel_status` and `list_open_documents` before attaching. Check `version`, `connection_method`, `window_handle`, exact path and active page. If the wrong instance answers, stop before editing. The version 26 check uses a simulated COM object in automated tests. Live verification here used 24.5.0.731.

## Compact tool contract

- The default `compact` profile registers 15 tools and attaches lazily. Call `corel_status`, then `list_open_documents` and `attach_open_document` with `name_or_path` or `attach_active_document`. Use `create_new_document` for a blank drawing. Keep the returned `session_id`.
- Call `inspect_document`. Python results use `success`, `data` and `error`. The drawing is under `data.result` and the revision under `data.revision`. Bounds are top-left millimetres. `document_unit`, `document_unit_id`, `modified`, `editable_text`, font family, size, linked frames and overflow provide additional context. Unknown properties may be null.
- `list_fonts` accepts `query`, `offset` and `limit`. It always uses CorelDRAW's available families. Use one returned name as `font_family`. Python has no `source` argument or Windows specimen renderer.
- `apply_operations` takes `session_id`, `expected_revision`, `label` and up to 250 operations. Supported operations include `shape.create_rectangle`, `shape.move`, `shape.resize`, `shape.set_bounds`, `shape.rotate`, `shape.delete`, `text.create_frame`, `text.set_content`, `text.set_style`, `fill.set_rgb`, `fill.set_cmyk`, `outline.set`, `outline.none` and `page.append`. Supply a positive `stroke_mm` and RGB or CMYK component array for an outline. Guard story changes with `expected_text`. Changes apply to the whole story. Check the result before using `undo_last_edit` or `redo_last_edit`.
- `render_preview` requires an absolute PNG destination. `save_document_as` requires a fresh absolute CDR path by default. It passes Corel-created save options and updates the session path only after verification. Use `save_current_document` for an intentional in-place save. `export_document` writes PDF, DXF, SVG, PNG or JPEG. `detach_document` leaves the drawing open.
- `COREL_TOOL_PROFILE=legacy` adds older active-document utilities, some with extra dependencies from `requirements-all.txt`. These helpers do not all enforce compact session restrictions. Use a disposable copy. The title-block helper requires an unused output path.

A timeout can mean the operation is still finishing. Check the drawing and filesystem before retrying. The Python fingerprint is a partial change detector. Do not mix human and automated writers. See [troubleshooting](troubleshooting.md) and [manual verification](MANUAL_TEST_PLAN.md).
