# CorelDRAW Live MCP

Control the exact document already open in CorelDRAW through the Model Context Protocol. Version 0.2.2 focuses on safe live editing, predictable coordinates, atomic undo, and cross-model reliability.

> Windows-only: CorelDRAW automation uses the local COM API. The MCP server must run on the same Windows computer as CorelDRAW.
>
> **Supported usage scope:** This project is intended only for desktop applications and local CLI agents that support user-configured/custom MCP servers—for example Claude Desktop and compatible desktop/CLI clients such as Antigravity. It is not designed for browser-only AI websites that cannot start or connect to a local custom MCP server. A desktop ChatGPT client is supported only when that specific app/version provides custom local MCP configuration.

## What changed in 0.2.2

- Attaches to an existing CorelDRAW process by default; it will not silently launch a second instance.
- Binds every edit to an explicit document session.
- Uses one public coordinate system: page top-left, Y downward, millimetres.
- Applies related changes atomically as one CorelDRAW Undo command.
- Detects both stale agent revisions and external document changes before editing.
- Prevents preview/export from overwriting files unless `overwrite=true`.
- Keeps hidden and non-printable layers unchanged during preview and export.
- Lazily reconnects when CorelDRAW starts after the MCP server.
- Separates live edit, create, save, Save As, preview, and export.
- Exposes a compact 26-tool MCP catalog instead of 70+ overlapping tools.
- Edits through 86 batchable operations: shapes, text, images, effects, layers and pages.
- Fixes nested COM-thread deadlocks and double Y-coordinate conversion.

See [the phased implementation document](docs/PHASED_IMPLEMENTATION.md) for completed and planned phases.
Use [the manual Windows/CorelDRAW test plan](docs/MANUAL_TEST_PLAN.md) before production use.

## Requirements

- Windows 10/11
- CorelDRAW X6 or newer; certify your exact version before production use
- 64-bit Python 3.11–3.13 recommended
- Python bitness matching CorelDRAW

## Install

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Optional features are separate so MCP-only users do not install heavy agent and data-processing packages:

```powershell
pip install ".[agent]"       # Streamlit + bundled LLM agent
pip install ".[datamerge]"   # Excel, barcode and image helpers
pip install ".[https]"       # Optional local HTTPS wrapper
pip install ".[all]"         # Everything
```

Start CorelDRAW and open the document you want to edit before starting the server.

```powershell
$env:COREL_ATTACH_POLICY = "existing_only"
python server\server.py --transport stdio
```

## MCP client configuration

Replace the two example paths with paths on the user's computer.

```json
{
  "mcpServers": {
    "coreldraw-live": {
      "command": "C:\\path\\to\\coreldraw-mcp\\.venv\\Scripts\\python.exe",
      "args": [
        "C:\\path\\to\\coreldraw-mcp\\server\\server.py",
        "--transport",
        "stdio"
      ],
      "env": {
        "PYTHONUNBUFFERED": "1",
        "COREL_ATTACH_POLICY": "existing_only",
        "COREL_TOOL_PROFILE": "compact"
      }
    }
  }
}
```

This local stdio configuration is intended for desktop applications and local CLI agents that support custom MCP servers, including Claude Desktop, Claude Code, Antigravity-compatible CLI environments, Gemini CLI, Cursor, and VS Code.

A desktop ChatGPT app should be treated as compatible only if its installed version supports adding and running a custom local MCP server. Browser-only ChatGPT and other web-only AI interfaces are outside the supported scope because they cannot directly run this local stdio process.

## Safe live-edit workflow

1. `corel_status`
2. `list_open_documents`
3. `attach_active_document` or `attach_open_document`
4. `inspect_document`
5. `apply_operations` using the returned revision
6. `render_preview` when visual verification is needed
7. `save_current_document` only when explicitly requested
8. `detach_document`

Call `get_capabilities` once to learn the operations. `open_document` and `create_new_document` are the tools that
open or create a document.

`attach_active_document` never creates or opens a document. `save_current_document` never invents another filename.

## Coordinate contract

All public geometry is expressed as:

```json
{
  "coordinate_space": "page_top_left",
  "unit": "mm",
  "bounds": {"x": 10, "y": 20, "width": 80, "height": 30}
}
```

- `(0,0)` is the page top-left.
- X increases right.
- Y increases down.
- The driver converts coordinates to CorelDRAW exactly once.

## Atomic operation example

```json
{
  "session_id": "sess_example",
  "expected_revision": 4,
  "label": "Update sale heading",
  "operations": [
    {
      "op": "text.set_content",
      "shape_id": "128",
      "value": "SUMMER SALE"
    },
    {
      "op": "text.set_style",
      "shape_id": "128",
      "font_family": "Montserrat",
      "font_size_pt": 30,
      "bold": true
    },
    {
      "op": "shape.move",
      "shape_id": "128",
      "x": 20,
      "y": 15
    }
  ]
}
```

## Operations

`apply_operations` accepts 86 operations. `get_capabilities` returns every one with its
parameters, so a client never has to guess; pass a query such as `"text"` or `"shadow"` to filter.

