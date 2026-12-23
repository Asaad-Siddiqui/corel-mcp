"""Validated, atomic operation engine for live CorelDRAW edits.

Every operation is a small handler registered with :func:`operation`.  The
registry is the single source of truth for ``apply_operations``, for the
``get_capabilities`` catalog and for the Photoshop-parity map.

Constants follow the CorelDRAW VGCore type library (cdrShapeType,
cdrReferencePoint, ...).  All public geometry is page-top-left millimetres.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable

from core.coordinates import Bounds, bounds_to_corel, corel_bounds_to_top_left
from tools.text import _get_text_content, _set_text_bold, _set_text_content, _set_text_font, _set_text_size

# cdrReferencePoint.cdrBottomLeft.  (1 is cdrTopRight, which shifts every
# PositionX/PositionY read and SetPosition write by the shape's own size.)
_CDR_BOTTOM_LEFT = 5
_CDR_TEXT_SHAPE = 6
_CDR_BITMAP_SHAPE = 5
_CDR_GROUP_SHAPE = 7

_SHAPE_TYPE_NAMES = {
    1: "rectangle",
    2: "ellipse",
    3: "curve",
    4: "polygon",
    5: "bitmap",
    6: "text",
    7: "group",
    9: "guideline",
    10: "blend_group",
    11: "extrude_group",
    12: "ole_object",
    13: "contour_group",
    14: "dimension",
    15: "bevel_group",
    16: "drop_shadow_group",
    18: "artistic_media_group",
    19: "connector",
    20: "mesh_fill",
    21: "custom",
    22: "custom_effect_group",
    23: "symbol",
    26: "perfect_shape",
    27: "eps",
}

MAX_OPERATIONS = 250


def _safe_attr(obj: Any, name: str, default: Any = None) -> Any:
    try:
        return getattr(obj, name)
    except Exception:
        return default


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
    return _SHAPE_TYPE_NAMES.get(value, f"type_{value}")


def _is_text_shape(shape: Any) -> bool:
    return int(_safe_attr(shape, "Type", -1)) == _CDR_TEXT_SHAPE


def _with_bottom_left_reference(doc: Any):
    """Small context helper implemented as a generator-free object for COM."""
    class ReferenceScope:
        def __enter__(self):
            self.old = _safe_attr(doc, "ReferencePoint", None)
            try:
                doc.ReferencePoint = _CDR_BOTTOM_LEFT
            except Exception:
                self.old = None
            return self

        def __exit__(self, exc_type, exc, tb):
            if self.old is not None:
                try:
                    doc.ReferencePoint = self.old
                except Exception:
                    pass
    return ReferenceScope()


def shape_bounds(shape: Any, page_height: float) -> Bounds:
    """Top-left mm bounds; the caller must hold the bottom-left reference scope."""
    return corel_bounds_to_top_left(
        float(_safe_attr(shape, "PositionX", 0.0) or 0.0),
        float(_safe_attr(shape, "PositionY", 0.0) or 0.0),
        float(_safe_attr(shape, "SizeWidth", 0.0) or 0.0),
        float(_safe_attr(shape, "SizeHeight", 0.0) or 0.0),
        page_height,
    )


def describe_shape(shape: Any, page: Any, page_height: float, parent_path: list[str] | None = None) -> dict[str, Any]:
    b = shape_bounds(shape, page_height)
    item: dict[str, Any] = {
        "shape_id": str(_safe_attr(shape, "StaticID", "")),
        "name": str(_safe_attr(shape, "Name", "") or ""),
        "type": _shape_type_name(shape),
        "page": int(_safe_attr(page, "Index", 0) or 0),
        "layer": str(_safe_attr(_safe_attr(shape, "Layer", None), "Name", "") or ""),
        "parent_path": parent_path or [],
        "bounds": {"x": round(b.x, 3), "y": round(b.y, 3), "width": round(b.width, 3), "height": round(b.height, 3)},
        "locked": bool(_safe_attr(shape, "Locked", False)),
    }
    if _safe_attr(shape, "Visible", True) is False:
        item["visible"] = False
    if _is_text_shape(shape):
        try:
            item["text"] = _get_text_content(shape.Text)
            item["editable_text"] = True
        except Exception:
            item["editable_text"] = False
    return item


def describe_layers(page: Any) -> list[dict[str, Any]]:
    layers: list[dict[str, Any]] = []
    try:
        for layer in page.Layers:
            layers.append({
                "name": str(_safe_attr(layer, "Name", "") or ""),
                "visible": bool(_safe_attr(layer, "Visible", True)),
                "printable": bool(_safe_attr(layer, "Printable", True)),
                "locked": not bool(_safe_attr(layer, "Editable", True)),
                "shapes": int(_safe_attr(_safe_attr(layer, "Shapes", None), "Count", 0) or 0),
            })
    except Exception:
        pass
    return layers


def describe_pages(doc: Any) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    try:
        for item in doc.Pages:
            pages.append({
                "index": int(_safe_attr(item, "Index", len(pages) + 1) or len(pages) + 1),
                "name": str(_safe_attr(item, "Name", "") or ""),
                "width": round(float(item.SizeWidth), 3),
                "height": round(float(item.SizeHeight), 3),
            })
    except Exception:
        pass
    return pages


def inspect_document_raw(doc: Any, page_index: int = 0, include_shapes: bool = True, max_shapes: int = 1000) -> dict[str, Any]:
    page = doc.ActivePage if page_index == 0 else doc.Pages(page_index)
    page_height = float(page.SizeHeight)
    page_width = float(page.SizeWidth)
    items: list[dict[str, Any]] = []

    if include_shapes:
        with _with_bottom_left_reference(doc):
            for shape, parent_path in _walk_shapes(page.Shapes):
                if len(items) >= max_shapes:
                    break
                items.append(describe_shape(shape, page, page_height, parent_path))

    return {
        "name": str(_safe_attr(doc, "FileName", "") or _safe_attr(doc, "Name", "Untitled")),
        "path": str(_safe_attr(doc, "FilePath", "") or ""),
        "modified": bool(_safe_attr(doc, "Modified", _safe_attr(doc, "Dirty", False))),
        "pages": int(doc.Pages.Count),
        "current_page": int(page.Index),
        "canvas": {
            "width": round(page_width, 3),
            "height": round(page_height, 3),
            "unit": "mm",
            "coordinate_space": "page_top_left",
        },
        "page_list": describe_pages(doc),
        "layers": describe_layers(page),
        "shape_count_returned": len(items),
        "truncated": include_shapes and len(items) >= max_shapes,
        "shapes": items,
    }


# --------------------------------------------------------------------------
# Colours
# --------------------------------------------------------------------------

_NAMED_COLORS = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "red": (255, 0, 0),
    "green": (0, 128, 0),
    "blue": (0, 0, 255),
    "yellow": (255, 255, 0),
    "cyan": (0, 255, 255),
    "magenta": (255, 0, 255),
    "orange": (255, 165, 0),
    "gray": (128, 128, 128),
    "grey": (128, 128, 128),
    "gold": (212, 175, 55),
    "silver": (192, 192, 192),
}


def parse_color(value: Any) -> tuple[str, tuple[int, ...]]:
    """Normalise a public colour value to ("rgb", (r,g,b)) or ("cmyk", (c,m,y,k)).

    Accepted: "#RRGGBB", a colour name, [r,g,b], [c,m,y,k], {"rgb": [...]},
    {"cmyk": [...]}, {"hex": "#..."} or {"r":..,"g":..,"b":..}.
    """
    if isinstance(value, dict):
        if "rgb" in value:
            return parse_color(list(value["rgb"]))
        if "cmyk" in value:
            return parse_color(list(value["cmyk"]))
        if "hex" in value:
            return parse_color(str(value["hex"]))
        if all(k in value for k in ("r", "g", "b")):
            return parse_color([value["r"], value["g"], value["b"]])
        if all(k in value for k in ("c", "m", "y", "k")):
            return parse_color([value["c"], value["m"], value["y"], value["k"]])
        raise ValueError(f"Unrecognised colour: {value!r}")
    if isinstance(value, str):
        text = value.strip().lower()
        if text in _NAMED_COLORS:
            return "rgb", _NAMED_COLORS[text]
        digits = text.lstrip("#")
        if len(digits) == 3:
            digits = "".join(ch * 2 for ch in digits)
        if len(digits) == 6:
            try:
                return "rgb", tuple(int(digits[i:i + 2], 16) for i in (0, 2, 4))
            except ValueError:
                pass
        raise ValueError(f"Unrecognised colour: {value!r}")
    if isinstance(value, (list, tuple)):
        parts = [int(round(float(v))) for v in value]
        if len(parts) == 3:
            if any(p < 0 or p > 255 for p in parts):
                raise ValueError("RGB components must be 0-255")
            return "rgb", tuple(parts)
        if len(parts) == 4:
            if any(p < 0 or p > 100 for p in parts):
                raise ValueError("CMYK components must be 0-100")
            return "cmyk", tuple(parts)
    raise ValueError(f"Unrecognised colour: {value!r}")


def assign_color(color_obj: Any, value: Any) -> None:
    """Assign a public colour value onto an existing CorelDRAW Color object."""
    model, parts = parse_color(value)
    if model == "cmyk":
        color_obj.CMYKAssign(*parts)
    else:
        color_obj.RGBAssign(*parts)


# --------------------------------------------------------------------------
# Registry
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class OpSpec:
    name: str
    handler: Callable[["OpContext", dict[str, Any]], dict[str, Any] | None]
    summary: str
    params: str
    group: str
    aliases: tuple[str, ...] = ()


OPERATIONS: dict[str, OpSpec] = {}
_ALIASES: dict[str, str] = {}


def operation(name: str, summary: str, params: str = "", aliases: Iterable[str] = ()):
    """Register an operation handler under ``group.verb``."""

    def decorator(function):
        spec = OpSpec(
            name=name,
            handler=function,
            summary=summary,
            params=params,
            group=name.split(".", 1)[0],
            aliases=tuple(aliases),
        )
        OPERATIONS[name] = spec
        for alias in spec.aliases:
            _ALIASES[alias] = name
        return function

    return decorator


def resolve_operation(name: str) -> OpSpec:
    key = str(name or "").strip().lower()
    key = _ALIASES.get(key, key)
    spec = OPERATIONS.get(key)
    if spec is None:
        raise ValueError(f"Unsupported operation: {name}. Call get_capabilities for the operation catalog.")
    return spec


def operation_catalog() -> list[dict[str, Any]]:
    return [
        {"op": spec.name, "summary": spec.summary, "params": spec.params, **({"aliases": list(spec.aliases)} if spec.aliases else {})}
        for spec in sorted(OPERATIONS.values(), key=lambda s: s.name)
    ]


class OpContext:
    """Per-transaction state shared by all handlers."""

    def __init__(self, doc: Any):
        self.doc = doc
        self.page = doc.ActivePage
        self.page_height = float(self.page.SizeHeight)
        self.page_width = float(self.page.SizeWidth)
        self.shapes = ShapeIndex(self.page)

    @property
    def app(self) -> Any:
        app = _safe_attr(self.doc, "Application", None)
        if app is None:
            raise RuntimeError("This operation needs the CorelDRAW Application object")
        return app

    # -- page / index -------------------------------------------------------
    def set_page(self, page: Any) -> None:
        self.page = page
        self.page_height = float(page.SizeHeight)
        self.page_width = float(page.SizeWidth)
        self.shapes = ShapeIndex(page)

    def reindex(self) -> None:
        self.set_page(self.page)

    @property
    def layer(self) -> Any:
        return self.page.ActiveLayer

    def find_layer(self, name: str) -> Any:
        for layer in self.page.Layers:
            if str(_safe_attr(layer, "Name", "")) == str(name):
                return layer
        raise ValueError(f"Layer not found on active page: {name}")

    # -- targets ------------------------------------------------------------
    def shape(self, op: dict[str, Any], key: str = "shape_id") -> Any:
        if key == "shape_id":
            return self.shapes.resolve(_target_id(op))
        value = op.get(key)
        if isinstance(value, dict):
            value = value.get("shape_id") or value.get("name")
        if not value:
            raise ValueError(f"Operation requires '{key}'")
        return self.shapes.resolve(str(value))

    def shape_list(self, op: dict[str, Any], key: str = "shape_ids", minimum: int = 1) -> list[Any]:
        raw = op.get(key)
        if raw is None and key == "shape_ids" and (op.get("shape_id") or op.get("target")):
            raw = [_target_id(op)]
        if isinstance(raw, str):
            raw = [part.strip() for part in raw.split(",") if part.strip()]
        if not isinstance(raw, list) or len(raw) < minimum:
            raise ValueError(f"Operation requires '{key}' with at least {minimum} shape(s)")
        return [self.shapes.resolve(str(item)) for item in raw]

    def shape_range(self, shapes: list[Any]) -> Any:
        shape_range = self.app.CreateShapeRange()
        for shape in shapes:
            shape_range.Add(shape)
        return shape_range

    # -- geometry -----------------------------------------------------------
    def bounds_of(self, shape: Any) -> Bounds:
        return shape_bounds(shape, self.page_height)

    def place(self, shape: Any, bounds: Bounds) -> None:
        left, bottom, _, _ = bounds_to_corel(bounds, self.page_height)
        shape.SetSize(bounds.width, bounds.height)
        shape.SetPosition(left, bottom)

    def move_to(self, shape: Any, x: float, y: float) -> None:
        current = self.bounds_of(shape)
        shape.SetPosition(float(x), self.page_height - float(y) - current.height)

    def corel_y(self, y: float) -> float:
        return self.page_height - float(y)

    # -- colours ------------------------------------------------------------
    def color(self, value: Any) -> Any:
        model, parts = parse_color(value)
        if model == "cmyk":
            return self.app.CreateCMYKColor(*parts)
        return self.app.CreateRGBColor(*parts)

    def register(self, shape: Any, name: str | None, default_prefix: str) -> dict[str, Any]:
        shape.Name = str(name or f"{default_prefix}_{shape.StaticID}")
        self.shapes.add(shape)
        return {"shape_id": str(shape.StaticID), "name": shape.Name}


def _target_id(op: dict[str, Any]) -> str:
    target = op.get("target", op.get("shape_id", ""))
    if isinstance(target, dict):
        target = target.get("shape_id") or target.get("name") or ""
    if not target:
        raise ValueError("Operation target must contain shape_id or name")
    return str(target)


def _required_bounds(op: dict[str, Any]) -> Bounds:
    raw = op.get("bounds") or {}
    try:
        return Bounds(
            x=float(raw["x"]),
            y=float(raw["y"]),
            width=float(raw["width"]),
            height=float(raw["height"]),
        ).validate()
    except KeyError as exc:
        raise ValueError(f"bounds requires x, y, width and height (missing {exc.args[0]})") from exc


def _sid(shape: Any) -> str:
    return str(shape.StaticID)


def apply_operations_raw(doc: Any, operations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not operations:
        raise ValueError("At least one operation is required")
    if len(operations) > MAX_OPERATIONS:
        raise ValueError(f"A single transaction supports at most {MAX_OPERATIONS} operations")

    results: list[dict[str, Any]] = []
    with _with_bottom_left_reference(doc):
        ctx = OpContext(doc)
        for index, op in enumerate(operations):
            if not isinstance(op, dict):
                raise ValueError(f"Operation {index} must be an object")
            name = str(op.get("op", "")).strip().lower()
            if not name:
                raise ValueError(f"Operation {index} is missing 'op'")
            spec = resolve_operation(name)
            try:
                payload = spec.handler(ctx, op) or {}
            except (ValueError, KeyError) as exc:
                detail = f"missing parameter {exc.args[0]!r}" if isinstance(exc, KeyError) else str(exc)
                raise ValueError(f"Operation {index} ({name}): {detail}") from exc
            results.append({"index": index, "op": name, **payload})
    return results


# --------------------------------------------------------------------------
# Core operations (0.2.x contract)
# --------------------------------------------------------------------------


@operation("text.set_content", "Replace the text of a text shape.", "shape_id, value")
def _text_set_content(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    old = _get_text_content(shape.Text)
    _set_text_content(shape.Text, str(op.get("value", "")))
    return {"shape_id": _sid(shape), "old": old}


def apply_text_style(ctx: OpContext, shape: Any, op: dict[str, Any]) -> list[str]:
    """Apply the shared typography fields; returns the names that were set."""
    text = shape.Text
    changed: list[str] = []
    if op.get("font_family"):
        _set_text_font(text, str(op["font_family"]))
        changed.append("font_family")
    if float(op.get("font_size_pt", 0) or 0) > 0:
        _set_text_size(text, float(op["font_size_pt"]))
        changed.append("font_size_pt")
    if "bold" in op:
        _set_text_bold(text, bool(op["bold"]))
        changed.append("bold")
    extended = [key for key in ("italic", "underline", "alignment", "tracking", "line_spacing", "all_caps") if key in op]
    if extended:
        story = text.Story
        if "italic" in op:
            story.Italic = bool(op["italic"])
        if "underline" in op:
            story.Underline = 1 if op["underline"] else 0  # cdrSingleThinFontLine / cdrNoFontLine
        if "alignment" in op:
            key = str(op["alignment"]).strip().lower()
            if key not in TEXT_ALIGNMENTS:
                raise ValueError(f"alignment must be one of: {', '.join(TEXT_ALIGNMENTS)}")
            story.Alignment = TEXT_ALIGNMENTS[key]
        if "tracking" in op:
            story.CharSpacing = float(op["tracking"])
        if "line_spacing" in op:
            story.LineSpacing = float(op["line_spacing"])
        if "all_caps" in op:
            story.Case = 2 if op["all_caps"] else 0  # cdrAllCapsFontCase / cdrNormalFontCase
        changed.extend(extended)
    if op.get("color") is not None:
        assign_color(shape.Fill.UniformColor, op["color"])
        changed.append("color")
    return changed


# cdrAlignment
TEXT_ALIGNMENTS = {"left": 1, "right": 2, "center": 3, "justify": 4, "force_justify": 5}


@operation(
    "text.set_style",
    "Typography for a whole text shape.",
    "shape_id, font_family?, font_size_pt?, bold?, italic?, underline?, alignment?(left|center|right|justify|force_justify), "
    "color?, tracking?(char spacing %), line_spacing?(% of char height), all_caps?",
)
def _text_set_style(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    return {"shape_id": _sid(shape), "changed": apply_text_style(ctx, shape, op)}


@operation(
    "shape.set_bounds",
    "Set position and size in one step.",
    "shape_id, bounds{x,y,width,height}",
)
def _shape_set_bounds(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    desired = _required_bounds(op)
    ctx.place(shape, desired)
    return {"shape_id": _sid(shape), "bounds": desired.__dict__}


@operation("shape.move", "Move a shape so its top-left corner is at x,y.", "shape_id, x, y")
def _shape_move(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    current = ctx.bounds_of(shape)
    desired = Bounds(float(op["x"]), float(op["y"]), current.width, current.height)
    ctx.place(shape, desired)
    return {"shape_id": _sid(shape), "bounds": desired.__dict__}


@operation("shape.resize", "Resize a shape, keeping its top-left corner.", "shape_id, width, height")
def _shape_resize(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    current = ctx.bounds_of(shape)
    desired = Bounds(current.x, current.y, float(op["width"]), float(op["height"])).validate()
    ctx.place(shape, desired)
    return {"shape_id": _sid(shape), "bounds": desired.__dict__}


@operation(
    "shape.create_rectangle",
    "Create a rectangle.",
    "bounds{x,y,width,height}, corner_radius?, name?, fill?, outline?{width,color}|'none', opacity?",
)
def _shape_create_rectangle(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    b = _required_bounds(op)
    left, bottom, right, top = bounds_to_corel(b, ctx.page_height)
    radius = float(op.get("corner_radius", 0.0) or 0.0)
    shape = None
    if radius > 0:
        # CreateRectangle2 takes the radius in document units (mm); the older
        # CreateRectangle corner arguments are integer roundness values.
        try:
            shape = ctx.layer.CreateRectangle2(left, bottom, b.width, b.height, radius, radius, radius, radius)
        except Exception:
            shape = None
    if shape is None:
        shape = ctx.layer.CreateRectangle(left, bottom, right, top, radius, radius, radius, radius)
    result = ctx.register(shape, op.get("name"), "rect")
    apply_shape_style(ctx, shape, op)
    return result


@operation(
    "text.create_frame",
    "Create a paragraph text frame.",
    "bounds{x,y,width,height}, text, name?, plus any text.set_style field",
)
def _text_create_frame(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    b = _required_bounds(op)
    left, bottom, right, top = bounds_to_corel(b, ctx.page_height)
    shape = ctx.layer.CreateParagraphText(left, top, right, bottom, str(op.get("text", "")))
    result = ctx.register(shape, op.get("name"), "text")
    apply_text_style(ctx, shape, op)
    return result


def _fill_values(op: dict[str, Any], key: str, count: int) -> list[int]:
    values = op.get("value") or op.get(key)
    if not isinstance(values, list) or len(values) != count:
        letters = "c,m,y,k" if count == 4 else "r,g,b"
        raise ValueError(f"fill.set_{key} requires value: [{letters}]")
    return [int(v) for v in values]


@operation("fill.set_cmyk", "Uniform CMYK fill.", "shape_id, value[c,m,y,k]")
def _fill_set_cmyk(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.Fill.UniformColor.CMYKAssign(*_fill_values(op, "cmyk", 4))
    return {"shape_id": _sid(shape)}


@operation("fill.set_rgb", "Uniform RGB fill.", "shape_id, value[r,g,b]")
def _fill_set_rgb(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.Fill.UniformColor.RGBAssign(*_fill_values(op, "rgb", 3))
    return {"shape_id": _sid(shape)}


@operation("shape.delete", "Delete a shape.", "shape_id")
def _shape_delete(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    sid = _sid(shape)
    shape.Delete()
    ctx.shapes.by_id.pop(sid, None)
    return {"shape_id": sid}


@operation(
    "shape.rotate",
    "Rotate to an absolute angle, or by a delta with relative=true (counter-clockwise positive).",
    "shape_id, angle_degrees, relative?",
)
def _shape_rotate(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    angle = float(op["angle_degrees"])
    current = float(_safe_attr(shape, "RotationAngle", 0.0) or 0.0)
    if op.get("relative"):
        shape.Rotate(angle)
        return {"shape_id": _sid(shape), "absolute_angle_degrees": current + angle}
    try:
        shape.Rotate(angle - current)
    except Exception:
        shape.RotationAngle = angle
    return {"shape_id": _sid(shape), "absolute_angle_degrees": angle}


@operation("shape.rename", "Rename a shape.", "shape_id, name")
def _shape_rename(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    name = str(op.get("name") or "").strip()
    if not name:
        raise ValueError("shape.rename requires a non-empty name")
    old = str(_safe_attr(shape, "Name", "") or "")
    shape.Name = name
    ctx.shapes.by_name.setdefault(name, []).append(shape)
    if old in ctx.shapes.by_name:
        ctx.shapes.by_name[old] = [s for s in ctx.shapes.by_name[old] if s is not shape]
    return {"shape_id": _sid(shape), "old": old, "name": name}


@operation(
    "page.append",
    "Add a page at the end and make it the active page for the rest of the batch.",
    "width_mm?, height_mm?",
    aliases=("append_page", "page.add", "add_page"),
)
def _page_append(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    doc = ctx.doc
    doc.AddPages(1)
    page = doc.Pages.Last
    page.Activate()
    width_mm = float(op.get("width_mm") or op.get("width") or 0.0)
    height_mm = float(op.get("height_mm") or op.get("height") or 0.0)
    if width_mm > 0 and height_mm > 0:
        page.SetSize(width_mm, height_mm)
    ctx.set_page(page)
    return {
        "page_index": int(page.Index),
        "total_pages": int(doc.Pages.Count),
        "width_mm": float(page.SizeWidth),
        "height_mm": float(page.SizeHeight),
    }


def apply_shape_style(ctx: OpContext, shape: Any, op: dict[str, Any]) -> None:
    """Optional fill / outline / opacity accepted by every create operation."""
    if "fill" in op:
        fill = op["fill"]
        if fill is None or (isinstance(fill, str) and fill.strip().lower() == "none"):
            shape.Fill.ApplyNoFill()
        else:
            assign_color(shape.Fill.UniformColor, fill)
    if "outline" in op:
        outline = op["outline"]
        if outline is None or (isinstance(outline, str) and outline.strip().lower() == "none"):
            shape.Outline.SetNoOutline()
        elif isinstance(outline, dict):
            if "width" in outline:
                shape.Outline.Width = float(outline["width"])
            if outline.get("color") is not None:
                assign_color(shape.Outline.Color, outline["color"])
        else:
            raise ValueError("outline must be 'none' or {width, color}")
    if "opacity" in op:
        set_opacity(shape, float(op["opacity"]))


def set_opacity(shape: Any, opacity: float) -> None:
    if opacity < 0 or opacity > 100:
        raise ValueError("opacity must be between 0 and 100")
    if opacity >= 100:
        shape.Transparency.ApplyNoTransparency()
    else:
        shape.Transparency.ApplyUniformTransparency(int(round(100 - opacity)))


# Register the extended catalog (shapes, effects, text, layers, pages, recipes).
from core import operations_extended  # noqa: E402,F401
