"""Session-level tools around the operation engine: discovery, selection,
fonts, opening and closing documents, multi-file export, data merge and macros.
"""

from __future__ import annotations

import csv
import os
import re
from pathlib import Path
from typing import Any

from core.connection import get_connection
from core.fonts import install_user_font
from core.models import ToolResult
from core.operations import (
    _with_bottom_left_reference,
    _walk_shapes,
    describe_shape,
    operation_catalog,
)
from core.photoshop_parity import parity_summary, parity_table
from core.sessions import session_manager
from tools import export as export_tools
from tools.live import _error
from tools.text import _get_text_content, _set_text_content

_CDR_TEXT_SHAPE = 6
_BITMAP_FORMATS = {"png": (".png", export_tools._CDR_PNG), "jpeg": (".jpg", export_tools._CDR_JPEG)}
_PLACEHOLDER = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")
_UNSAFE_FILENAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


def _safe_attr(obj: Any, name: str, default: Any = None) -> Any:
    try:
        return getattr(obj, name)
    except Exception:
        return default


def _app_call(action, *, timeout: float = 60.0, idempotent: bool = True) -> Any:
    """Run an application-level (document-independent) COM action."""
    session_manager._ensure_connected()
    conn = get_connection()
    result = conn.safe_call(lambda: action(conn.app), timeout=timeout, idempotent=idempotent)
    if not result["success"]:
        raise RuntimeError(result.get("error") or "CorelDRAW operation failed")
    return result["result"]


def _output_dir(output_dir: str) -> Path:
    path = Path(output_dir).expanduser()
    if not path.is_absolute():
        raise ValueError("output_dir must be absolute")
    path = path.resolve(strict=False)
    root = os.environ.get("COREL_OUTPUT_ROOT", "").strip()
    if root:
        root_path = Path(root).expanduser().resolve(strict=False)
        try:
            path.relative_to(root_path)
        except ValueError as exc:
            raise PermissionError(f"Destination is outside COREL_OUTPUT_ROOT: {root_path}") from exc
    path.mkdir(parents=True, exist_ok=True)
    return path


def _claim(path: Path, overwrite: bool) -> Path:
    if path.exists() and not overwrite:
        raise FileExistsError(f"Destination already exists: {path}")
    return path


def _bitmap_format(format: str) -> tuple[str, str, int]:
    key = format.strip().lower()
    key = "jpeg" if key == "jpg" else key
    if key not in _BITMAP_FORMATS:
        raise ValueError("format must be png or jpeg")
    suffix, cdr_filter = _BITMAP_FORMATS[key]
    return key, suffix, cdr_filter


def _document_stem(doc: Any) -> str:
    name = str(_safe_attr(doc, "FileName", "") or _safe_attr(doc, "Name", "") or "document")
    return _UNSAFE_FILENAME.sub("_", os.path.splitext(name)[0]).strip(" .") or "document"


def _require_ok(result: ToolResult, what: str) -> dict[str, Any]:
    if not result.success:
        raise RuntimeError(result.error or f"{what} failed")
    return result.data or {}


# --------------------------------------------------------------------------
# Discovery
# --------------------------------------------------------------------------

UNSUPPORTED_AREAS = [
    "Generative and AI imaging (generative fill / expand / remove / upscale, text-to-image, select subject, "
    "background or sky removal, neural filters)",
    "Pixel retouching (content-aware fill, dodge and burn, frequency separation, image stacking)",
    "Curves, LUT and gradient-map adjustments; automatic levels and contrast",
    "Named blur / sharpen / noise filters without a recorded command (see bitmap.apply_effect)",
]


