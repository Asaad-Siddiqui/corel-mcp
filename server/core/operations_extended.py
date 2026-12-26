"""Extended operation catalog: the CorelDRAW counterparts of a raster-editor tool set.

Handlers here are registered into ``core.operations.OPERATIONS``.  Method
names and argument orders follow the CorelDRAW VGCore type library.
"""

from __future__ import annotations

import os
from typing import Any

from core.coordinates import Bounds, bounds_to_corel
from core.operations import (
    OpContext,
    _CDR_BITMAP_SHAPE,
    _CDR_GROUP_SHAPE,
    _is_text_shape,
    _required_bounds,
    _safe_attr,
    _sid,
    apply_shape_style,
    apply_text_style,
    assign_color,
    operation,
    set_opacity,
)

_MAX_COPIES = 500


def _choice(op: dict[str, Any], key: str, table: dict[str, Any], default: str | None = None) -> Any:
    raw = op.get(key, default)
    if raw is None:
        raise ValueError(f"'{key}' is required: one of {', '.join(table)}")
    name = str(raw).strip().lower().replace(" ", "_").replace("-", "_")
    if name not in table:
        raise ValueError(f"'{key}' must be one of: {', '.join(table)}")
    return table[name]


def _omitted() -> Any:
    """Placeholder that leaves an optional COM argument at CorelDRAW's default."""
    try:
        import pythoncom

        return pythoncom.Missing
    except Exception:
        return None


def _ids(shapes: Any) -> list[str]:
    result: list[str] = []
    try:
        for shape in shapes:
            result.append(_sid(shape))
    except Exception:
        pass
    return result


def _require_bitmap(shape: Any, op_name: str) -> Any:
    if int(_safe_attr(shape, "Type", -1)) != _CDR_BITMAP_SHAPE:
        raise ValueError(f"{op_name} needs a bitmap shape; run shape.convert_to_bitmap first")
    return shape.Bitmap


def _require_text(shape: Any, op_name: str) -> Any:
    if not _is_text_shape(shape):
        raise ValueError(f"{op_name} needs a text shape")
    return shape.Text


# --------------------------------------------------------------------------
# Creating shapes
# --------------------------------------------------------------------------

_STYLE_PARAMS = "name?, fill?, outline?{width,color}|'none', opacity?"


