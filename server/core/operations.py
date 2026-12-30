# Modified in 2026 by the Corel MCP contributors. See NOTICE.
"""Validated operation engine for live CorelDRAW edits."""

from __future__ import annotations

from typing import Any

from core.coordinates import Bounds, bounds_to_corel, corel_bounds_to_top_left
from core.sdk import (
    CDR_BOTTOM_LEFT as _CDR_BOTTOM_LEFT, CDR_TEXT_SHAPE as _CDR_TEXT_SHAPE,
    SHAPE_NAMES, UNITS, font_families, modified, optional as _safe_attr, units_per_mm,
)
from tools.text import _get_text_content, _set_text_bold, _set_text_content, _set_text_font, _set_text_size


class PageGeometry:
    """Map the requested page's local millimetres without changing document units."""

    def __init__(self, doc, page):
        self.scale = units_per_mm(doc)
        self.left = float(getattr(page, "LeftX", 0))
        self.bottom = float(getattr(page, "BottomY", 0))
        self.width = float(page.SizeWidth) / self.scale
        self.height = float(page.SizeHeight) / self.scale

    def read(self, shape) -> Bounds:
        return corel_bounds_to_top_left(
            (float(shape.PositionX) - self.left) / self.scale,
            (float(shape.PositionY) - self.bottom) / self.scale,
            float(shape.SizeWidth) / self.scale, float(shape.SizeHeight) / self.scale, self.height,
        )

    def native(self, bounds: Bounds):
        left, bottom, right, top = bounds_to_corel(bounds, self.height)
        return (self.left + self.scale * left, self.bottom + self.scale * bottom,
                self.left + self.scale * right, self.bottom + self.scale * top)


def _walk_shapes(shapes: Any, parent_path: list[str] | None = None):
    parent_path = parent_path or []
    for shape in shapes:
        sid = str(_safe_attr(shape, "StaticID", ""))
        yield shape, parent_path
        # Groups
        try:
            nested = shape.Shapes
            if nested and int(nested.Count) > 0:
                yield from _walk_shapes(nested, [*parent_path, sid])
        except Exception:
            pass
        # PowerClip content, if available in this CorelDRAW version.
        try:
            contents = shape.PowerClip.Shapes
            if contents and int(contents.Count) > 0:
                yield from _walk_shapes(contents, [*parent_path, sid, "powerclip"])
        except Exception:
            pass


class ShapeIndex:
    """One-page shape lookup that prefers StaticID and rejects ambiguous names."""

    def __init__(self, page: Any):
        self.by_id: dict[str, Any] = {}
        self.by_name: dict[str, list[Any]] = {}
        for shape, _ in _walk_shapes(page.Shapes):
            self.add(shape)

    def add(self, shape: Any) -> None:
        sid = str(_safe_attr(shape, "StaticID", ""))
        name = str(_safe_attr(shape, "Name", "") or "")
        if sid:
            self.by_id[sid] = shape
        if name:
            self.by_name.setdefault(name, []).append(shape)

    def resolve(self, target: str) -> Any:
        target = str(target)
        if target in self.by_id:
            return self.by_id[target]
        matches = self.by_name.get(target, [])
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise ValueError(f"Ambiguous shape name on active page: {target}")
        raise ValueError(f"Shape not found on active page: {target}")


def _shape_type_name(shape: Any) -> str:
    value = int(_safe_attr(shape, "Type", -1))
    return SHAPE_NAMES.get(value, f"type_{value}")


def _with_bottom_left_reference(doc: Any):
    class ReferenceScope:
        def __enter__(self):
            self.old = doc.ReferencePoint
            doc.ReferencePoint = _CDR_BOTTOM_LEFT

        def __exit__(self, exc_type, exc, tb):
            doc.ReferencePoint = self.old
    return ReferenceScope()


def _style(shape, op):
    text = shape.Text
    if op.get("font_family"):
        requested = str(op["font_family"])
        _set_text_font(text, requested)
        if text.Story.Font.casefold() != requested.casefold():
            raise ValueError(f"CorelDRAW substituted a different font for {requested}")
    if float(op.get("font_size_pt", 0) or 0) > 0:
        _set_text_size(text, float(op["font_size_pt"]))
    if "bold" in op:
        _set_text_bold(text, bool(op["bold"]))
    if "italic" in op:
        text.Story.Italic = bool(op["italic"])
    if "tracking" in op:
        text.Story.CharSpacing = float(op["tracking"])
    if "alignment" in op:
        text.Story.Alignment = {"left": 1, "right": 2, "center": 3, "justify": 4}[op["alignment"]]