def get_capabilities(query: str = "") -> ToolResult:
    """List every apply_operations operation with its parameters, plus the Photoshop-to-CorelDRAW tool map.

    Pass a query (for example "text", "shadow" or "photoshop_place_image") to filter both lists.
    """
    try:
        needle = query.strip().lower()
        operations = [
            item for item in operation_catalog()
            if not needle or needle in item["op"] or needle in item["summary"].lower()
        ]
        data: dict[str, Any] = {
            "operations": operations,
            "operation_count": len(operations),
            "color_values": "'#RRGGBB', a colour name, [r,g,b] (0-255) or [c,m,y,k] (0-100)",
            "units": "millimetres from the page top-left corner; y grows downward; angles are counter-clockwise",
            "photoshop_parity": parity_table(needle),
            "photoshop_parity_summary": parity_summary(),
            "not_available_in_coreldraw": UNSUPPORTED_AREAS,
            "scripts_enabled": scripts_enabled(),
        }
        conn = get_connection()
        if conn.status.connected:
            data["coreldraw_version"] = conn.status.version
        return ToolResult.ok(f"{len(operations)} operation(s) available", **data)
    except Exception as exc:
        return _error(exc, "CAPABILITIES_FAILED")


def list_fonts(query: str = "", limit: int = 200) -> ToolResult:
    """List font families CorelDRAW can use, optionally filtered by a case-insensitive substring."""
    try:
        needle = query.strip().lower()
        limit = max(1, min(int(limit), 2000))

        def _fonts(app):
            names: list[str] = []
            for name in app.FontList:
                text = str(name)
                if not needle or needle in text.lower():
                    names.append(text)
            return names

        names = _app_call(_fonts)
        return ToolResult.ok(
            f"Found {len(names)} font(s)", fonts=names[:limit], total=len(names), truncated=len(names) > limit
        )
    except Exception as exc:
        return _error(exc, "LIST_FONTS_FAILED")


def install_font(file_path: str) -> ToolResult:
    """Install a .ttf/.otf/.ttc font file for the current Windows user and refresh CorelDRAW's font list.

    The file must already be on this computer; nothing is downloaded. Use the returned font family in text.set_style.
    """
    try:
        data = install_user_font(file_path)
        refreshed = False
        conn = get_connection()
        if conn.status.connected:
            refreshed = bool(conn.safe_call(lambda: conn.app.ForceUpdateFontTable(), timeout=120.0)["success"])
        data["coreldraw_font_list_refreshed"] = refreshed
        if not refreshed:
            data["note"] = "Restart CorelDRAW if the font does not appear in list_fonts."
        return ToolResult.ok("Font installed for the current user", **data)
    except Exception as exc:
        return _error(exc, "INSTALL_FONT_FAILED")


# --------------------------------------------------------------------------
# Selection
# --------------------------------------------------------------------------


def _selected(doc: Any) -> list[Any]:
    try:
        return list(doc.SelectionRange)
    except Exception:
        return []


def get_selection(session_id: str) -> ToolResult:
    """Return the shapes the user currently has selected in CorelDRAW, with ids and top-left mm bounds.

    Use it when the user says "this", "the selected object" or "what I have selected".
    """
    try:
        def _read(doc):
            page = doc.ActivePage
            page_height = float(page.SizeHeight)
            with _with_bottom_left_reference(doc):
                return [describe_shape(shape, page, page_height) for shape in _selected(doc)]

        payload = session_manager.execute(session_id, _read)
        shapes = payload["result"]
        return ToolResult.ok(f"{len(shapes)} shape(s) selected", shapes=shapes, count=len(shapes))
    except Exception as exc:
        return _error(exc, "SELECTION_FAILED")


