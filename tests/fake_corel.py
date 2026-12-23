"""A strict in-memory stand-in for the CorelDRAW automation objects.

Each fake class names the VGCore interface it imitates.  Capitalised members
are the COM surface and must exist in ``fixtures/vgcore_members.json`` (a
snapshot of the real type library), which keeps the fakes - and therefore the
code the tests exercise - from drifting to members CorelDRAW does not have.

Geometry follows CorelDRAW: millimetres, Y up, PositionX/PositionY read the
bottom-left corner while ``Document.ReferencePoint`` is cdrBottomLeft (5).
"""

from __future__ import annotations

import itertools


class Collection:
    """Iterable COM-style collection with Count and 1-based Item."""

    def __init__(self, values):
        self.values = values

    @property
    def Count(self):
        return len(self.values)

    def __iter__(self):
        return iter(list(self.values))

    def Item(self, index):
        if isinstance(index, str):
            return next(v for v in self.values if v.Name == index)
        return self.values[index - 1]

    def __call__(self, index):
        return self.Item(index)


class FakeColor:
    interface = "IVGColor"

    def __init__(self, value=None):
        self.value = value

    def RGBAssign(self, r, g, b):
        self.value = ("rgb", r, g, b)

    def CMYKAssign(self, c, m, y, k):
        self.value = ("cmyk", c, m, y, k)


class FakeFill:
    interface = "IVGFill"

    def __init__(self):
        self.UniformColor = FakeColor()
        self.Type = 1
        self.fountain = None

    def ApplyNoFill(self):
        self.Type = 0

    def ApplyFountainFill(self, start, end, kind, angle):
        self.Type = 2
        self.fountain = (start.value, end.value, kind, angle)


class FakeOutline:
    interface = "IVGOutline"

    def __init__(self):
        self.Width = 0.2
        self.Color = FakeColor()
        self.BehindFill = False
        self.LineJoin = 0
        self.LineCaps = 0
        self.removed = False

    def SetNoOutline(self):
        self.removed = True


class FakeTransparency:
    interface = "IVGTransparency"

    def __init__(self):
        self.Type = 0
        self.MergeMode = 0
        self.uniform = None
        self.fountain = None

    def ApplyNoTransparency(self):
        self.Type, self.uniform, self.fountain = 0, None, None

    def ApplyUniformTransparency(self, value):
        self.Type, self.uniform = 1, value

    def ApplyFountainTransparency(self, start, end, kind, angle):
        self.Type, self.fountain = 2, (start, end, kind, angle)


class FakeTextRange:
    interface = "IVGTextRange"

    def __init__(self, text=""):
        self.Text = text
        self.Font = "Arial"
        self.Size = 10.0
        self.Bold = False
        self.Italic = False
        self.Underline = 0
        self.Alignment = 1
        self.CharSpacing = 0.0
        self.LineSpacing = 100.0
        self.Case = 0
        self.Fill = FakeFill()
        self.case_changes = []

    def ChangeCase(self, case):
        self.case_changes.append(case)


class FakeText:
    interface = "IVGText"

    def __init__(self, value="", paragraph=True):
        self.Story = FakeTextRange(value)
        self.Type = 1 if paragraph else 0
        self.ranges = {}
        self.fitted = False
        self.path = None

    @property
    def Contents(self):
        return self.Story.Text

    @Contents.setter
    def Contents(self, value):
        self.Story.Text = value

    def Range(self, start, end):
        return self.ranges.setdefault((start, end), FakeTextRange(self.Story.Text[start:end]))

    def Replace(self, old, new, case_sensitive, start_index, replace_all):
        self.Story.Text = self.Story.Text.replace(old, new)

    def FitTextToFrame(self):
        self.fitted = True

    def ConvertToArtistic(self):
        self.Type = 0

    def ConvertToParagraph(self):
        self.Type = 1

    def FitToPath(self, path):
        self.path = path


class FakeTraceSettings:
    interface = "IVGTraceSettings"

    def __init__(self, shape):
        self.shape = shape

    def Finish(self):
        page = self.shape.page
        traced = page.new_shape(3, self.shape.PositionX, self.shape.PositionY, self.shape.SizeWidth, self.shape.SizeHeight)
        return Collection([traced])