@operation("shape.create_ellipse", "Create an ellipse inside a bounding box.", f"bounds{{x,y,width,height}}, {_STYLE_PARAMS}")
def _create_ellipse(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    left, bottom, right, top = bounds_to_corel(_required_bounds(op), ctx.page_height)
    shape = ctx.layer.CreateEllipse(left, top, right, bottom)
    result = ctx.register(shape, op.get("name"), "ellipse")
    apply_shape_style(ctx, shape, op)
    return result


@operation("shape.create_line", "Create a straight line segment.", f"x1, y1, x2, y2, {_STYLE_PARAMS}")
def _create_line(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.layer.CreateLineSegment(
        float(op["x1"]), ctx.corel_y(op["y1"]), float(op["x2"]), ctx.corel_y(op["y2"])
    )
    result = ctx.register(shape, op.get("name"), "line")
    apply_shape_style(ctx, shape, op)
    return result


@operation(
    "shape.create_polygon",
    "Create a regular polygon or star inside a bounding box.",
    f"bounds{{x,y,width,height}}, sides?(default 5), star?, sharpness?(1-99, stars only), {_STYLE_PARAMS}",
)
def _create_polygon(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    b = _required_bounds(op)
    left, bottom, right, top = bounds_to_corel(b, ctx.page_height)
    sides = int(op.get("sides", 5))
    if sides < 3 or sides > 500:
        raise ValueError("sides must be between 3 and 500")
    shape = ctx.layer.CreatePolygon(left, top, right, bottom, sides)
    if op.get("star"):
        polygon = shape.Polygon
        polygon.Type = 1  # cdrStar
        if "sharpness" in op:
            polygon.Sharpness = int(op["sharpness"])
        ctx.place(shape, b)
    result = ctx.register(shape, op.get("name"), "polygon")
    apply_shape_style(ctx, shape, op)
    return result


def _imported_shape(ctx: OpContext) -> Any:
    """Layer.Import leaves the imported objects selected."""
    selection = ctx.doc.SelectionRange
    count = int(selection.Count)
    if count == 0:
        raise RuntimeError("CorelDRAW imported nothing from the file")
    if count == 1:
        return selection.Item(1)
    return selection.Group()


def _import_file(ctx: OpContext, path: str) -> Any:
    if not os.path.isabs(path):
        raise ValueError("path must be absolute")
    if not os.path.isfile(path):
        raise ValueError(f"File not found: {path}")
    ctx.layer.Import(path)
    return _imported_shape(ctx)


def _fit_size(width: float, height: float, want_w: float, want_h: float) -> tuple[float, float]:
    if want_w > 0 and want_h > 0:
        return want_w, want_h
    if want_w > 0 and width > 0:
        return want_w, height * want_w / width
    if want_h > 0 and height > 0:
        return width * want_h / height, want_h
    return width, height


@operation(
    "image.place",
    "Import an image or vector file (PNG, JPEG, PSD, TIFF, SVG, PDF, AI, ...) as a shape on the active layer.",
    "path(absolute), x?, y?, width?, height? (one of width/height keeps the aspect ratio), name?, opacity?",
)
def _image_place(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = _import_file(ctx, str(op.get("path", "")))
    current = ctx.bounds_of(shape)
    width, height = _fit_size(current.width, current.height, float(op.get("width", 0) or 0), float(op.get("height", 0) or 0))
    ctx.place(shape, Bounds(float(op.get("x", current.x)), float(op.get("y", current.y)), width, height).validate())
    result = ctx.register(shape, op.get("name"), "image")
    if "opacity" in op:
        set_opacity(shape, float(op["opacity"]))
    b = ctx.bounds_of(shape)
    result["bounds"] = {"x": round(b.x, 3), "y": round(b.y, 3), "width": round(b.width, 3), "height": round(b.height, 3)}
    return result


# --------------------------------------------------------------------------
# Transforming shapes
# --------------------------------------------------------------------------


@operation("shape.move_by", "Move a shape by an offset (dy positive = down).", "shape_id, dx, dy")
def _move_by(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.Move(float(op.get("dx", 0)), -float(op.get("dy", 0)))
    return {"shape_id": _sid(shape)}


@operation(
    "shape.scale",
    "Scale a shape by a percentage.",
    "shape_id, percent, percent_y?(non-uniform), anchor?(center|top_left, default center)",
)
def _scale(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    factor_x = float(op["percent"]) / 100.0
    factor_y = float(op.get("percent_y", op["percent"])) / 100.0
    if factor_x <= 0 or factor_y <= 0:
        raise ValueError("percent must be greater than zero")
    current = ctx.bounds_of(shape)
    width, height = current.width * factor_x, current.height * factor_y
    if str(op.get("anchor", "center")).lower() == "top_left":
        x, y = current.x, current.y
    else:
        x = current.x + (current.width - width) / 2
        y = current.y + (current.height - height) / 2
    desired = Bounds(x, y, width, height).validate()
    ctx.place(shape, desired)
    return {"shape_id": _sid(shape), "bounds": desired.__dict__}


@operation("shape.flip", "Mirror a shape.", "shape_id, axis(horizontal|vertical|both)")
def _flip(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.Flip(_choice(op, "axis", {"horizontal": 1, "vertical": 2, "both": 3}))
    return {"shape_id": _sid(shape)}


@operation("shape.skew", "Skew (shear) a shape.", "shape_id, angle_x?, angle_y?")
def _skew(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.Skew(float(op.get("angle_x", 0)), float(op.get("angle_y", 0)))
    return {"shape_id": _sid(shape)}


@operation(
    "shape.fit_to_page",
    "Scale a shape to the page, keeping its aspect ratio, and centre it.",
    "shape_id, mode?(fit|fill, default fit), margin?(mm)",
)
def _fit_to_page(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    margin = float(op.get("margin", 0) or 0)
    avail_w, avail_h = ctx.page_width - 2 * margin, ctx.page_height - 2 * margin
    current = ctx.bounds_of(shape)
    if current.width <= 0 or current.height <= 0 or avail_w <= 0 or avail_h <= 0:
        raise ValueError("shape or page has no usable size")
    ratios = (avail_w / current.width, avail_h / current.height)
    factor = max(ratios) if str(op.get("mode", "fit")).lower() == "fill" else min(ratios)
    width, height = current.width * factor, current.height * factor
    desired = Bounds((ctx.page_width - width) / 2, (ctx.page_height - height) / 2, width, height)
    ctx.place(shape, desired)
    return {"shape_id": _sid(shape), "bounds": desired.__dict__}


_EDGES = ("left", "center", "right", "top", "middle", "bottom")


def _aligned(edge: str, b: Bounds, ref: Bounds) -> tuple[float, float]:
    if edge == "left":
        return ref.x, b.y
    if edge == "center":
        return ref.x + (ref.width - b.width) / 2, b.y
    if edge == "right":
        return ref.x + ref.width - b.width, b.y
    if edge == "top":
        return b.x, ref.y
    if edge == "middle":
        return b.x, ref.y + (ref.height - b.height) / 2
    return b.x, ref.y + ref.height - b.height


@operation(
    "shape.align",
    "Align shapes to the page or to a reference shape. Use two ops for both axes (e.g. center then middle).",
    "shape_ids[], edge(left|center|right|top|middle|bottom), to?('page' or a shape id, default page)",
)
def _align(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shapes = ctx.shape_list(op)
    edge = str(op.get("edge", "")).lower()
    if edge not in _EDGES:
        raise ValueError(f"edge must be one of: {', '.join(_EDGES)}")
    to = op.get("to", "page")
    if str(to).lower() == "page":
        reference = Bounds(0.0, 0.0, ctx.page_width, ctx.page_height)
    else:
        reference = ctx.bounds_of(ctx.shapes.resolve(str(to)))
    for shape in shapes:
        ctx.move_to(shape, *_aligned(edge, ctx.bounds_of(shape), reference))
    return {"shape_ids": [_sid(s) for s in shapes], "edge": edge}


@operation(
    "shape.distribute",
    "Space three or more shapes evenly between the first and the last, or with a fixed gap.",
    "shape_ids[], direction(horizontal|vertical), gap?(mm between shapes)",
)
def _distribute(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    horizontal = _choice(op, "direction", {"horizontal": True, "vertical": False})
    minimum = 2 if "gap" in op else 3
    pairs = [(shape, ctx.bounds_of(shape)) for shape in ctx.shape_list(op, minimum=minimum)]
    pairs.sort(key=lambda p: p[1].x if horizontal else p[1].y)
    sizes = [b.width if horizontal else b.height for _, b in pairs]
    start = pairs[0][1].x if horizontal else pairs[0][1].y
    if "gap" in op:
        gap = float(op["gap"])
    else:
        last = pairs[-1][1]
        span = (last.x + last.width if horizontal else last.y + last.height) - start
        gap = (span - sum(sizes)) / (len(pairs) - 1)
    cursor = start
    for (shape, b), size in zip(pairs, sizes):
        ctx.move_to(shape, cursor if horizontal else b.x, b.y if horizontal else cursor)
        cursor += size + gap
    return {"shape_ids": [_sid(s) for s, _ in pairs], "gap": round(gap, 4)}


@operation(
    "shape.order",
    "Change stacking order.",
    "shape_id, action(front|back|forward|backward|above|below), reference?(shape id, for above/below)",
)
def _order(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    action = _choice(op, "action", {k: k for k in ("front", "back", "forward", "backward", "above", "below")})
    if action == "front":
        shape.OrderToFront()
    elif action == "back":
        shape.OrderToBack()
    elif action == "forward":
        shape.OrderForwardOne()
    elif action == "backward":
        shape.OrderBackOne()
    else:
        reference = ctx.shape(op, "reference")
        if action == "above":
            shape.OrderFrontOf(reference)
        else:
            shape.OrderBackOf(reference)
    return {"shape_id": _sid(shape), "action": action}


# --------------------------------------------------------------------------
# Shape properties
# --------------------------------------------------------------------------

# cdrMergeMode, keyed by the usual raster-editor blend-mode names.
BLEND_MODES = {
    "normal": 0,
    "multiply": 9,
    "screen": 28,
    "overlay": 29,
    "soft_light": 30,
    "hard_light": 31,
    "color_dodge": 33,
    "color_burn": 34,
    "darken": 12,
    "lighten": 11,
    "difference": 24,
    "exclusion": 36,
    "hue": 15,
    "saturation": 16,
    "color": 14,
    "luminosity": 17,
    "add": 7,
    "linear_dodge": 7,
    "subtract": 8,
    "divide": 10,
}


@operation("shape.set_opacity", "Uniform opacity (100 = opaque, 0 = invisible).", "shape_id, opacity")
def _set_opacity(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    set_opacity(shape, float(op["opacity"]))
    return {"shape_id": _sid(shape)}


@operation("shape.set_blend_mode", "Blend (merge) mode of a shape.", f"shape_id, mode({'|'.join(BLEND_MODES)})")
def _set_blend_mode(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    mode = _choice(op, "mode", BLEND_MODES)
    transparency = shape.Transparency
    if int(_safe_attr(transparency, "Type", 0) or 0) == 0:
        # A merge mode only exists on a transparency; 0% keeps the shape opaque.
        transparency.ApplyUniformTransparency(0)
    transparency.MergeMode = mode
    return {"shape_id": _sid(shape)}


@operation("shape.set_visible", "Show or hide a shape.", "shape_id, visible")
def _set_visible(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.Visible = bool(op["visible"])
    return {"shape_id": _sid(shape)}


@operation("shape.set_locked", "Lock or unlock a shape.", "shape_id, locked")
def _set_locked(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.Locked = bool(op["locked"])
    return {"shape_id": _sid(shape)}


@operation("shape.duplicate", "Duplicate a shape with an optional offset (dy positive = down).", "shape_id, dx?, dy?, name?")
def _duplicate(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    copy = shape.Duplicate(float(op.get("dx", 0)), -float(op.get("dy", 0)))
    return ctx.register(copy, op.get("name"), "copy")


def _grid_copies(ctx: OpContext, shape: Any, columns: int, rows: int, gap_x: float, gap_y: float) -> list[str]:
    if columns < 1 or rows < 1:
        raise ValueError("columns and rows must be at least 1")
    if columns * rows - 1 > _MAX_COPIES:
        raise ValueError(f"A grid may create at most {_MAX_COPIES} copies")
    size = ctx.bounds_of(shape)
    created: list[str] = []
    for row in range(rows):
        for column in range(columns):
            if row == 0 and column == 0:
                continue
            copy = shape.Duplicate(column * (size.width + gap_x), -row * (size.height + gap_y))
            ctx.shapes.add(copy)
            created.append(_sid(copy))
    return created


@operation(
    "shape.step_repeat",
    "Fill a grid with copies of a shape (the original is the top-left cell).",
    "shape_id, columns, rows, gap_x?(mm), gap_y?(mm)",
)
def _step_repeat(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    created = _grid_copies(
        ctx, shape, int(op.get("columns", 1)), int(op.get("rows", 1)), float(op.get("gap_x", 0)), float(op.get("gap_y", 0))
    )
    return {"shape_id": _sid(shape), "created": created}


@operation("shape.group", "Group shapes.", "shape_ids[] (2 or more), name?")
def _group(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    group = ctx.shape_range(ctx.shape_list(op, minimum=2)).Group()
    return ctx.register(group, op.get("name"), "group")


@operation("shape.ungroup", "Ungroup a group.", "shape_id, all?(also ungroup nested groups)")
def _ungroup(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    if int(_safe_attr(shape, "Type", -1)) != _CDR_GROUP_SHAPE:
        raise ValueError("shape.ungroup needs a group shape")
    members = shape.UngroupAllEx() if op.get("all") else shape.UngroupEx()
    ids = _ids(members)
    ctx.reindex()
    return {"shape_ids": ids}


@operation(
    "shape.boolean",
    "Weld, trim or intersect one shape with another.",
    "mode(weld|trim|intersect), shape_id(source), other(shape acted on), keep_source?, keep_other?, name?",
)
def _boolean(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    source = ctx.shape(op)
    other = ctx.shape(op, "other")
    method = _choice(op, "mode", {"weld": "Weld", "union": "Weld", "trim": "Trim", "subtract": "Trim", "intersect": "Intersect"})
    result = getattr(source, method)(other, bool(op.get("keep_source", False)), bool(op.get("keep_other", False)))
    ctx.reindex()
    if op.get("name"):
        result.Name = str(op["name"])
        ctx.shapes.add(result)
    return {"shape_id": _sid(result)}


@operation("shape.convert_to_curves", "Convert a shape (or text) to curves.", "shape_id")
def _convert_to_curves(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.ConvertToCurves()
    return {"shape_id": _sid(shape)}


_IMAGE_MODES = {"bw": 0, "grayscale": 2, "rgb": 4, "cmyk": 5}


@operation(
    "shape.convert_to_bitmap",
    "Rasterize a shape into a bitmap.",
    "shape_id, dpi?(default 300), mode?(rgb|cmyk|grayscale|bw), transparent?(default true), name?",
)
def _convert_to_bitmap(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    dpi = int(op.get("dpi", 300))
    if dpi < 10 or dpi > 2400:
        raise ValueError("dpi must be between 10 and 2400")
    name = op.get("name") or _safe_attr(shape, "Name", "") or None
    # ConvertToBitmapEx(Mode, Dithered, Transparent, Resolution, AntiAliasing, UseColorProfile)
    bitmap = shape.ConvertToBitmapEx(_choice(op, "mode", _IMAGE_MODES, "rgb"), False, bool(op.get("transparent", True)), dpi, 1, True)
    ctx.reindex()
    return ctx.register(bitmap, name, "bitmap")


@operation("shape.convert_to_symbol", "Turn a shape into a reusable symbol instance.", "shape_id, name(symbol name)")
def _convert_to_symbol(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    name = str(op.get("name") or "").strip()
    if not name:
        raise ValueError("shape.convert_to_symbol requires a symbol name")
    symbol = shape.ConvertToSymbol(name)
    ctx.reindex()
    return {"shape_id": _sid(symbol), "symbol": name}


@operation("shape.move_to_layer", "Move a shape to another layer of the active page.", "shape_id, layer")
def _move_to_layer(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    layer = ctx.find_layer(str(op.get("layer", "")))
    shape.MoveToLayer(layer)
    return {"shape_id": _sid(shape), "layer": str(layer.Name)}


# --------------------------------------------------------------------------
# Fill and outline
# --------------------------------------------------------------------------


@operation("fill.set", "Uniform fill from any colour value.", "shape_id, color('#RRGGBB'|name|[r,g,b]|[c,m,y,k])")
def _fill_set(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    assign_color(shape.Fill.UniformColor, op["color"])
    return {"shape_id": _sid(shape)}


@operation("fill.none", "Remove the fill.", "shape_id")
def _fill_none(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.Fill.ApplyNoFill()
    return {"shape_id": _sid(shape)}


_FOUNTAIN_TYPES = {"linear": 1, "radial": 2, "conical": 3, "square": 4}


@operation(
    "fill.gradient",
    "Two-colour fountain (gradient) fill.",
    "shape_id, start, end (colours), type?(linear|radial|conical|square), angle?(degrees, 0 = left to right, 90 = bottom to top)",
)
def _fill_gradient(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.Fill.ApplyFountainFill(
        ctx.color(op["start"]), ctx.color(op["end"]), _choice(op, "type", _FOUNTAIN_TYPES, "linear"), float(op.get("angle", 0))
    )
    return {"shape_id": _sid(shape)}


_LINE_JOINS = {"miter": 0, "round": 1, "bevel": 2}
_LINE_CAPS = {"butt": 0, "round": 1, "square": 2}


@operation(
    "outline.set",
    "Outline (stroke) width, colour and corners.",
    "shape_id, width?(mm), color?, behind_fill?, join?(miter|round|bevel), caps?(butt|round|square)",
)
def _outline_set(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    outline = shape.Outline
    if "width" in op:
        width = float(op["width"])
        if width <= 0:
            raise ValueError("width must be greater than zero; use outline.none to remove the outline")
        outline.Width = width
    if op.get("color") is not None:
        assign_color(outline.Color, op["color"])
    if "behind_fill" in op:
        outline.BehindFill = bool(op["behind_fill"])
    if "join" in op:
        outline.LineJoin = _choice(op, "join", _LINE_JOINS)
    if "caps" in op:
        outline.LineCaps = _choice(op, "caps", _LINE_CAPS)
    return {"shape_id": _sid(shape)}


@operation("outline.none", "Remove the outline.", "shape_id")
def _outline_none(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.Outline.SetNoOutline()
    return {"shape_id": _sid(shape)}


# --------------------------------------------------------------------------
# Effects
# --------------------------------------------------------------------------

_EFFECT_TYPES = {
    "blend": 0,
    "extrude": 1,
    "envelope": 2,
    "drop_shadow": 5,
    "contour": 6,
    "distortion": 7,
    "perspective": 8,
    "lens": 9,
    "inner_shadow": 11,
}


def _clear_effect(shape: Any, effect_type: int) -> None:
    try:
        shape.ClearEffect(effect_type)
    except Exception:
        pass


def _percent(op: dict[str, Any], key: str, default: int) -> int:
    value = int(round(float(op.get(key, default))))
    if value < 0 or value > 100:
        raise ValueError(f"{key} must be between 0 and 100")
    return value


@operation(
    "effect.drop_shadow",
    "Drop shadow (replaces an existing drop shadow or glow on the shape).",
    "shape_id, offset_x?(mm, default 2), offset_y?(mm down, default 2), opacity?(0-100, default 50), "
    "feather?(0-100, default 15), color?(default black), blend_mode?",
)
def _drop_shadow(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    _clear_effect(shape, _EFFECT_TYPES["drop_shadow"])
    # CreateDropShadow(Type, Opacity, Feather, OffsetX, OffsetY, Color)
    effect = shape.CreateDropShadow(
        0,
        _percent(op, "opacity", 50),
        _percent(op, "feather", 15),
        float(op.get("offset_x", 2)),
        -float(op.get("offset_y", 2)),
        ctx.color(op.get("color", "black")),
    )
    if "blend_mode" in op:
        effect.DropShadow.MergeMode = _choice(op, "blend_mode", BLEND_MODES)
    return {"shape_id": _sid(shape)}


@operation(
    "effect.outer_glow",
    "Soft glow around a shape (a centred drop shadow; replaces an existing drop shadow).",
    "shape_id, color?(default white), opacity?(default 75), feather?(0-100, default 30)",
)
def _outer_glow(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    _clear_effect(shape, _EFFECT_TYPES["drop_shadow"])
    # FeatherType 2 = cdrFeatherOutside
    shape.CreateDropShadow(0, _percent(op, "opacity", 75), _percent(op, "feather", 30), 0.0, 0.0, ctx.color(op.get("color", "white")), 2)
    return {"shape_id": _sid(shape)}


@operation(
    "effect.inner_shadow",
    "Inner shadow.",
    "shape_id, offset_x?(mm), offset_y?(mm down), opacity?(default 50), feather?(default 15), color?(default black)",
)
def _inner_shadow(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    _clear_effect(shape, _EFFECT_TYPES["inner_shadow"])
    # CreateInnerShadow(Opacity, Feather, OffsetX, OffsetY, Color)
    shape.CreateInnerShadow(
        _percent(op, "opacity", 50),
        _percent(op, "feather", 15),
        float(op.get("offset_x", 1)),
        -float(op.get("offset_y", 1)),
        ctx.color(op.get("color", "black")),
    )
    return {"shape_id": _sid(shape)}


def _contour(ctx: OpContext, shape: Any, op: dict[str, Any]) -> Any:
    offset = float(op.get("offset", 1.0))
    if offset <= 0:
        raise ValueError("offset must be greater than zero")
    steps = int(op.get("steps", 1))
    if steps < 1 or steps > 999:
        raise ValueError("steps must be between 1 and 999")
    _clear_effect(shape, _EFFECT_TYPES["contour"])
    effect = shape.CreateContour(_choice(op, "direction", {"inside": 0, "outside": 1, "to_center": 2}, "outside"), offset, steps)
    contour = effect.Contour
    if op.get("fill") is not None:
        contour.FillColor = ctx.color(op["fill"])
    if op.get("outline_color") is not None:
        contour.OutlineColor = ctx.color(op["outline_color"])
    if "corners" in op:
        contour.CornerType = _choice(op, "corners", {"bevel": 0, "round": 2, "miter": 3})
    return effect


@operation(
    "effect.contour",
    "Offset outline(s) around or inside a shape; the vector way to grow or shrink a silhouette.",
    "shape_id, offset(mm), direction?(outside|inside|to_center), steps?(default 1), fill?, outline_color?, "
    "corners?(round|miter|bevel), separate?(true = turn the contour into ordinary shapes)",
)
def _effect_contour(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    effect = _contour(ctx, shape, op)
    result: dict[str, Any] = {"shape_id": _sid(shape)}
    if op.get("separate"):
        result["separated"] = _ids(effect.Separate())
        ctx.reindex()
    return result


@operation(
    "effect.clear",
    "Remove one effect from a shape.",
    f"shape_id, type({'|'.join(_EFFECT_TYPES)}|transparency)",
)
def _effect_clear(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    kind = str(op.get("type", "")).strip().lower()
    if kind == "transparency":
        shape.Transparency.ApplyNoTransparency()
    else:
        shape.ClearEffect(_choice(op, "type", _EFFECT_TYPES))
    return {"shape_id": _sid(shape)}


_FADE_DIRECTIONS = {"left_to_right": 0.0, "bottom_to_top": 90.0, "right_to_left": 180.0, "top_to_bottom": -90.0}


@operation(
    "transparency.gradient",
    "Gradient transparency: fade a shape from one opacity to another (the vector equivalent of a gradient mask).",
    "shape_id, start_opacity?(default 100), end_opacity?(default 0), direction?(top_to_bottom|bottom_to_top|left_to_right|right_to_left), "
    "angle?(overrides direction), type?(linear|radial|conical|square)",
    aliases=("recipe.gradient_fade",),
)
def _transparency_gradient(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    angle = float(op["angle"]) if "angle" in op else _choice(op, "direction", _FADE_DIRECTIONS, "top_to_bottom")
    # ApplyFountainTransparency(Start, End, Type, Angle) takes transparency, not opacity.
    shape.Transparency.ApplyFountainTransparency(
        100 - _percent(op, "start_opacity", 100),
        100 - _percent(op, "end_opacity", 0),
        _choice(op, "type", _FOUNTAIN_TYPES, "linear"),
        angle,
    )
    return {"shape_id": _sid(shape)}


# --------------------------------------------------------------------------
# Colour adjustments (work on vector and bitmap shapes)
# --------------------------------------------------------------------------


def _range_int(op: dict[str, Any], key: str, low: int, high: int, default: int = 0) -> int:
    value = int(round(float(op.get(key, default))))
    if value < low or value > high:
        raise ValueError(f"{key} must be between {low} and {high}")
    return value


@operation(
    "adjust.brightness_contrast",
    "Brightness / contrast / intensity.",
    "shape_id, brightness?(-100..100), contrast?(-100..100), intensity?(-100..100)",
)
def _adjust_bci(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.ApplyEffectBCI(
        _range_int(op, "brightness", -100, 100), _range_int(op, "contrast", -100, 100), _range_int(op, "intensity", -100, 100)
    )
    return {"shape_id": _sid(shape)}


@operation(
    "adjust.hue_saturation",
    "Hue / saturation / lightness.",
    "shape_id, hue?(-180..180), saturation?(-100..100), lightness?(-100..100)",
)
def _adjust_hsl(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.ApplyEffectHSL(
        _range_int(op, "hue", -180, 180), _range_int(op, "saturation", -100, 100), _range_int(op, "lightness", -100, 100)
    )
    return {"shape_id": _sid(shape)}


@operation("adjust.desaturate", "Remove all colour saturation.", "shape_id")
def _adjust_desaturate(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.ApplyEffectHSL(0, -100, 0)
    return {"shape_id": _sid(shape)}


@operation(
    "adjust.color_balance",
    "Colour balance: warm, cool or tint a shape.",
    "shape_id, cyan_red?, magenta_green?, yellow_blue? (each -100..100), shadows?, midtones?, highlights?, preserve_luminance? (default true)",
)
def _adjust_color_balance(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.ApplyEffectColorBalance(
        _range_int(op, "cyan_red", -100, 100),
        _range_int(op, "magenta_green", -100, 100),
        _range_int(op, "yellow_blue", -100, 100),
        bool(op.get("shadows", True)),
        bool(op.get("midtones", True)),
        bool(op.get("highlights", True)),
        bool(op.get("preserve_luminance", True)),
    )
    return {"shape_id": _sid(shape)}


@operation("adjust.gamma", "Gamma correction (1.0 = unchanged, above 1 lightens midtones).", "shape_id, gamma(0.1..10)")
def _adjust_gamma(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    gamma = float(op["gamma"])
    if gamma < 0.1 or gamma > 10:
        raise ValueError("gamma must be between 0.1 and 10")
    shape.ApplyEffectGamma(gamma)
    return {"shape_id": _sid(shape)}


@operation("adjust.invert", "Invert colours.", "shape_id")
def _adjust_invert(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.ApplyEffectInvert()
    return {"shape_id": _sid(shape)}


@operation("adjust.posterize", "Reduce the number of tonal levels.", "shape_id, levels(2..32)")
def _adjust_posterize(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    shape.ApplyEffectPosterize(_range_int(op, "levels", 2, 32, 4))
    return {"shape_id": _sid(shape)}


# --------------------------------------------------------------------------
# Bitmaps
# --------------------------------------------------------------------------


@operation(
    "bitmap.resample",
    "Change the pixel size or resolution of a bitmap.",
    "shape_id, width_px?, height_px?, dpi?",
)
def _bitmap_resample(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    bitmap = _require_bitmap(shape, "bitmap.resample")
    dpi = float(op.get("dpi", 0) or 0)
    width, height = int(op.get("width_px", 0) or 0), int(op.get("height_px", 0) or 0)
    if not (dpi or width or height):
        raise ValueError("bitmap.resample needs width_px, height_px or dpi")
    skip = _omitted()
    bitmap.Resample(width or skip, height or skip, True, dpi or skip, dpi or skip)
    return {"shape_id": _sid(shape), "width_px": int(bitmap.SizeWidth), "height_px": int(bitmap.SizeHeight)}


@operation("bitmap.convert_mode", "Convert a bitmap's colour mode.", "shape_id, mode(rgb|cmyk|grayscale|bw)")
def _bitmap_convert_mode(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    _require_bitmap(shape, "bitmap.convert_mode").ConvertTo(_choice(op, "mode", _IMAGE_MODES))
    return {"shape_id": _sid(shape)}


_TRACE_TYPES = {
    "line_art": 1,
    "logo": 2,
    "detailed_logo": 3,
    "clipart": 4,
    "low_quality_image": 5,
    "high_quality_image": 6,
}


@operation(
    "bitmap.trace",
    "Vectorize a bitmap (PowerTRACE).",
    f"shape_id, type?({'|'.join(_TRACE_TYPES)}, default logo), smoothing?(0-100), detail?(0-100), "
    "remove_background?(default true), delete_original?(default false)",
)
def _bitmap_trace(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    bitmap = _require_bitmap(shape, "bitmap.trace")
    # Trace(TraceType, Smoothing, DetailLevelPercent, ColorMode, PaletteID, ColorCount, DeleteOriginalObject, RemoveBackground)
    skip = _omitted()
    settings = bitmap.Trace(
        _choice(op, "type", _TRACE_TYPES, "logo"),
        _range_int(op, "smoothing", 0, 100, 25),
        _range_int(op, "detail", 0, 100, 70),
        skip,
        skip,
        skip,
        bool(op.get("delete_original", False)),
        bool(op.get("remove_background", True)),
    )
    traced = settings.Finish()
    ids = _ids(traced)
    ctx.reindex()
    return {"shape_id": _sid(shape) if not op.get("delete_original") else None, "traced": ids}


@operation(
    "bitmap.apply_effect",
    "Run a bitmap effect from its recorded command string (record the effect once with CorelDRAW's macro recorder "
    "and copy the two arguments of ApplyBitmapEffect).",
    "shape_id, undo_label, command",
)
def _bitmap_apply_effect(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    command = str(op.get("command") or "").strip()
    if not command:
        raise ValueError("bitmap.apply_effect requires the recorded command string")
    _require_bitmap(shape, "bitmap.apply_effect").ApplyBitmapEffect(str(op.get("undo_label") or "Bitmap effect"), command)
    return {"shape_id": _sid(shape)}


@operation(
    "bitmap.replace",
    "Swap an image for another file, keeping the position, stacking order and name (mockup / placeholder replace).",
    "shape_id, path(absolute), fit?(stretch|fit|fill, default fit)",
)
def _bitmap_replace(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    old = ctx.shape(op)
    slot = ctx.bounds_of(old)
    name = str(_safe_attr(old, "Name", "") or "")
    fit = _choice(op, "fit", {"stretch": "stretch", "fit": "fit", "fill": "fill"}, "fit")
    new = _import_file(ctx, str(op.get("path", "")))
    size = ctx.bounds_of(new)
    if fit == "stretch" or size.width <= 0 or size.height <= 0:
        desired = slot
    else:
        ratios = (slot.width / size.width, slot.height / size.height)
        factor = max(ratios) if fit == "fill" else min(ratios)
        width, height = size.width * factor, size.height * factor
        desired = Bounds(slot.x + (slot.width - width) / 2, slot.y + (slot.height - height) / 2, width, height)
    ctx.place(new, desired)
    new.OrderFrontOf(old)
    old.Delete()
    ctx.reindex()
    return ctx.register(new, name or None, "image")


# --------------------------------------------------------------------------
# Text
# --------------------------------------------------------------------------


@operation(
    "text.create_artistic",
    "Create artistic (point) text; x,y is the top-left corner of the text.",
    "x, y, text, name?, plus any text.set_style field",
)
def _text_create_artistic(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    x, y = float(op["x"]), float(op["y"])
    shape = ctx.layer.CreateArtisticText(x, ctx.corel_y(y), str(op.get("text", "")))
    result = ctx.register(shape, op.get("name"), "art_text")
    apply_text_style(ctx, shape, op)
    # CreateArtisticText positions the baseline; move the styled box to x,y.
    ctx.move_to(shape, x, y)
    return result


@operation(
    "text.set_ranges",
    "Mixed formatting inside one text shape. 'from' is inclusive and 'to' exclusive, counted in characters.",
    "shape_id, ranges[{from, to, font_family?, font_size_pt?, bold?, italic?, underline?, color?}] (max 64)",
)
def _text_set_ranges(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    text = _require_text(shape, "text.set_ranges")
    ranges = op.get("ranges")
    if not isinstance(ranges, list) or not ranges or len(ranges) > 64:
        raise ValueError("ranges must be a list of 1 to 64 items")
    for item in ranges:
        start, end = int(item["from"]), int(item["to"])
        if start < 0 or end <= start:
            raise ValueError("each range needs 0 <= from < to")
        text_range = text.Range(start, end)
        if item.get("font_family"):
            text_range.Font = str(item["font_family"])
        if float(item.get("font_size_pt", 0) or 0) > 0:
            text_range.Size = float(item["font_size_pt"])
        if "bold" in item:
            text_range.Bold = bool(item["bold"])
        if "italic" in item:
            text_range.Italic = bool(item["italic"])
        if "underline" in item:
            text_range.Underline = 1 if item["underline"] else 0
        if item.get("color") is not None:
            assign_color(text_range.Fill.UniformColor, item["color"])
    return {"shape_id": _sid(shape), "ranges": len(ranges)}


@operation(
    "text.replace",
    "Find and replace text, keeping the existing formatting. Without shape_id it runs on every text of the active page.",
    "find, replace, shape_id?, case_sensitive?(default true)",
)
def _text_replace(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    find = str(op.get("find") or "")
    if not find:
        raise ValueError("text.replace requires 'find'")
    replacement = str(op.get("replace", ""))
    case_sensitive = bool(op.get("case_sensitive", True))
    if op.get("shape_id") or op.get("target"):
        shape = ctx.shape(op)
        # Replace(OldText, NewText, CaseSensitive, StartIndex, ReplaceAll)
        _require_text(shape, "text.replace").Replace(find, replacement, case_sensitive, 0, True)
        return {"shape_id": _sid(shape)}
    ctx.page.TextReplace(find, replacement, case_sensitive, False)
    return {"scope": "page"}


@operation("text.fit_to_frame", "Scale paragraph text so it fills its frame without overflowing.", "shape_id")
def _text_fit_to_frame(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    _require_text(shape, "text.fit_to_frame").FitTextToFrame()
    return {"shape_id": _sid(shape)}


@operation("text.convert", "Switch a text shape between artistic and paragraph text.", "shape_id, to(artistic|paragraph)")
def _text_convert(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    text = _require_text(shape, "text.convert")
    if _choice(op, "to", {"artistic": True, "paragraph": False}):
        text.ConvertToArtistic()
    else:
        text.ConvertToParagraph()
    return {"shape_id": _sid(shape)}


@operation("text.fit_to_path", "Flow a text shape along a curve.", "shape_id, path(shape id of the curve)")
def _text_fit_to_path(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    _require_text(shape, "text.fit_to_path").FitToPath(ctx.shape(op, "path"))
    return {"shape_id": _sid(shape)}


@operation("text.change_case", "Change letter case.", "shape_id, case(upper|lower|title|sentence|toggle)")
def _text_change_case(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    case = _choice(op, "case", {"sentence": 0, "lower": 1, "upper": 2, "title": 3, "toggle": 4})
    _require_text(shape, "text.change_case").Story.ChangeCase(case)
    return {"shape_id": _sid(shape)}


# --------------------------------------------------------------------------
# PowerClip (clipping masks)
# --------------------------------------------------------------------------


@operation(
    "powerclip.place",
    "Clip shapes inside a container shape (CorelDRAW's clipping mask).",
    "shape_ids[](contents), container, center?(default false)",
)
def _powerclip_place(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    contents = ctx.shape_list(op)
    container = ctx.shape(op, "container")
    center = -1 if op.get("center") else 0  # cdrTrue / cdrFalse
    for shape in contents:
        shape.AddToPowerClip(container, center)
    return {"container": _sid(container), "shape_ids": [_sid(s) for s in contents]}


@operation("powerclip.extract", "Release the contents of a PowerClip container.", "shape_id(container)")
def _powerclip_extract(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    container = ctx.shape(op)
    ids = _ids(container.PowerClip.ExtractShapes())
    ctx.reindex()
    return {"container": _sid(container), "shape_ids": ids}


# --------------------------------------------------------------------------
# Layers (of the active page)
# --------------------------------------------------------------------------


@operation("layer.create", "Create a layer on the active page and make it the active layer.", "name")
def _layer_create(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    name = str(op.get("name") or "").strip()
    if not name:
        raise ValueError("layer.create requires a name")
    layer = ctx.page.CreateLayer(name)
    return {"layer": str(layer.Name)}


@operation("layer.delete", "Delete a layer and everything on it.", "layer")
def _layer_delete(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    layer = ctx.find_layer(str(op.get("layer", "")))
    name = str(layer.Name)
    layer.Delete()
    ctx.reindex()
    return {"layer": name}


@operation("layer.rename", "Rename a layer.", "layer, name")
def _layer_rename(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    layer = ctx.find_layer(str(op.get("layer", "")))
    name = str(op.get("name") or "").strip()
    if not name:
        raise ValueError("layer.rename requires a name")
    layer.Name = name
    return {"layer": name}


@operation("layer.set", "Layer visibility, lock and printability.", "layer, visible?, locked?, printable?")
def _layer_set(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    layer = ctx.find_layer(str(op.get("layer", "")))
    if not any(key in op for key in ("visible", "locked", "printable")):
        raise ValueError("layer.set needs visible, locked or printable")
    if "visible" in op:
        layer.Visible = bool(op["visible"])
    if "locked" in op:
        layer.Editable = not bool(op["locked"])
    if "printable" in op:
        layer.Printable = bool(op["printable"])
    return {"layer": str(layer.Name)}


@operation("layer.reorder", "Move a layer above or below another layer.", "layer, position(above|below), reference(layer name)")
def _layer_reorder(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    layer = ctx.find_layer(str(op.get("layer", "")))
    reference = ctx.find_layer(str(op.get("reference", "")))
    if _choice(op, "position", {"above": True, "below": False}):
        layer.MoveAbove(reference)
    else:
        layer.MoveBelow(reference)
    return {"layer": str(layer.Name)}


@operation("layer.activate", "Make a layer the target for newly created shapes.", "layer")
def _layer_activate(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    layer = ctx.find_layer(str(op.get("layer", "")))
    layer.Activate()
    return {"layer": str(layer.Name)}


# --------------------------------------------------------------------------
# Pages (CorelDRAW's artboards)
# --------------------------------------------------------------------------


def _page_at(ctx: OpContext, op: dict[str, Any]) -> Any:
    if "page_index" not in op:
        return ctx.page
    index = int(op["page_index"])
    count = int(ctx.doc.Pages.Count)
    if index < 1 or index > count:
        raise ValueError(f"page_index must be between 1 and {count}")
    return ctx.doc.Pages.Item(index)


@operation("page.activate", "Switch the active page; later operations in the batch target it.", "page_index(1-based)")
def _page_activate(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    if "page_index" not in op:
        raise ValueError("page.activate requires page_index")
    page = _page_at(ctx, op)
    page.Activate()
    ctx.set_page(page)
    return {"page_index": int(page.Index)}


@operation("page.delete", "Delete a page and its contents.", "page_index(1-based)")
def _page_delete(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    if "page_index" not in op:
        raise ValueError("page.delete requires page_index")
    if int(ctx.doc.Pages.Count) <= 1:
        raise ValueError("A document must keep at least one page")
    page = _page_at(ctx, op)
    index = int(page.Index)
    page.Delete()
    ctx.set_page(ctx.doc.ActivePage)
    return {"deleted_page_index": index, "total_pages": int(ctx.doc.Pages.Count)}


@operation("page.set_size", "Resize a page. Contents are not scaled; inspect again afterwards, because their distance from the top-left corner can change.", "width_mm, height_mm, page_index?")
def _page_set_size(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    width, height = float(op["width_mm"]), float(op["height_mm"])
    if width <= 0 or height <= 0:
        raise ValueError("width_mm and height_mm must be greater than zero")
    page = _page_at(ctx, op)
    page.SetSize(width, height)
    if int(page.Index) == int(ctx.page.Index):
        ctx.page_width, ctx.page_height = float(page.SizeWidth), float(page.SizeHeight)
    return {"page_index": int(page.Index), "width_mm": width, "height_mm": height}


@operation("page.rename", "Name a page.", "name, page_index?")
def _page_rename(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    page = _page_at(ctx, op)
    page.Name = str(op.get("name", ""))
    return {"page_index": int(page.Index), "name": str(page.Name)}


@operation("page.reorder", "Move a page to another position.", "page_index, to_index")
def _page_reorder(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    if "page_index" not in op:
        raise ValueError("page.reorder requires page_index")
    page = _page_at(ctx, op)
    page.MoveTo(int(op["to_index"]))
    return {"page_index": int(page.Index)}


@operation(
    "page.set_background",
    "Solid page background colour, or 'none' to clear it.",
    "color(colour|'none'), page_index?, print_export?(default true)",
)
def _page_set_background(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    page = _page_at(ctx, op)
    color = op.get("color")
    if color is None or (isinstance(color, str) and color.strip().lower() == "none"):
        page.Background = 0  # cdrPageBackgroundNone
    else:
        page.Background = 1  # cdrPageBackgroundSolid
        assign_color(page.Color, color)
        page.PrintExportBackground = bool(op.get("print_export", True))
    return {"page_index": int(page.Index)}


@operation(
    "page.crop",
    "Crop the active page to a region: the page becomes that size and unlocked content shifts so the region's "
    "top-left is the new origin. Objects outside the region are kept, not deleted.",
    "bounds{x,y,width,height}",
)
def _page_crop(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    region = _required_bounds(op)
    skipped: list[str] = []
    before: list[tuple[Any, Bounds]] = []
    for shape in list(ctx.page.Shapes):
        if bool(_safe_attr(shape, "Locked", False)):
            skipped.append(_sid(shape))
        else:
            before.append((shape, ctx.bounds_of(shape)))
    ctx.page.SetSize(region.width, region.height)
    ctx.page_width, ctx.page_height = float(ctx.page.SizeWidth), float(ctx.page.SizeHeight)
    # Re-place from the recorded top-left positions, so the result does not
    # depend on which page corner CorelDRAW keeps fixed while resizing.
    for shape, bounds in before:
        ctx.move_to(shape, bounds.x - region.x, bounds.y - region.y)
    return {"width_mm": region.width, "height_mm": region.height, "skipped_locked": skipped}


# --------------------------------------------------------------------------
# Recipes: one operation for a common multi-step outcome
# --------------------------------------------------------------------------


@operation(
    "recipe.sticker_outline",
    "Sticker / die-cut border: an offset contour around a shape, optionally with a thin cut line. "
    "Add effect.drop_shadow afterwards for a lifted look.",
    "shape_id, border?(mm, default 3), color?(default white), cut_line?(colour of a hairline around the border), "
    "corners?(round|miter|bevel, default round), separate?(true = make the border an ordinary shape)",
)
def _recipe_sticker_outline(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    contour_op = {
        "offset": float(op.get("border", 3.0)),
        "direction": "outside",
        "steps": 1,
        "fill": op.get("color", "white"),
        "corners": op.get("corners", "round"),
    }
    if op.get("cut_line") is not None:
        contour_op["outline_color"] = op["cut_line"]
    effect = _contour(ctx, shape, contour_op)
    result: dict[str, Any] = {"shape_id": _sid(shape), "border_mm": contour_op["offset"]}
    if op.get("separate"):
        result["separated"] = _ids(effect.Separate())
        ctx.reindex()
    return result


_POSITIONS = {
    "center": (0.5, 0.5),
    "top_left": (0.0, 0.0),
    "top_right": (1.0, 0.0),
    "bottom_left": (0.0, 1.0),
    "bottom_right": (1.0, 1.0),
}


@operation(
    "recipe.watermark",
    "Add a semi-transparent text watermark to the active page.",
    "text, opacity?(default 20), font_family?, font_size_pt?(default 48), color?(default gray), angle_degrees?(default 30), "
    "position?(center|top_left|top_right|bottom_left|bottom_right), margin?(mm, default 10), name?",
)
def _recipe_watermark(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    text = str(op.get("text") or "").strip()
    if not text:
        raise ValueError("recipe.watermark requires text")
    fx, fy = _choice(op, "position", _POSITIONS, "center")
    margin = float(op.get("margin", 10))
    shape = ctx.layer.CreateArtisticText(0.0, 0.0, text)
    result = ctx.register(shape, op.get("name"), "watermark")
    apply_text_style(ctx, shape, {
        "font_family": op.get("font_family"),
        "font_size_pt": op.get("font_size_pt", 48),
        "color": op.get("color", "gray"),
    })
    angle = float(op.get("angle_degrees", 30))
    if angle:
        shape.Rotate(angle)
    size = ctx.bounds_of(shape)
    x = margin + fx * (ctx.page_width - 2 * margin - size.width)
    y = margin + fy * (ctx.page_height - 2 * margin - size.height)
    ctx.move_to(shape, x, y)
    set_opacity(shape, float(op.get("opacity", 20)))
    return result


@operation(
    "recipe.photo_grid",
    "Print sheet: resize a photo or design to an exact size and fill the page with as many copies as fit "
    "(passport photos, labels, stickers).",
    "shape_id, width(mm), height(mm), gap?(mm, default 2), margin?(mm, default 5), max_copies?",
)
def _recipe_photo_grid(ctx: OpContext, op: dict[str, Any]) -> dict[str, Any]:
    shape = ctx.shape(op)
    width, height = float(op["width"]), float(op["height"])
    gap, margin = float(op.get("gap", 2)), float(op.get("margin", 5))
    if width <= 0 or height <= 0 or gap < 0 or margin < 0:
        raise ValueError("width and height must be positive; gap and margin cannot be negative")
    columns = int((ctx.page_width - 2 * margin + gap) // (width + gap))
    rows = int((ctx.page_height - 2 * margin + gap) // (height + gap))
    if columns < 1 or rows < 1:
        raise ValueError("The page is too small for one copy at this size and margin")
    limit = int(op.get("max_copies", 0) or 0)
    if limit > 0:
        rows = max(1, min(rows, -(-limit // columns)))
    ctx.place(shape, Bounds(margin, margin, width, height))
    created = _grid_copies(ctx, shape, columns, rows, gap, gap)
    return {"shape_id": _sid(shape), "columns": columns, "rows": rows, "created": created}