def select_shapes(session_id: str, shape_ids: list[str] | None = None, mode: str = "replace") -> ToolResult:
    """Change the selection on the active page so the user can see what will be edited.

    mode: replace (default), add, remove, all, clear or invert. shape_ids accepts shape ids or unique names.
    Selecting does not modify the document and is not an undo step.
    """
    try:
        wanted = [str(item) for item in (shape_ids or [])]
        action = mode.strip().lower()
        if action not in {"replace", "add", "remove", "all", "clear", "invert"}:
            raise ValueError("mode must be replace, add, remove, all, clear or invert")
        if action in {"replace", "add", "remove"} and not wanted:
            raise ValueError(f"mode={action} requires shape_ids")

        def _select(doc):
            page = doc.ActivePage
            lookup: dict[str, Any] = {}
            names: dict[str, list[Any]] = {}
            for shape, _ in _walk_shapes(page.Shapes):
                lookup[str(_safe_attr(shape, "StaticID", ""))] = shape
                name = str(_safe_attr(shape, "Name", "") or "")
                if name:
                    names.setdefault(name, []).append(shape)

            def resolve(target: str) -> Any:
                if target in lookup:
                    return lookup[target]
                matches = names.get(target, [])
                if len(matches) == 1:
                    return matches[0]
                raise ValueError(
                    f"{'Ambiguous shape name' if matches else 'Shape not found'} on active page: {target}"
                )

            targets = [resolve(target) for target in wanted]
            if action == "invert":
                selected = {str(_safe_attr(s, "StaticID", "")) for s in _selected(doc)}
                targets = [s for s in page.Shapes if str(_safe_attr(s, "StaticID", "")) not in selected]
            elif action == "all":
                targets = list(page.Shapes)
            if action in {"replace", "all", "clear", "invert"}:
                doc.ClearSelection()
            for shape in targets:
                if action == "remove":
                    shape.RemoveFromSelection()
                else:
                    shape.AddToSelection()
            return [str(_safe_attr(s, "StaticID", "")) for s in _selected(doc)]

        payload = session_manager.execute(session_id, _select)
        ids = payload["result"]
        return ToolResult.ok(f"{len(ids)} shape(s) selected", selected=ids, count=len(ids))
    except Exception as exc:
        return _error(exc, "SELECTION_FAILED")


# --------------------------------------------------------------------------
# Documents
# --------------------------------------------------------------------------


def open_document(path: str) -> ToolResult:
    """Open a file in CorelDRAW and return a session for it.

    .cdr and other vector formats open as themselves. Images (png, jpg, psd, tif, ...) are placed on a new,
    unsaved document whose page matches the image.
    """
    try:
        session = session_manager.open_file(str(Path(path).expanduser()))
        return ToolResult.ok("Opened the file in CorelDRAW", **session.public())
    except Exception as exc:
        return _error(exc, "OPEN_FAILED")


def close_document(session_id: str, discard_changes: bool = False) -> ToolResult:
    """Close the session's document and end the session.

    A document with unsaved changes is refused unless discard_changes=true, which loses that work permanently.
    Save first with save_current_document or save_document_as.
    """
    try:
        payload = session_manager.close(session_id, discard_changes=discard_changes)
        return ToolResult.ok("Closed the CorelDRAW document", **payload)
    except Exception as exc:
        code = "DOCUMENT_HAS_UNSAVED_CHANGES" if "DOCUMENT_HAS_UNSAVED_CHANGES" in str(exc) else "CLOSE_FAILED"
        return _error(exc, code)


# --------------------------------------------------------------------------
# Multi-file export
# --------------------------------------------------------------------------


def _parse_pages(pages: str, total: int) -> list[int]:
    text = str(pages or "all").strip().lower()
    if text in {"all", "*"}:
        return list(range(1, total + 1))
    selected: list[int] = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        first, _, last = part.partition("-")
        start, end = int(first), int(last or first)
        if start < 1 or end > total or start > end:
            raise ValueError(f"pages must be within 1-{total}")
        selected.extend(index for index in range(start, end + 1) if index not in selected)
    if not selected:
        raise ValueError("pages selected nothing")
    return selected


def export_pages(
    session_id: str,
    output_dir: str,
    format: str = "png",
    dpi: int = 300,
    pages: str = "all",
    overwrite: bool = False,
) -> ToolResult:
    """Export pages as separate files named <document>_p<N>: format png, jpeg or pdf.

    pages is "all", a list such as "1,3" or a range such as "2-5". The originally active page is restored.
    """
    try:
        fmt = format.strip().lower()
        fmt = "jpeg" if fmt == "jpg" else fmt
        if fmt not in {"png", "jpeg", "pdf"}:
            raise ValueError("format must be png, jpeg or pdf")
        suffix = {"png": ".png", "jpeg": ".jpg", "pdf": ".pdf"}[fmt]
        folder = _output_dir(output_dir)

        def _export(doc):
            indexes = _parse_pages(pages, int(doc.Pages.Count))
            stem = _document_stem(doc)
            targets = [(index, _claim(folder / f"{stem}_p{index}{suffix}", overwrite)) for index in indexes]
            original = doc.ActivePage
            files = []
            try:
                for index, target in targets:
                    doc.Pages.Item(index).Activate()
                    if fmt == "pdf":
                        _require_ok(export_tools.export_pdf(str(target)), "PDF export")
                    elif fmt == "png":
                        _require_ok(export_tools.export_png(str(target), dpi=dpi), "PNG export")
                    else:
                        _require_ok(export_tools.export_jpeg(str(target), dpi=dpi), "JPEG export")
                    files.append({"page": index, "path": str(target)})
            finally:
                original.Activate()
            return files

        payload = session_manager.execute(session_id, _export, timeout=600.0)
        files = payload["result"]
        return ToolResult.ok(f"Exported {len(files)} page(s) as {fmt}", files=files, format=fmt)
    except Exception as exc:
        return _error(exc, "EXPORT_FAILED")