class FakeBitmap:
    interface = "IVGBitmap"

    def __init__(self, shape):
        self.shape = shape
        self.SizeWidth = 600
        self.SizeHeight = 400
        self.mode = 4
        self.effects = []
        self.trace_args = None
        self.resample_args = None

    def Resample(self, width, height, anti_alias, res_x, res_y):
        self.resample_args = (width, height, anti_alias, res_x, res_y)
        # Omitted optional arguments arrive as pythoncom.Missing, not numbers.
        if isinstance(width, int) and width:
            self.SizeWidth = width
        if isinstance(height, int) and height:
            self.SizeHeight = height

    def ConvertTo(self, mode):
        self.mode = mode

    def ApplyBitmapEffect(self, undo_string, command):
        self.effects.append((undo_string, command))

    def Trace(self, *args):
        self.trace_args = args
        return FakeTraceSettings(self.shape)


class FakeContour:
    interface = "IVGEffectContour"

    def __init__(self):
        self.FillColor = None
        self.OutlineColor = None
        self.CornerType = 0


class FakeDropShadow:
    interface = "IVGEffectDropShadow"

    def __init__(self):
        self.MergeMode = 0


class FakeEffect:
    interface = "IVGEffect"

    def __init__(self, shape, kind, args):
        self.shape = shape
        self.kind = kind
        self.args = args
        self.Contour = FakeContour()
        self.DropShadow = FakeDropShadow()

    def Separate(self):
        page = self.shape.page
        offset = self.args[1]
        border = page.new_shape(
            3,
            self.shape.PositionX - offset,
            self.shape.PositionY - offset,
            self.shape.SizeWidth + 2 * offset,
            self.shape.SizeHeight + 2 * offset,
        )
        return Collection([self.shape, border])


class FakePolygon:
    interface = "IVGPolygon"

    def __init__(self):
        self.Type = 0
        self.Sharpness = 50


class FakePowerClip:
    interface = "IVGPowerClip"

    def __init__(self, container):
        self.container = container
        self.contents = []

    @property
    def Shapes(self):
        return Collection(self.contents)

    def ExtractShapes(self):
        released, self.contents = self.contents, []
        self.container.page.top_level.extend(released)
        return Collection(released)


