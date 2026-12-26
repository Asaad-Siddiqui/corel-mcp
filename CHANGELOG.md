# Changelog

## Unreleased — Photoshop MCP parity

### Added

- 86 operations for `apply_operations` (was 13): shape creation, transforms, alignment, ordering, grouping,
  boolean operations, fills, gradients, outlines, opacity and blend modes, drop shadow, glow, inner shadow, contour,
  gradient transparency, bitmap adjustments, resample, trace, image placement and replacement, PowerClip, text ranges
  and replace, layers, pages, and the `sticker_outline`, `watermark` and `photo_grid` recipes.
- Tools: `get_capabilities`, `open_document`, `close_document`, `get_selection`, `select_shapes`, `export_pages`,
  `export_tiles`, `generate_from_csv`, `list_fonts`, `install_font`, `list_macros`, `run_macro`, and the opt-in
  `execute_script` (`COREL_ALLOW_SCRIPTS=1`).
- A map from all 128 photoshop-mcp tools to their CorelDRAW equivalent, including the ones that are not possible.
- `undo_last_edit` and `redo_last_edit` accept `steps`; `inspect_document` returns `layers` and `page_list`.
- Server instructions describing the workflow to MCP clients.

### Fixed

- Positions were read and written with reference point 1 (top right) instead of 5 (bottom left).
- Text shapes were detected as type 3 (curve) instead of 6 (text), and shape type names were wrong.
- The modified flag read `Document.Modified`, which does not exist; it now reads `Document.Dirty`.
- A legacy tool can no longer replace a compact tool of the same name.

### Not verified

- The new COM calls were checked against the CorelDRAW 2026 type library and unit-tested with fakes. They have not
  been run against a live CorelDRAW; run `docs/MANUAL_TEST_PLAN.md` before production use.

## 0.2.2 — Release hygiene and export timeout

### Fixed

- Ensured HTTP/HTTPS startup logs render URLs without literal braces.
- Applied a 300-second timeout to every direct export, preview, and batch-export COM call.
- Removed machine-specific `.mcp.json` and stale v0.1.0 context documents.
- Removed assistant/harness scaffolding from the distributable project tree.
- Added an explicit release builder with deny-list validation.
- Expanded Ruff F/B checks to the complete `server` and `tests` trees.
- Completed English tool-facing strings in `text.py` and `export.py`.

## 0.2.1 — Runtime hardening

### Fixed

- Fixed all seven single-file export closures that raised `UnboundLocalError`.
- Preview/export no longer changes selection, layer visibility, or printable state.
- Zero open documents is reported as a healthy connected state.
- Added lazy CorelDRAW attachment after server startup.
- Added external document fingerprints and active-page shape indexing.
- Disabled blind retries for mutations and added longer export timeouts.
- Added overwrite protection and optional `COREL_OUTPUT_ROOT` enforcement.
- Added FastMCP decorator-based tool registration, CI, and export/session regression tests.
- Split optional agent, data-merge, and HTTPS dependencies.

## 0.2.0 — Live Edit Core

### Added

- Compact live-edit MCP tool profile.
- Explicit document sessions and revision checks.
- Recursive document inspection with stable CorelDRAW shape IDs.
- Atomic `apply_operations` transaction engine.
- Separate attach, create, save, Save As, preview, export, undo, redo, and detach tools.
- Structured error metadata and platform-independent unit tests.
- Phased implementation and release-gate documentation.

### Fixed

- Double top-left/CorelDRAW Y conversion during reference reconstruction.
- Nested STA tool calls that could block for the COM timeout.
- Automatic launch of another CorelDRAW instance during live-edit attachment.
- Implicit Save As to `output/saved_document.cdr` in the new live API.
- Large default tool catalog used by the bundled agent.

### Compatibility

- Set `COREL_TOOL_PROFILE=legacy` to expose the 0.1.x tools during migration.
- The production default is `COREL_TOOL_PROFILE=compact`.
- The default attach policy is `COREL_ATTACH_POLICY=existing_only`.
