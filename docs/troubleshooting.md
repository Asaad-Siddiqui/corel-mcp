# Troubleshooting

## The AI cannot see any tools

Check the executable is extracted, still at the configured path and opens normally. Use `--stdio` exactly once in the argument list. A launch with no arguments opens the UI and does not speak the stdio protocol. Reconnect the client after an update. If the catalog still looks old, detach active sessions, close the older host and reconnect. Check [client setup](clients.md) for JSON and TOML syntax.

For Python, use the virtual environment's full interpreter path. The compact server defers COM attachment and starts stdio with the banner disabled. The earlier field report recovered after a banner setting changed. That timing alone does not establish the cause. Check stderr, the interpreter version and configuration independently.

## CorelDRAW is open but no drawing is visible

- Run CorelDRAW and your client under the same Windows user and privilege level. Wait for startup or modal dialogs. Avoid repeated launches.
- Run `corel_status`. Compare `version`, `prog_id`, `connection_method` and `window_handle`. A running process may not be listed in the COM running object table. The desktop app can bind via a registered factory when it finds a ready process. Confirm the actual files using `list_open_documents` before editing.
- On the Python server, `MK_E_UNAVAILABLE` (0x800401E3) means a running-object lookup failed. Use the exact registered ProgID. The optional [version 26 configuration](legacy-python.md) allows Dispatch, which may start another instance. Stop if the expected drawing is missing. No network, activation or firewall changes are needed by this project.
- Discovery covers registered majors 17–26. Only 24.5.0.731 was live-tested for this preview. Different editions can expose different COM features.

## A font is missing or text looks wrong

Inspect the shape first. Desktop type 6 is editable text, 3 is a curve and 5 is a bitmap. For a text story query `list_fonts` with `source=corel`. Reinspect its exact family and size after editing. Use `font_proof` only for Windows-visible families. For missing glyphs check the rendered page at high zoom. Outlined letters require reconstruction. The editable master should remain separate from an outlined delivery file.

## A save fails or a command times out

1. Keep the original drawing open. Inspect the active file, page, revision and dirty state. Check whether the destination already exists. A timed-out call can finish later.
2. Use a fresh absolute path ending in `.cdr` in an existing writable local folder. Avoid cloud placeholders, network paths and junctions. If the host has `COREL_OUTPUT_ROOT` set, choose a location inside it.
3. Save As uses a Corel-created options object. If an older Python server reports a COM conversion error, update that checkout and restart the client. Never switch overwrite on as a troubleshooting step.
4. Verify the resulting name and nonempty file. Reopen a clean copy if needed. If a build stopped between batches, check `remaining` and use `continue_design` only with an unchanged revision. For a partial edit inspect before deciding what remains.

## What to include in a report

Include Windows version, exact CorelDRAW build and edition, server version, client, transport, steps, expected and actual result, error code and whether the original file is intact. For Python include interpreter and FastMCP versions. Replace paths, names, content and account details with placeholders. See [contributing](https://github.com/Asaad-Siddiqui/corel-mcp/blob/main/CONTRIBUTING.md).