def inspect_document_raw(doc: Any, page_index: int = 0, include_shapes: bool = True, max_shapes: int = 1000) -> dict[str, Any]:
    page = doc.ActivePage if page_index == 0 else doc.Pages(page_index)
    geometry = PageGeometry(doc, page)
    unit = _safe_attr(doc, "Unit")
    truncated = False
    items: list[dict[str, Any]] = []

    if include_shapes:
        with _with_bottom_left_reference(doc):
            for shape, parent_path in _walk_shapes(page.Shapes):
                if len(items) >= max_shapes:
                    truncated = True
                    break
                sid = str(_safe_attr(shape, "StaticID", ""))
                b = geometry.read(shape)
                item: dict[str, Any] = {
                    "shape_id": sid,
                    "name": str(_safe_attr(shape, "Name", "") or ""),
                    "type": _shape_type_name(shape),
                    "page": int(page.Index),
                    "layer": str(_safe_attr(_safe_attr(shape, "Layer", None), "Name", "") or ""),
                    "parent_path": parent_path,
                    "bounds": {"x": round(b.x, 3), "y": round(b.y, 3), "width": round(b.width, 3), "height": round(b.height, 3)},
                    "locked": bool(_safe_attr(shape, "Locked", False)),
                }
                outline = _safe_attr(shape, "Outline")
                if _safe_attr(outline, "Type", 0):
                    width = _safe_attr(outline, "Width")
                    if width is not None:
                        item["stroke_mm"] = round(float(width) / geometry.scale, 4)
                if int(_safe_attr(shape, "Type", -1)) == _CDR_TEXT_SHAPE:
                    text = _safe_attr(shape, "Text")
                    story = _safe_attr(text, "Story")
                    item.update(
                        text=_get_text_content(text),
                        editable_text=story is not None,
                        font_family=_safe_attr(story, "Font"),
                        font_size_pt=_safe_attr(story, "Size"),
                        bold=_safe_attr(story, "Bold"),
                        italic=_safe_attr(story, "Italic"),
                        tracking=_safe_attr(story, "CharSpacing"),
                        alignment_id=_safe_attr(story, "Alignment"),
                        linked_frames=_safe_attr(text, "FramesInLink"),
                        overflow=_safe_attr(text, "Overflow"),
                    )
                items.append(item)

    return {
        "name": str(_safe_attr(doc, "FileName", "") or _safe_attr(doc, "Name", "Untitled")),
        "path": str(_safe_attr(doc, "FilePath", "") or ""),
        "modified": modified(doc),
        "document_unit": UNITS.get(unit),
        "document_unit_id": unit,
        "pages": int(doc.Pages.Count),
        "current_page": int(page.Index),
        "canvas": {
            "width": round(geometry.width, 3),
            "height": round(geometry.height, 3),
            "unit": "mm",
            "coordinate_space": "page_top_left",
        },
        "shape_count_returned": len(items),
        "truncated": truncated,
        "shapes": items,
    }


def _target_id(op: dict[str, Any]) -> str:
    target = op.get("target", op.get("shape_id", ""))
    if isinstance(target, dict):
        target = target.get("shape_id") or target.get("name") or ""
    if not target:
        raise ValueError("Operation target must contain shape_id or name")
    return str(target)


def _required_bounds(op: dict[str, Any]) -> Bounds:
    raw = op.get("bounds") or {}
    return Bounds(
        x=float(raw["x"]),
        y=float(raw["y"]),
        width=float(raw["width"]),
        height=float(raw["height"]),
    ).validate()