class FakeShape:
    interface = "IVGShape"

    def __init__(self, page, sid, shape_type, x, y, width, height):
        self.page = page
        self.StaticID = sid
        self.Type = shape_type
        self.Name = ""
        self.PositionX = float(x)
        self.PositionY = float(y)
        self.SizeWidth = float(width)
        self.SizeHeight = float(height)
        self.Layer = page.current_layer()
        self.Fill = FakeFill()
        self.Outline = FakeOutline()
        self.Transparency = FakeTransparency()
        self.Locked = False
        self.Visible = True
        self.RotationAngle = 0.0
        self.children = []
        self.effects = {}
        self.calls = []
        self.PowerClip = FakePowerClip(self)
        self.Polygon = FakePolygon()
        if shape_type == 6:
            self.Text = FakeText()
        if shape_type == 5:
            self.Bitmap = FakeBitmap(self)

    # -- structure ----------------------------------------------------------
    @property
    def Shapes(self):
        return Collection(self.children)

    def Delete(self):
        self.page.remove(self)

    def Duplicate(self, dx=0.0, dy=0.0):
        copy = self.page.new_shape(self.Type, self.PositionX + dx, self.PositionY + dy, self.SizeWidth, self.SizeHeight)
        copy.Name = self.Name
        if self.Type == 6:
            copy.Text.Story.Text = self.Text.Story.Text
        return copy

    def UngroupEx(self):
        members, self.children = self.children, []
        self.page.remove(self)
        self.page.top_level.extend(members)
        return Collection(members)

    def UngroupAllEx(self):
        return self.UngroupEx()

    def AddToPowerClip(self, container, center):
        self.page.remove(self)
        container.PowerClip.contents.append(self)
        self.calls.append(("AddToPowerClip", container.StaticID, center))

    def MoveToLayer(self, layer):
        self.Layer = layer

    def AddToSelection(self):
        if self not in self.page.doc.selection:
            self.page.doc.selection.append(self)

    def RemoveFromSelection(self):
        if self in self.page.doc.selection:
            self.page.doc.selection.remove(self)

    # -- geometry -----------------------------------------------------------
    def SetSize(self, width, height):
        self.SizeWidth, self.SizeHeight = float(width), float(height)

    def SetPosition(self, x, y):
        self.PositionX, self.PositionY = float(x), float(y)

    def Move(self, dx, dy):
        self.PositionX += dx
        self.PositionY += dy

    def Rotate(self, angle):
        self.RotationAngle += angle

    def Flip(self, axes):
        self.calls.append(("Flip", axes))

    def Skew(self, angle_x, angle_y):
        self.calls.append(("Skew", angle_x, angle_y))

    def OrderToFront(self):
        self.calls.append(("OrderToFront",))

    def OrderToBack(self):
        self.calls.append(("OrderToBack",))

    def OrderForwardOne(self):
        self.calls.append(("OrderForwardOne",))

    def OrderBackOne(self):
        self.calls.append(("OrderBackOne",))

    def OrderFrontOf(self, shape):
        self.calls.append(("OrderFrontOf", shape.StaticID))

    def OrderBackOf(self, shape):
        self.calls.append(("OrderBackOf", shape.StaticID))

    # -- conversion ---------------------------------------------------------
    def ConvertToCurves(self):
        self.Type = 3

    def ConvertToBitmapEx(self, mode, dithered, transparent, resolution, anti_aliasing, use_color_profile):
        bitmap = self.page.new_shape(5, self.PositionX, self.PositionY, self.SizeWidth, self.SizeHeight)
        bitmap.calls.append(("ConvertToBitmapEx", mode, transparent, resolution))
        self.page.remove(self)
        return bitmap

    def ConvertToSymbol(self, name):
        self.Type = 23
        self.calls.append(("ConvertToSymbol", name))
        return self

    def _boolean(self, kind, other, leave_source, leave_target):
        result = self.page.new_shape(3, self.PositionX, self.PositionY, self.SizeWidth, self.SizeHeight)
        result.calls.append((kind, self.StaticID, other.StaticID, leave_source, leave_target))
        if not leave_source:
            self.page.remove(self)
        if not leave_target:
            self.page.remove(other)
        return result

    def Weld(self, other, leave_source=False, leave_target=False):
        return self._boolean("Weld", other, leave_source, leave_target)

    def Trim(self, other, leave_source=False, leave_target=False):
        return self._boolean("Trim", other, leave_source, leave_target)

    def Intersect(self, other, leave_source=False, leave_target=False):
        return self._boolean("Intersect", other, leave_source, leave_target)

    # -- effects ------------------------------------------------------------
    def ClearEffect(self, effect_type):
        self.effects.pop(effect_type, None)
        self.calls.append(("ClearEffect", effect_type))

    def CreateDropShadow(self, *args):
        self.effects[5] = FakeEffect(self, "drop_shadow", args)
        return self.effects[5]

    def CreateInnerShadow(self, *args):
        self.effects[11] = FakeEffect(self, "inner_shadow", args)
        return self.effects[11]

    def CreateContour(self, direction, offset, steps):
        self.effects[6] = FakeEffect(self, "contour", (direction, offset, steps))
        return self.effects[6]

    def ApplyEffectBCI(self, *args):
        self.calls.append(("ApplyEffectBCI", *args))

    def ApplyEffectHSL(self, *args):
        self.calls.append(("ApplyEffectHSL", *args))

    def ApplyEffectColorBalance(self, *args):
        self.calls.append(("ApplyEffectColorBalance", *args))

    def ApplyEffectGamma(self, gamma):
        self.calls.append(("ApplyEffectGamma", gamma))

    def ApplyEffectInvert(self):
        self.calls.append(("ApplyEffectInvert",))

    def ApplyEffectPosterize(self, level):
        self.calls.append(("ApplyEffectPosterize", level))

    def AlignToPageCenter(self, align_type):
        self.calls.append(("AlignToPageCenter", align_type))


class FakeShapeRange:
    interface = "IVGShapeRange"

    def __init__(self, page, shapes=None):
        self.page = page
        self.shapes = list(shapes or [])

    def Add(self, shape):
        self.shapes.append(shape)

    @property
    def Count(self):
        return len(self.shapes)

    def Item(self, index):
        return self.shapes[index - 1]

    def __iter__(self):
        return iter(list(self.shapes))

    def Group(self):
        left = min(s.PositionX for s in self.shapes)
        bottom = min(s.PositionY for s in self.shapes)
        right = max(s.PositionX + s.SizeWidth for s in self.shapes)
        top = max(s.PositionY + s.SizeHeight for s in self.shapes)
        group = self.page.new_shape(7, left, bottom, right - left, top - bottom)
        for shape in self.shapes:
            self.page.remove(shape)
            group.children.append(shape)
        return group