| Group | Operations |
| --- | --- |
| `adjust.*` | `brightness_contrast`, `color_balance`, `desaturate`, `gamma`, `hue_saturation`, `invert`, `posterize` |
| `bitmap.*` | `apply_effect`, `convert_mode`, `replace`, `resample`, `trace` |
| `effect.*` | `clear`, `contour`, `drop_shadow`, `inner_shadow`, `outer_glow` |
| `fill.*` | `gradient`, `none`, `set`, `set_cmyk`, `set_rgb` |
| `image.*` | `place` |
| `layer.*` | `activate`, `create`, `delete`, `rename`, `reorder`, `set` |
| `outline.*` | `none`, `set` |
| `page.*` | `activate`, `append`, `crop`, `delete`, `rename`, `reorder`, `set_background`, `set_size` |
| `powerclip.*` | `extract`, `place` |
| `recipe.*` | `photo_grid`, `sticker_outline`, `watermark` |
| `shape.*` | `align`, `boolean`, `convert_to_bitmap`, `convert_to_curves`, `convert_to_symbol`, `create_ellipse`, `create_line`, `create_polygon`, `create_rectangle`, `delete`, `distribute`, `duplicate`, `fit_to_page`, `flip`, `group`, `move`, `move_by`, `move_to_layer`, `order`, `rename`, `resize`, `rotate`, `scale`, `set_blend_mode`, `set_bounds`, `set_locked`, `set_opacity`, `set_visible`, `skew`, `step_repeat`, `ungroup` |
| `text.*` | `change_case`, `convert`, `create_artistic`, `create_frame`, `fit_to_frame`, `fit_to_path`, `replace`, `set_content`, `set_ranges`, `set_style` |
| `transparency.*` | `gradient` |

Colours are `"#RRGGBB"`, a colour name, `[r, g, b]` (0-255) or `[c, m, y, k]` (0-100). Shapes are addressed by
`shape_id`, which is the id from `inspect_document` or a unique shape name.

## Other tools

| Tool | Purpose |
| --- | --- |
| `get_capabilities` | Operation catalog with parameters, plus the Photoshop tool map |
| `open_document` / `close_document` | Open a CDR or an image; close with unsaved-change protection |
| `get_selection` / `select_shapes` | Read or change what is selected in CorelDRAW |
| `export_pages` | One png, jpeg or pdf per page |
| `export_tiles` | Slice the page into a grid of images (carousels) |
| `generate_from_csv` | Data merge: one export per CSV row from `{{Column}}` placeholders |
| `list_fonts` / `install_font` | Font list; per-user font install without administrator rights |
| `list_macros` / `run_macro` | Installed VBA macros |
| `execute_script` | Python against the document's COM objects. Registered only when `COREL_ALLOW_SCRIPTS=1` |

## Photoshop MCP parity

The server maps all 128 tools of [photoshop-mcp](https://github.com/alisaitteke/photoshop-mcp) to CorelDRAW:
72 have a full equivalent, 32 a partial one and 24 are not possible. `get_capabilities` returns the map; query it with a
Photoshop tool name such as `photoshop_place_image`. A Photoshop layer corresponds to a CorelDRAW shape, an artboard
to a page and a layer or clipping mask to a PowerClip.

Not available, because CorelDRAW's automation API has no equivalent:

- Generative and AI imaging: generative fill, expand, remove and upscale, text-to-image, select subject, background
  and sky removal, neural filters.
- Pixel retouching: content-aware fill, dodge and burn, frequency separation, image stacking.
- Curves, LUT and gradient-map adjustments; automatic levels and contrast.
- Named blur, sharpen and noise filters. `bitmap.apply_effect` runs an effect from a command string recorded with
  CorelDRAW's macro recorder.

## Tool profiles

Production default:

```powershell
$env:COREL_TOOL_PROFILE = "compact"
```

Temporary migration profile exposing the original tools:

```powershell
$env:COREL_TOOL_PROFILE = "legacy"
```

The legacy profile is not recommended for general AI clients because the large catalog reduces tool-selection reliability.

## Tests

Platform-independent unit tests:

```powershell
python -m unittest discover -s tests -v
python -m compileall -q server tests
```

Windows/CorelDRAW end-to-end test:

```powershell
python server\test_e2e.py
```

The final release gate must be run on Windows with each supported CorelDRAW version. Linux tests cannot validate COM behaviour.

## Reference-image reconstruction

The project retains a reconstruction foundation, but a flattened image cannot guarantee a perfect editable clone. Production reconstruction requires OCR, font matching, asset detection, vector tracing, and a render-and-compare loop. See Phase 3 in the implementation plan.

## Security

- Never commit `.env` files, API keys, logs, generated customer designs, or crash dumps.
- Keep the local server on stdio or loopback-only networking.
- Do not expose CorelDRAW COM automation directly to the public internet.
- Require explicit confirmation before overwrite, destructive edits, or remote execution.
- Set `COREL_OUTPUT_ROOT` to restrict Save As, preview, and export destinations to one approved directory.
- `execute_script` runs arbitrary Python and is off unless `COREL_ALLOW_SCRIPTS=1`. `run_macro` runs installed VBA
  macros, which can change any open document.
- Preview/export defaults to `overwrite=false` and rejects an existing destination.

## License

Apache License 2.0. See `LICENSE` and `NOTICE`.