def apply_operations_raw(doc: Any, operations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not operations:
        raise ValueError("At least one operation is required")
    if len(operations) > 250:
        raise ValueError("A single transaction supports at most 250 operations")

    requested = {str(op["font_family"]).casefold() for op in operations if op.get("font_family")}
    if requested:
        missing = requested.difference(name.casefold() for name in font_families(doc.Application))
        if missing:
            raise ValueError(f"Unavailable in CorelDRAW: {sorted(missing)}. Use list_fonts first.")
    page = doc.ActivePage
    geometry = PageGeometry(doc, page)
    shape_index = ShapeIndex(page)
    results: list[dict[str, Any]] = []

    with _with_bottom_left_reference(doc):
        for index, op in enumerate(operations):
            name = str(op.get("op", "")).strip().lower()
            if not name:
                raise ValueError(f"Operation {index} is missing 'op'")

            if name in {"text.set_content", "text.set_style"}:
                shape = shape_index.resolve(_target_id(op))
                if int(shape.Type) != _CDR_TEXT_SHAPE:
                    raise ValueError("Select an editable text shape")
                old = _get_text_content(shape.Text)
                if "expected_text" in op and old != op["expected_text"]:
                    raise ValueError("The complete text story differs. Inspect before editing.")
                result = {"index": index, "op": name, "shape_id": str(shape.StaticID)}
                if name == "text.set_content":
                    _set_text_content(shape.Text, str(op.get("value", "")))
                    result["old"] = old
                else:
                    _style(shape, op)
                    result["font_family"] = shape.Text.Story.Font
                    result["font_size_pt"] = shape.Text.Story.Size
                results.append(result)

            elif name in {"shape.set_bounds", "shape.move", "shape.resize"}:
                shape = shape_index.resolve(_target_id(op))
                current = geometry.read(shape)
                if name == "shape.set_bounds":
                    desired = _required_bounds(op)
                elif name == "shape.move":
                    desired = Bounds(float(op["x"]), float(op["y"]), current.width, current.height)
                else:
                    desired = Bounds(current.x, current.y, float(op["width"]), float(op["height"]))
                left, bottom, _, _ = geometry.native(desired)
                shape.SetSize(desired.width * geometry.scale, desired.height * geometry.scale)
                shape.SetPosition(left, bottom)
                results.append({"index": index, "op": name, "shape_id": str(shape.StaticID), "bounds": desired.__dict__})

            elif name == "shape.create_rectangle":
                b = _required_bounds(op)
                left, bottom, right, top = geometry.native(b)
                radius = float(op.get("corner_radius", 0.0) or 0.0)
                shape = page.ActiveLayer.CreateRectangle(left, bottom, right, top, radius, radius, radius, radius)
                shape.Name = str(op.get("name") or f"rect_{shape.StaticID}")
                shape_index.add(shape)
                results.append({"index": index, "op": name, "shape_id": str(shape.StaticID), "name": shape.Name})

            elif name == "text.create_frame":
                b = _required_bounds(op)
                left, bottom, right, top = geometry.native(b)
                shape = page.ActiveLayer.CreateParagraphText(left, top, right, bottom, str(op.get("text", "")))
                shape.Name = str(op.get("name") or f"text_{shape.StaticID}")
                shape_index.add(shape)
                _style(shape, op)
                results.append({"index": index, "op": name, "shape_id": str(shape.StaticID), "name": shape.Name})

            elif name in {"outline.set", "outline.none"}:
                shape = shape_index.resolve(_target_id(op))
                if name == "outline.none":
                    shape.Outline.SetNoOutline()
                else:
                    width = float(op["stroke_mm"])
                    color = op["stroke"]
                    if not 0 < width <= 1000 or not isinstance(color, list) or len(color) not in (3, 4):
                        raise ValueError("Use a positive stroke_mm and RGB or CMYK component array")
                    if any(type(v) is not int or not 0 <= v <= (255 if len(color) == 3 else 100) for v in color):
                        raise ValueError("Invalid stroke components")
                    factory = doc.Application.CreateRGBColor if len(color) == 3 else doc.Application.CreateCMYKColor
                    shape.Outline.Type = 1
                    shape.Outline.Width = width * geometry.scale
                    shape.Outline.Color = factory(*color)
                results.append({"index": index, "op": name, "shape_id": str(shape.StaticID)})

            elif name in {"fill.set_cmyk", "fill.set_rgb"}:
                shape = shape_index.resolve(_target_id(op))
                if name.endswith("cmyk"):
                    values = op.get("value") or op.get("cmyk")
                    if not isinstance(values, list) or len(values) != 4:
                        raise ValueError("fill.set_cmyk requires value: [c,m,y,k]")
                    shape.Fill.UniformColor.CMYKAssign(*[int(v) for v in values])
                else:
                    values = op.get("value") or op.get("rgb")
                    if not isinstance(values, list) or len(values) != 3:
                        raise ValueError("fill.set_rgb requires value: [r,g,b]")
                    shape.Fill.UniformColor.RGBAssign(*[int(v) for v in values])
                results.append({"index": index, "op": name, "shape_id": str(shape.StaticID)})

            elif name == "shape.delete":
                shape = shape_index.resolve(_target_id(op))
                sid = str(shape.StaticID)
                shape.Delete()
                results.append({"index": index, "op": name, "shape_id": sid})

            elif name == "shape.rotate":
                shape = shape_index.resolve(_target_id(op))
                desired = float(op["angle_degrees"])
                current = float(_safe_attr(shape, "RotationAngle", 0.0) or 0.0)
                try:
                    shape.Rotate(desired - current)
                except Exception:
                    shape.RotationAngle = desired
                results.append({"index": index, "op": name, "shape_id": str(shape.StaticID), "absolute_angle_degrees": desired})

            elif name in {"append_page", "page.append", "page.add", "add_page"}:
                doc.AddPages(1)
                page = doc.Pages.Last
                page.Activate()
                width_mm = float(op.get("width_mm") or op.get("width") or 0.0)
                height_mm = float(op.get("height_mm") or op.get("height") or 0.0)
                if width_mm > 0 and height_mm > 0:
                    page.SetSize(width_mm * geometry.scale, height_mm * geometry.scale)
                geometry = PageGeometry(doc, page)
                shape_index = ShapeIndex(page)
                results.append({
                    "index": index,
                    "op": name,
                    "page_index": int(page.Index),
                    "total_pages": int(doc.Pages.Count),
                    "width_mm": geometry.width,
                    "height_mm": geometry.height,
                })

            else:
                raise ValueError(f"Unsupported operation: {name}")

    return results