class FakeLayer:
    interface = "IVGLayer"

    def __init__(self, page, name):
        self.page = page
        self.Name = name
        self.Visible = True
        self.Printable = True
        self.Editable = True
        self.calls = []

    @property
    def Shapes(self):
        return Collection([s for s in self.page.top_level if s.Layer is self])

    def Activate(self):
        self.page.ActiveLayer = self

    def Delete(self):
        self.page.layers.remove(self)
        self.page.top_level[:] = [s for s in self.page.top_level if s.Layer is not self]

    def MoveAbove(self, layer):
        self.calls.append(("MoveAbove", layer.Name))

    def MoveBelow(self, layer):
        self.calls.append(("MoveBelow", layer.Name))

    def CreateRectangle(self, left, top, right, bottom, *corners):
        low, high = min(top, bottom), max(top, bottom)
        return self.page.new_shape(1, left, low, right - left, high - low)

    def CreateRectangle2(self, x, y, width, height, *radii):
        shape = self.page.new_shape(1, x, y, width, height)
        shape.calls.append(("CreateRectangle2", *radii))
        return shape

    def CreateEllipse(self, left, top, right, bottom):
        return self.page.new_shape(2, left, bottom, right - left, top - bottom)

    def CreatePolygon(self, left, top, right, bottom, sides):
        shape = self.page.new_shape(4, left, bottom, right - left, top - bottom)
        shape.calls.append(("CreatePolygon", sides))
        return shape

    def CreateLineSegment(self, x1, y1, x2, y2):
        return self.page.new_shape(3, min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1))

    def CreateParagraphText(self, left, top, right, bottom, text=""):
        shape = self.page.new_shape(6, left, bottom, right - left, top - bottom)
        shape.Text.Story.Text = text
        return shape

    def CreateArtisticText(self, left, bottom, text):
        # The insertion point is the baseline; the box hangs slightly below it.
        shape = self.page.new_shape(6, left, bottom - 2.0, 40.0, 10.0)
        shape.Text = FakeText(text, paragraph=False)
        return shape

    def Import(self, file_name):
        shape = self.page.new_shape(5, 0.0, 0.0, 120.0, 80.0)
        shape.calls.append(("Import", file_name))
        self.page.doc.selection[:] = [shape]


class FakePage:
    interface = "IVGPage"

    def __init__(self, doc, index, width=210.0, height=297.0):
        self.doc = doc
        self.Index = index
        self.Name = f"Page {index}"
        self.SizeWidth = float(width)
        self.SizeHeight = float(height)
        self.Background = 0
        self.Color = FakeColor()
        self.PrintExportBackground = False
        self.top_level = []
        self.layers = []
        self.ActiveLayer = None
        self.ActiveLayer = self.CreateLayer("Layer 1")
        self.text_replacements = []

    def current_layer(self):
        return self.ActiveLayer

    def new_shape(self, shape_type, x, y, width, height):
        shape = FakeShape(self, next(self.doc.ids), shape_type, x, y, width, height)
        self.top_level.append(shape)
        return shape

    def remove(self, shape):
        if shape in self.top_level:
            self.top_level.remove(shape)
        for other in self.top_level:
            if shape in other.children:
                other.children.remove(shape)
        if shape in self.doc.selection:
            self.doc.selection.remove(shape)

    @property
    def Shapes(self):
        return Collection(self.top_level)

    @property
    def Layers(self):
        return Collection(self.layers)

    def CreateLayer(self, name):
        layer = FakeLayer(self, name)
        self.layers.append(layer)
        self.ActiveLayer = layer
        return layer

    def SetSize(self, width, height):
        self.SizeWidth, self.SizeHeight = float(width), float(height)

    def Activate(self):
        self.doc.ActivePage = self

    def Delete(self):
        pages = self.doc.pages
        pages.remove(self)
        for number, page in enumerate(pages, start=1):
            page.Index = number
        if self.doc.ActivePage is self:
            self.doc.ActivePage = pages[0]

    def MoveTo(self, index):
        pages = self.doc.pages
        pages.remove(self)
        pages.insert(index - 1, self)
        for number, page in enumerate(pages, start=1):
            page.Index = number

    def TextReplace(self, old, new, case_sensitive, selected_only=False):
        self.text_replacements.append((old, new, case_sensitive))
        for shape in self.top_level:
            if shape.Type == 6:
                shape.Text.Story.Text = shape.Text.Story.Text.replace(old, new)


class FakePages(Collection):
    interface = "IVGPages"

    @property
    def Last(self):
        return self.values[-1]


