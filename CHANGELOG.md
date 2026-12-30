# Changelog

See [GitHub Releases](https://github.com/Asaad-Siddiqui/corel-mcp/releases) for the notes and Windows ZIP of each successful main-branch build.

## Windows 1.0 preview 3 and Python 0.2.3 — 2026-12-30

- Added automatic GitHub preview releases with a verified portable ZIP, SHA-256 checksum, update notes and installation steps. Windows properties, the desktop window and MCP now share one build version.
- Credited Asaad-Siddiqui as creator and maintainer. Restored the official Apache 2.0 text for Corel MCP and preserved the earlier Python terms and notice.

- Read font families directly from CorelDRAW in batches. Choose an exact family for new or existing text, guard the entire story and verify the applied face. Windows previews remain available separately.
- Added desktop inspection for rectangle-based grids, document units, shape names and connection details. Expanded the embedded guidance on typography, overflow, borders and instance selection.
- Corrected Python shape IDs, the bottom-left anchor, page offsets, unit conversion, dirty-state reporting, type readback and overflow checks. The compact stdio server defers COM until first use and disables the banner. Explicit Dispatch remains opt-in.
- Save As passes real Corel options, checks for occupied destinations, verifies the written document and updates the session without replaying a failed save. Python attachment rejects ambiguous names and wrong paths. The older title-block helper now needs a new output path.
- Added regression and live test coverage, Windows packaging checks, user and agent documentation and contribution guidance. Live tests used 24.5.0.731. Version 26 still needs a local retest.

## 1.0 preview 2 — 2026-12-30

- Added a portable WPF desktop app with a local stdio MCP server and version discovery for CorelDRAW 17–26.
- Embedded the CorelDRAW design skill in the app, MCP prompt, tools and resources. Added font proofs, image comparison, page plans, incremental builds and revision-checked edit files.
- Added native multi-stop fills, fountain transparency and event-based document tracking with a fallback for older installations.
- Preserved the 0.2.2 Python compatibility server and upstream license notices. Removed tracked runtime logs and bytecode from the checkout. Added desktop tests and a portable-package allowlist.
- Live verification covered CorelDRAW 24.5.0.731. See [desktop checks](docs/desktop-checks.md) for release coverage.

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