def export_tiles(
    session_id: str,
    output_dir: str,
    columns: int,
    rows: int = 1,
    format: str = "png",
    dpi: int = 300,
    overwrite: bool = False,
) -> ToolResult:
    """Slice the active page into a columns x rows grid of equal image tiles (carousel or multi-panel posts).

    Files are named <document>_tile_<row>_<column>, numbered from the top-left tile. format is png or jpeg.
    """
    try:
        fmt, suffix, cdr_filter = _bitmap_format(format)
        columns, rows = int(columns), int(rows)
        if columns < 1 or rows < 1 or columns * rows > 100:
            raise ValueError("columns and rows must be at least 1, with at most 100 tiles")
        if dpi < 36 or dpi > 1200:
            raise ValueError("dpi must be between 36 and 1200")
        folder = _output_dir(output_dir)

        def _export(doc):
            app = doc.Application
            page = doc.ActivePage
            page_w, page_h = float(page.SizeWidth), float(page.SizeHeight)
            tile_w, tile_h = page_w / columns, page_h / rows
            pixel_w = max(1, round(tile_w / 25.4 * dpi))
            pixel_h = max(1, round(tile_h / 25.4 * dpi))
            stem = _document_stem(doc)
            targets = [
                (row, column, _claim(folder / f"{stem}_tile_{row + 1}_{column + 1}{suffix}", overwrite))
                for row in range(rows)
                for column in range(columns)
            ]
            files = []
            for row, column, target in targets:
                # ExportArea is measured from the page's bottom-left corner.
                area = app.CreateRect(column * tile_w, page_h - (row + 1) * tile_h, tile_w, tile_h)
                export_filter = doc.ExportBitmap(
                    str(target),
                    cdr_filter,
                    export_tools._CDR_CURRENT_PAGE,
                    export_tools._CDR_RGB_COLOR_IMAGE,
                    pixel_w,
                    pixel_h,
                    dpi,
                    dpi,
                    export_tools._CDR_NORMAL_ANTIALIASING,
                    False,
                    False,
                    True,
                    False,
                    export_tools._CDR_COMPRESSION_NONE,
                    None,
                    area,
                )
                export_filter.Finish()
                export_tools._verify_exported(str(target))
                files.append({"row": row + 1, "column": column + 1, "path": str(target)})
            return {"files": files, "tile_px": [pixel_w, pixel_h]}

        payload = session_manager.execute(session_id, _export, timeout=600.0)
        result = payload["result"]
        return ToolResult.ok(f"Exported {len(result['files'])} tile(s)", format=fmt, **result)
    except Exception as exc:
        return _error(exc, "EXPORT_FAILED")


# --------------------------------------------------------------------------
# Data merge
# --------------------------------------------------------------------------