class FakeExportFilter:
    interface = "ICorelExportFilter"

    def __init__(self, file_name):
        self.file_name = file_name

    def Finish(self):
        with open(self.file_name, "wb") as handle:
            handle.write(b"fake image")


class FakeApp:
    interface = "IVGApplication"

    def __init__(self, doc):
        self.doc = doc

    def CreateRGBColor(self, r, g, b):
        return FakeColor(("rgb", r, g, b))

    def CreateCMYKColor(self, c, m, y, k):
        return FakeColor(("cmyk", c, m, y, k))

    def CreateShapeRange(self):
        return FakeShapeRange(self.doc.ActivePage)

    def CreateRect(self, x, y, width, height):
        return (x, y, width, height)


class FakeDocument:
    interface = "IVGDocument"

    def __init__(self, pages=1):
        self.ids = itertools.count(1)
        self.selection = []
        self.pages = []
        self.reference_points = []
        self._reference_point = 9
        self.FileName = "test.cdr"
        self.FilePath = "C:/Designs"
        self.Dirty = False
        self.Application = FakeApp(self)
        for _ in range(pages):
            self.pages.append(FakePage(self, len(self.pages) + 1))
        self.ActivePage = self.pages[0]
        self.undo_calls = 0
        self.exports = []
        self.text_snapshots = []
        self.groups = []

    @property
    def ReferencePoint(self):
        return self._reference_point

    @ReferencePoint.setter
    def ReferencePoint(self, value):
        self._reference_point = value
        self.reference_points.append(value)

    @property
    def Pages(self):
        return FakePages(self.pages)

    @property
    def SelectionRange(self):
        return FakeShapeRange(self.ActivePage, self.selection)

    def ClearSelection(self):
        self.selection[:] = []

    def AddPages(self, count=1):
        for _ in range(count):
            self.pages.append(FakePage(self, len(self.pages) + 1))
        return self.pages[-1]

    def BeginCommandGroup(self, name=""):
        self.groups.append(name)
        # Enough undo for the tests: remember every text before the group.
        self.text_snapshots.append(
            [(s, s.Text.Story.Text) for page in self.pages for s in page.top_level if s.Type == 6]
        )

    def EndCommandGroup(self):
        pass

    def Undo(self, levels=1):
        self.undo_calls += levels
        for _ in range(levels):
            if self.text_snapshots:
                for shape, text in self.text_snapshots.pop():
                    shape.Text.Story.Text = text

    def ExportBitmap(self, file_name, *args):
        self.exports.append((file_name, args))
        return FakeExportFilter(file_name)


FAKE_CLASSES = [
    FakeColor, FakeFill, FakeOutline, FakeTransparency, FakeTextRange, FakeText, FakeTraceSettings, FakeBitmap,
    FakeContour, FakeDropShadow, FakeEffect, FakePolygon, FakePowerClip, FakeShape, FakeShapeRange, FakeLayer,
    FakePage, FakePages, FakeApp, FakeDocument,
]


def com_members(cls) -> set[str]:
    """Capitalised names a fake exposes: its claimed COM surface."""
    names = {name for name in vars(cls) if name[:1].isupper()}
    init = getattr(cls, "__init__", None)
    code = getattr(init, "__code__", None)
    if code is not None:
        names.update(name for name in code.co_names if name[:1].isupper() and not name.startswith("Fake"))
    return names - {"Collection"}


def build_scene() -> FakeDocument:
    """A two-page document with one of everything on page 1 (top-left mm bounds in comments)."""
    doc = FakeDocument(pages=2)
    page = doc.ActivePage
    page.CreateLayer("Notes")
    page.layers[0].Activate()
    specs = [
        ("rect", 1, 10, 237, 30, 40),    # x=10 y=20
        ("rect2", 1, 60, 247, 20, 20),   # x=60 y=30
        ("rect3", 1, 150, 257, 10, 10),  # x=150 y=30
        ("title", 6, 10, 177, 100, 20),  # x=10 y=100
        ("photo", 5, 20, 77, 60, 40),    # x=20 y=180
        ("curve", 3, 100, 100, 50, 50),  # x=100 y=147
    ]
    for name, shape_type, x, y, width, height in specs:
        page.new_shape(shape_type, x, y, width, height).Name = name
    page.top_level[3].Text.Story.Text = "Hello {{Name}}"
    members = [page.new_shape(1, 170, 20, 10, 10), page.new_shape(2, 185, 20, 10, 10)]
    group = FakeShapeRange(page, members).Group()
    group.Name = "grp"
    return doc
