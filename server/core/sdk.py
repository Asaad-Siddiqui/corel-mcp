"""CorelDRAW VGCore constants and read-only adapters for late-bound COM."""

from __future__ import annotations

from typing import Any

CDR_BOTTOM_LEFT = 5
CDR_TEXT_SHAPE = 6
CDR_MILLIMETER = 3
CDR_CDR = 1795
SHAPE_NAMES = {
    1: "rectangle", 2: "ellipse", 3: "curve", 4: "polygon",
    5: "bitmap", CDR_TEXT_SHAPE: "text", 7: "group",
}
UNITS = {
    0: "tenth_micron", 1: "inch", 2: "ft", 3: "mm", 4: "cm", 5: "px",
    6: "mile", 7: "m", 8: "km", 9: "didot", 10: "agate", 11: "yd",
    12: "pica", 13: "cicero", 14: "pt", 15: "Q", 16: "H",
}


def optional(obj: Any, name: str, default: Any = None) -> Any:
    try:
        return getattr(obj, name)
    except Exception:
        return default


def modified(doc: Any) -> bool | None:
    dirty = optional(doc, "Dirty")
    if dirty is None:
        dirty = optional(doc, "Modified")
    return None if dirty is None else bool(dirty)


def units_per_mm(doc: Any) -> float:
    if int(getattr(doc, "Unit", CDR_MILLIMETER)) == CDR_MILLIMETER:
        return 1.0
    scale = float(doc.ToUnits(1.0, CDR_MILLIMETER))
    if not scale > 0:
        raise ValueError("Invalid document unit conversion")
    return scale


def font_families(app: Any) -> list[str]:
    fonts = app.FontList
    count = int(fonts.Count)
    if not 0 <= count <= 100_000:
        raise ValueError("Invalid CorelDRAW font count")
    if not count:
        return []
    # DISPID_NEWENUM returns all names in one COM round trip on recent builds.
    families = ()
    if hasattr(fonts, "_oleobj_"):
        import pythoncom
        try:
            enum = fonts._oleobj_.Invoke(-4, 0, 3, True).QueryInterface(pythoncom.IID_IEnumVARIANT)
            families = enum.Next(count)
        except (pythoncom.com_error, AttributeError):
            pass
    if len(families) != count:
        families = [fonts.Item(i) for i in range(1, count + 1)]
    return sorted({str(name) for name in families if name}, key=str.casefold)