def _read_rows(csv_path: str, max_rows: int) -> tuple[list[str], list[dict[str, str]]]:
    path = Path(csv_path).expanduser()
    if not path.is_absolute():
        raise ValueError("csv_path must be absolute")
    if not path.is_file():
        raise FileNotFoundError(f"CSV file not found: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = [str(name).strip() for name in (reader.fieldnames or []) if name]
        rows = []
        for raw in reader:
            row = {str(k).strip(): (v or "").strip() for k, v in raw.items() if k}
            if any(row.values()):
                rows.append(row)
            if len(rows) > max_rows:
                raise ValueError(f"The CSV has more than max_rows={max_rows} data rows")
    if not columns:
        raise ValueError("The CSV needs a header row with column names")
    return columns, rows


def _merge_fields(page: Any, columns: list[str]) -> list[dict[str, Any]]:
    """Text shapes that hold {{Column}} placeholders, or are named exactly like a column."""
    fields = []
    for shape, _ in _walk_shapes(page.Shapes):
        if int(_safe_attr(shape, "Type", -1) or -1) != _CDR_TEXT_SHAPE:
            continue
        try:
            content = _get_text_content(shape.Text)
        except Exception:
            continue
        used = [name for name in dict.fromkeys(_PLACEHOLDER.findall(content)) if name in columns]
        name = str(_safe_attr(shape, "Name", "") or "")
        if used:
            fields.append({"shape": shape, "placeholders": used, "column": None})
        elif name in columns:
            fields.append({"shape": shape, "placeholders": [], "column": name})
    return fields


def _placeholder_token(content: str, column: str) -> list[str]:
    return list(dict.fromkeys(m.group(0) for m in _PLACEHOLDER.finditer(content) if m.group(1) == column))


def generate_from_csv(
    session_id: str,
    csv_path: str,
    output_dir: str = "",
    format: str = "png",
    filename_column: str = "",
    dpi: int = 300,
    overwrite: bool = False,
    dry_run: bool = False,
    max_rows: int = 500,
) -> ToolResult:
    """Data merge: export one file per CSV row from the active page (certificates, name cards, price tags).

    Text shapes containing {{Column}} placeholders, or named exactly like a CSV column, receive each row's values.
    format is png, jpeg or pdf. Every row is undone after its export, so the template is left unchanged.
    dry_run=true reports the matched fields and rows without exporting.
    """
    try:
        fmt = format.strip().lower()
        fmt = "jpeg" if fmt == "jpg" else fmt
        if fmt not in {"png", "jpeg", "pdf"}:
            raise ValueError("format must be png, jpeg or pdf")
        suffix = {"png": ".png", "jpeg": ".jpg", "pdf": ".pdf"}[fmt]
        columns, rows = _read_rows(csv_path, max(1, int(max_rows)))
        if filename_column and filename_column not in columns:
            raise ValueError(f"filename_column is not a CSV column: {filename_column}")
        if not rows:
            raise ValueError("The CSV has no data rows")
        folder = None if dry_run else _output_dir(output_dir)

        def _merge(doc):
            page = doc.ActivePage
            fields = _merge_fields(page, columns)
            if not fields:
                raise ValueError(
                    "No merge fields on the active page: put {{Column}} placeholders in text, "
                    "or name text shapes after CSV columns"
                )
            matched = sorted({name for f in fields for name in (f["placeholders"] or [f["column"]])})
            summary = {"columns": columns, "matched_columns": matched, "rows": len(rows), "text_shapes": len(fields)}
            if dry_run:
                return {**summary, "files": []}

            stem = _document_stem(doc)
            targets = []
            for number, row in enumerate(rows, start=1):
                label = _UNSAFE_FILENAME.sub("_", row.get(filename_column, "")).strip(" .") if filename_column else ""
                targets.append(_claim(folder / f"{label or f'{stem}_{number:03d}'}{suffix}", overwrite))
            if len({str(t).lower() for t in targets}) != len(targets):
                raise ValueError("filename_column values are not unique; two rows would write the same file")

            files = []
            for row, target in zip(rows, targets, strict=True):
                changed = False
                doc.BeginCommandGroup("MCP data merge row")
                try:
                    try:
                        for field in fields:
                            text = field["shape"].Text
                            if field["column"]:
                                changed = True
                                _set_text_content(text, row.get(field["column"], ""))
                                continue
                            content = _get_text_content(text)
                            for column in field["placeholders"]:
                                for token in _placeholder_token(content, column):
                                    changed = True
                                    # Replace(OldText, NewText, CaseSensitive, StartIndex, ReplaceAll) keeps formatting.
                                    text.Replace(token, row.get(column, ""), True, 0, True)
                    finally:
                        doc.EndCommandGroup()
                    if fmt == "pdf":
                        _require_ok(export_tools.export_pdf(str(target)), "PDF export")
                    elif fmt == "png":
                        _require_ok(export_tools.export_png(str(target), dpi=dpi), "PNG export")
                    else:
                        _require_ok(export_tools.export_jpeg(str(target), dpi=dpi), "JPEG export")
                finally:
                    # Restore the template before the next row, and on failure.  Undo only
                    # when this row really recorded a change, so it can never eat an
                    # earlier edit of the user's.
                    if changed:
                        doc.Undo()
                files.append(str(target))
            return {**summary, "files": files}

        payload = session_manager.execute(session_id, _merge, refresh_fingerprint=True, timeout=600.0)
        result = payload["result"]
        message = (
            f"Dry run: {result['rows']} row(s) would be exported"
            if dry_run
            else f"Exported {len(result['files'])} file(s) from {result['rows']} row(s)"
        )
        return ToolResult.ok(message, format=fmt, **result)
    except Exception as exc:
        return _error(exc, "DATA_MERGE_FAILED")


# --------------------------------------------------------------------------
# Macros and scripts
# --------------------------------------------------------------------------


def list_macros() -> ToolResult:
    """List the VBA macro projects installed in CorelDRAW and the macros each one exposes."""
    try:
        def _list(app):
            projects = []
            for project in app.GMSManager.Projects:
                macros = []
                try:
                    for macro in project.Macros:
                        macros.append(str(macro.Name))
                except Exception:
                    pass
                projects.append({"project": str(_safe_attr(project, "Name", "")), "macros": macros})
            return projects

        projects = _app_call(_list)
        return ToolResult.ok(f"Found {len(projects)} macro project(s)", projects=projects)
    except Exception as exc:
        return _error(exc, "LIST_MACROS_FAILED")


def run_macro(module: str, macro: str, arguments: list[Any] | None = None) -> ToolResult:
    """Run an installed CorelDRAW VBA macro: module is "Project.Module" and macro the Sub name (see list_macros).

    A macro can change any open document outside the session's revision tracking; inspect the document again
    afterwards.
    """
    try:
        module_name, macro_name = module.strip(), macro.strip()
        if not module_name or not macro_name:
            raise ValueError("module and macro are required")
        args = list(arguments or [])
        value = _app_call(
            lambda app: app.GMSManager.RunMacro(module_name, macro_name, *args), timeout=300.0, idempotent=False
        )
        return ToolResult.ok(f"Ran macro {module_name}.{macro_name}", result=_jsonable(value))
    except Exception as exc:
        return _error(exc, "MACRO_FAILED")


def scripts_enabled() -> bool:
    return os.environ.get("COREL_ALLOW_SCRIPTS", "").strip().lower() in {"1", "true", "yes", "on"}


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    return str(value)


def execute_script(session_id: str, expected_revision: int, code: str, label: str = "Script") -> ToolResult:
    """Run Python against the session document's COM objects as one undo step (escape hatch for missing operations).

    The code sees doc, app and page; units are millimetres with CorelDRAW's native Y-up axis. Assign the value to
    return to a variable named result. Only registered when the server runs with COREL_ALLOW_SCRIPTS=1.
    """
    try:
        if not scripts_enabled():
            raise PermissionError("Scripts are disabled. Start the server with COREL_ALLOW_SCRIPTS=1 to enable them.")
        if not code.strip():
            raise ValueError("code is required")
        compiled = compile(code, "<execute_script>", "exec")

        def _run(doc):
            scope: dict[str, Any] = {"doc": doc, "app": doc.Application, "page": doc.ActivePage, "result": None}
            exec(compiled, scope)  # noqa: S102 - explicit, opt-in escape hatch
            return _jsonable(scope.get("result"))

        payload = session_manager.execute(
            session_id,
            _run,
            mutation=True,
            expected_revision=expected_revision,
            label=label or "Script",
            timeout=300.0,
        )
        return ToolResult.ok(
            "Script finished", result=payload["result"], revision=payload["revision"], session=payload["session"]
        )
    except Exception as exc:
        return _error(exc, "SCRIPT_FAILED")
