import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.operations import OPERATIONS, apply_operations_raw, inspect_document_raw, parse_color
from core.photoshop_parity import PARITY
from fake_corel import FAKE_CLASSES, build_scene, com_members

THIS_FILE = str(Path(__file__).resolve())
BOX = {"x": 10, "y": 10, "width": 40, "height": 20}

# One valid call per operation, run against build_scene().
EXAMPLES = {
    "text.set_content": {"shape_id": "title", "value": "New"},
    "text.set_style": {"shape_id": "title", "font_family": "Arial", "italic": True, "alignment": "center", "color": "#FF0000", "tracking": 20},
    "text.create_frame": {"bounds": BOX, "text": "Body"},
    "text.create_artistic": {"x": 10, "y": 50, "text": "Hi", "font_size_pt": 24},
    "text.set_ranges": {"shape_id": "title", "ranges": [{"from": 0, "to": 5, "bold": True, "color": [255, 0, 0]}]},
    "text.replace": {"shape_id": "title", "find": "Hello", "replace": "Bye"},
    "text.fit_to_frame": {"shape_id": "title"},
    "text.convert": {"shape_id": "title", "to": "artistic"},
    "text.fit_to_path": {"shape_id": "title", "path": "curve"},
    "text.change_case": {"shape_id": "title", "case": "upper"},
    "shape.set_bounds": {"shape_id": "rect", "bounds": BOX},
    "shape.move": {"shape_id": "rect", "x": 5, "y": 5},
    "shape.resize": {"shape_id": "rect", "width": 10, "height": 10},
    "shape.create_rectangle": {"bounds": BOX, "corner_radius": 3, "fill": "gold", "outline": "none"},
    "shape.create_ellipse": {"bounds": BOX, "fill": [0, 0, 0, 100]},
    "shape.create_line": {"x1": 0, "y1": 0, "x2": 50, "y2": 50, "outline": {"width": 1, "color": "black"}},
    "shape.create_polygon": {"bounds": BOX, "sides": 5, "star": True, "sharpness": 40},
    "shape.delete": {"shape_id": "rect"},
    "shape.rotate": {"shape_id": "rect", "angle_degrees": 45},
    "shape.rename": {"shape_id": "rect", "name": "hero"},
    "shape.move_by": {"shape_id": "rect", "dx": 5, "dy": 10},
    "shape.scale": {"shape_id": "rect", "percent": 50},
    "shape.flip": {"shape_id": "rect", "axis": "horizontal"},
    "shape.skew": {"shape_id": "rect", "angle_x": 10},
    "shape.fit_to_page": {"shape_id": "rect"},
    "shape.align": {"shape_ids": ["rect", "rect2"], "edge": "center"},
    "shape.distribute": {"shape_ids": ["rect", "rect2", "rect3"], "direction": "horizontal"},
    "shape.order": {"shape_id": "rect", "action": "above", "reference": "rect2"},
    "shape.set_opacity": {"shape_id": "rect", "opacity": 40},
    "shape.set_blend_mode": {"shape_id": "rect", "mode": "multiply"},
    "shape.set_visible": {"shape_id": "rect", "visible": False},
    "shape.set_locked": {"shape_id": "rect", "locked": True},
    "shape.duplicate": {"shape_id": "rect", "dx": 5, "dy": 5, "name": "rect_copy"},
    "shape.step_repeat": {"shape_id": "rect3", "columns": 2, "rows": 2, "gap_x": 1, "gap_y": 1},
    "shape.group": {"shape_ids": ["rect", "rect2"], "name": "pair"},
    "shape.ungroup": {"shape_id": "grp"},
    "shape.boolean": {"mode": "trim", "shape_id": "rect", "other": "rect2"},
    "shape.convert_to_curves": {"shape_id": "rect"},
    "shape.convert_to_bitmap": {"shape_id": "rect", "dpi": 150},
    "shape.convert_to_symbol": {"shape_id": "rect", "name": "Logo"},
    "shape.move_to_layer": {"shape_id": "rect", "layer": "Notes"},
    "fill.set_cmyk": {"shape_id": "rect", "value": [0, 100, 100, 0]},
    "fill.set_rgb": {"shape_id": "rect", "value": [1, 2, 3]},
    "fill.set": {"shape_id": "rect", "color": "#102030"},
    "fill.none": {"shape_id": "rect"},
    "fill.gradient": {"shape_id": "rect", "start": "white", "end": "black", "angle": 90},
    "outline.set": {"shape_id": "rect", "width": 0.5, "color": "red", "join": "round"},
    "outline.none": {"shape_id": "rect"},
    "image.place": {"path": THIS_FILE, "x": 10, "y": 10, "width": 60},
    "bitmap.resample": {"shape_id": "photo", "width_px": 300},
    "bitmap.convert_mode": {"shape_id": "photo", "mode": "cmyk"},
    "bitmap.trace": {"shape_id": "photo"},
    "bitmap.apply_effect": {"shape_id": "photo", "undo_label": "Blur", "command": "RecordedEffect A=1"},
    "bitmap.replace": {"shape_id": "photo", "path": THIS_FILE},
    "effect.drop_shadow": {"shape_id": "rect", "offset_x": 3, "offset_y": 4, "blend_mode": "multiply"},
    "effect.outer_glow": {"shape_id": "rect"},
    "effect.inner_shadow": {"shape_id": "rect"},
    "effect.contour": {"shape_id": "rect", "offset": 2, "fill": "white", "separate": True},
    "effect.clear": {"shape_id": "rect", "type": "drop_shadow"},
    "transparency.gradient": {"shape_id": "rect"},
    "adjust.brightness_contrast": {"shape_id": "photo", "brightness": 10, "contrast": 5},
    "adjust.hue_saturation": {"shape_id": "photo", "saturation": 20},
    "adjust.desaturate": {"shape_id": "photo"},
    "adjust.color_balance": {"shape_id": "photo", "cyan_red": 10},
    "adjust.gamma": {"shape_id": "photo", "gamma": 1.2},
    "adjust.invert": {"shape_id": "photo"},
    "adjust.posterize": {"shape_id": "photo", "levels": 4},
    "powerclip.place": {"shape_ids": ["photo"], "container": "rect", "center": True},
    "powerclip.extract": {"shape_id": "rect"},
    "layer.create": {"name": "Cut"},
    "layer.delete": {"layer": "Notes"},
    "layer.rename": {"layer": "Notes", "name": "Guides"},
    "layer.set": {"layer": "Notes", "visible": False, "locked": True},
    "layer.reorder": {"layer": "Notes", "position": "above", "reference": "Layer 1"},
    "layer.activate": {"layer": "Notes"},
    "page.append": {"width_mm": 100, "height_mm": 50},
    "page.activate": {"page_index": 2},
    "page.delete": {"page_index": 2},
    "page.set_size": {"width_mm": 100, "height_mm": 100},
    "page.rename": {"name": "Front"},
    "page.reorder": {"page_index": 2, "to_index": 1},
    "page.set_background": {"color": "#000000"},
    "page.crop": {"bounds": {"x": 10, "y": 20, "width": 100, "height": 100}},
    "recipe.sticker_outline": {"shape_id": "rect", "border": 3, "cut_line": "magenta"},
    "recipe.watermark": {"text": "PROOF"},
    "recipe.photo_grid": {"shape_id": "photo", "width": 35, "height": 45},
}


def run(doc, *ops):
    return apply_operations_raw(doc, list(ops))


def top_left(doc, name):
    shapes = {s["name"]: s["bounds"] for s in inspect_document_raw(doc)["shapes"]}
    return shapes[name]


def shape(doc, name):
    for candidate in doc.ActivePage.top_level:
        if candidate.Name == name:
            return candidate
        for child in candidate.children:
            if child.Name == name:
                return child
    raise AssertionError(f"no shape named {name}")


class CatalogTests(unittest.TestCase):
    def test_every_operation_has_a_working_example(self):
        self.assertEqual(sorted(set(OPERATIONS) - set(EXAMPLES)), [])
        self.assertEqual(sorted(set(EXAMPLES) - set(OPERATIONS)), [])
        for name, payload in EXAMPLES.items():
            with self.subTest(op=name):
                doc = build_scene()
                result = run(doc, {"op": name, **payload})
                self.assertEqual(result[0]["op"], name)
                # Positions are read and written with the bottom-left reference point only.
                self.assertEqual(doc.reference_points[0], 5)
                self.assertEqual(doc.ReferencePoint, 9)

    def test_fakes_only_expose_members_of_the_real_type_library(self):
        snapshot = json.loads((Path(__file__).parent / "fixtures" / "vgcore_members.json").read_text(encoding="utf-8"))
        for cls in FAKE_CLASSES:
            with self.subTest(fake=cls.__name__):
                unknown = com_members(cls) - set(snapshot[cls.interface]) - {"Count", "Item"}
                self.assertEqual(sorted(unknown), [])

    def test_photoshop_parity_targets_exist(self):
        from tools import live, workflow

        self.assertEqual(len(PARITY), 128)
        for name, (status, targets, _note) in PARITY.items():
            with self.subTest(tool=name):
                self.assertIn(status, {"full", "partial", "unsupported"})
                self.assertEqual(bool(targets), status != "unsupported")
                for target in targets:
                    known = target in OPERATIONS or hasattr(live, target) or hasattr(workflow, target)
                    self.assertTrue(known, f"{name} points at unknown {target}")

    def test_unknown_operation_and_bad_arguments_are_rejected(self):
        doc = build_scene()
        with self.assertRaisesRegex(ValueError, "Unsupported operation"):
            run(doc, {"op": "shape.explode"})
        with self.assertRaisesRegex(ValueError, "missing parameter 'x'"):
            run(doc, {"op": "shape.move", "shape_id": "rect"})
        with self.assertRaisesRegex(ValueError, "axis"):
            run(doc, {"op": "shape.flip", "shape_id": "rect", "axis": "diagonal"})
        with self.assertRaisesRegex(ValueError, "bitmap shape"):
            run(doc, {"op": "bitmap.resample", "shape_id": "rect", "dpi": 300})
        with self.assertRaisesRegex(ValueError, "between 0 and 100"):
            run(doc, {"op": "shape.set_opacity", "shape_id": "rect", "opacity": 140})
        with self.assertRaisesRegex(ValueError, "at least one page"):
            single = build_scene()
            single.pages[1].Delete()
            run(single, {"op": "page.delete", "page_index": 1})

    def test_legacy_aliases_still_resolve(self):
        self.assertEqual(run(build_scene(), {"op": "append_page"})[0]["page_index"], 3)
        doc = build_scene()
        self.assertEqual(run(doc, {"op": "recipe.gradient_fade", "shape_id": "rect"})[0]["op"], "recipe.gradient_fade")


class ColorTests(unittest.TestCase):
    def test_color_forms(self):
        self.assertEqual(parse_color("#FF8000"), ("rgb", (255, 128, 0)))
        self.assertEqual(parse_color("fff"), ("rgb", (255, 255, 255)))
        self.assertEqual(parse_color("Gold"), ("rgb", (212, 175, 55)))
        self.assertEqual(parse_color([0, 20, 100, 0]), ("cmyk", (0, 20, 100, 0)))
        self.assertEqual(parse_color({"rgb": [1, 2, 3]}), ("rgb", (1, 2, 3)))
        for bad in ("nope", [300, 0, 0], [1, 2], None):
            with self.assertRaises(ValueError):
                parse_color(bad)


class GeometryTests(unittest.TestCase):
    def test_inspect_reports_types_layers_and_pages(self):
        info = inspect_document_raw(build_scene())
        types = {s["name"]: s["type"] for s in info["shapes"] if s["name"]}
        self.assertEqual(types["title"], "text")
        self.assertEqual(types["photo"], "bitmap")
        self.assertEqual(types["curve"], "curve")
        self.assertEqual(types["grp"], "group")
        self.assertEqual(top_left(build_scene(), "rect"), {"x": 10.0, "y": 20.0, "width": 30.0, "height": 40.0})
        self.assertEqual([layer["name"] for layer in info["layers"]], ["Layer 1", "Notes"])
        self.assertEqual([p["index"] for p in info["page_list"]], [1, 2])
        title = next(s for s in info["shapes"] if s["name"] == "title")
        self.assertEqual(title["text"], "Hello {{Name}}")

    def test_move_by_scale_and_fit(self):
        doc = build_scene()
        run(doc, {"op": "shape.move_by", "shape_id": "rect", "dx": 5, "dy": 10})
        self.assertEqual(top_left(doc, "rect"), {"x": 15.0, "y": 30.0, "width": 30.0, "height": 40.0})
        run(doc, {"op": "shape.scale", "shape_id": "rect", "percent": 50})
        self.assertEqual(top_left(doc, "rect"), {"x": 22.5, "y": 40.0, "width": 15.0, "height": 20.0})
        run(doc, {"op": "shape.fit_to_page", "shape_id": "rect", "margin": 5})
        b = top_left(doc, "rect")
        self.assertEqual((b["x"], b["width"]), (5.0, 200.0))
        self.assertAlmostEqual(b["y"], (297 - b["height"]) / 2, places=2)

    def test_align_and_distribute(self):
        doc = build_scene()
        run(
            doc,
            {"op": "shape.align", "shape_ids": ["rect2"], "edge": "right"},
            {"op": "shape.align", "shape_ids": ["rect2"], "edge": "bottom"},
            {"op": "shape.align", "shape_ids": ["rect3"], "edge": "top", "to": "rect"},
        )
        self.assertEqual(top_left(doc, "rect2"), {"x": 190.0, "y": 277.0, "width": 20.0, "height": 20.0})
        self.assertEqual(top_left(doc, "rect3")["y"], 20.0)

        doc = build_scene()
        run(doc, {"op": "shape.distribute", "shape_ids": ["rect3", "rect", "rect2"], "direction": "horizontal"})
        # rect spans 10-40 and rect3 150-160, so rect2 (20 wide) sits in the middle of the 110 mm gap.
        self.assertEqual(top_left(doc, "rect2")["x"], 85.0)
        run(doc, {"op": "shape.distribute", "shape_ids": ["rect", "rect2", "rect3"], "direction": "horizontal", "gap": 2})
        self.assertEqual([top_left(doc, n)["x"] for n in ("rect", "rect2", "rect3")], [10.0, 42.0, 64.0])

    def test_step_repeat_and_photo_grid(self):
        doc = build_scene()
        result = run(doc, {"op": "shape.step_repeat", "shape_id": "rect3", "columns": 3, "rows": 2, "gap_x": 5, "gap_y": 2})
        self.assertEqual(len(result[0]["created"]), 5)
        xs = sorted({s["bounds"]["x"] for s in inspect_document_raw(doc)["shapes"] if s["name"] == "rect3"})
        ys = sorted({s["bounds"]["y"] for s in inspect_document_raw(doc)["shapes"] if s["name"] == "rect3"})
        self.assertEqual((xs, ys), ([150.0, 165.0, 180.0], [30.0, 42.0]))

        doc = build_scene()
        result = run(doc, {"op": "recipe.photo_grid", "shape_id": "photo", "width": 35, "height": 45, "gap": 2, "margin": 5})[0]
        self.assertEqual((result["columns"], result["rows"]), (5, 6))
        self.assertEqual(len(result["created"]), 29)
        photos = [s["bounds"] for s in inspect_document_raw(doc)["shapes"] if s["name"] == "photo"]
        self.assertLessEqual(max(b["x"] + b["width"] for b in photos), 205.0)
        self.assertLessEqual(max(b["y"] + b["height"] for b in photos), 292.0)

    def test_page_crop_keeps_content_relative_to_the_region(self):
        doc = build_scene()
        shape(doc, "rect2").Locked = True
        result = run(doc, {"op": "page.crop", "bounds": {"x": 10, "y": 20, "width": 100, "height": 100}})[0]
        info = inspect_document_raw(doc)
        self.assertEqual((info["canvas"]["width"], info["canvas"]["height"]), (100.0, 100.0))
        self.assertEqual(top_left(doc, "rect"), {"x": 0.0, "y": 0.0, "width": 30.0, "height": 40.0})
        self.assertEqual(top_left(doc, "title")["y"], 80.0)
        self.assertEqual(result["skipped_locked"], [str(shape(doc, "rect2").StaticID)])

    def test_created_shapes_land_on_top_left_coordinates(self):
        doc = build_scene()
        run(
            doc,
            {"op": "shape.create_ellipse", "name": "dot", "bounds": {"x": 5, "y": 6, "width": 7, "height": 8}},
            {"op": "text.create_artistic", "name": "label", "x": 12, "y": 34, "text": "Cup"},
            {"op": "image.place", "name": "logo", "path": THIS_FILE, "x": 10, "y": 10, "width": 60},
        )
        self.assertEqual(top_left(doc, "dot"), {"x": 5.0, "y": 6.0, "width": 7.0, "height": 8.0})
        self.assertEqual((top_left(doc, "label")["x"], top_left(doc, "label")["y"]), (12.0, 34.0))
        self.assertEqual(top_left(doc, "logo"), {"x": 10.0, "y": 10.0, "width": 60.0, "height": 40.0})

    def test_bitmap_replace_fits_the_old_slot_and_keeps_the_name(self):
        doc = build_scene()
        old_id = shape(doc, "photo").StaticID
        new_id = run(doc, {"op": "bitmap.replace", "shape_id": "photo", "path": THIS_FILE})[0]["shape_id"]
        self.assertNotEqual(str(old_id), new_id)
        # 120x80 import into a 60x40 slot at (20,180): same aspect, exact fit.
        self.assertEqual(top_left(doc, "photo"), {"x": 20.0, "y": 180.0, "width": 60.0, "height": 40.0})
        self.assertIn(("OrderFrontOf", old_id), shape(doc, "photo").calls)


class EffectTests(unittest.TestCase):
    def test_opacity_blend_mode_and_gradient_transparency(self):
        doc = build_scene()
        run(doc, {"op": "shape.set_blend_mode", "shape_id": "rect", "mode": "screen"})
        transparency = shape(doc, "rect").Transparency
        self.assertEqual((transparency.Type, transparency.uniform, transparency.MergeMode), (1, 0, 28))
        run(doc, {"op": "shape.set_opacity", "shape_id": "rect", "opacity": 30})
        self.assertEqual(transparency.uniform, 70)
        run(doc, {"op": "shape.set_opacity", "shape_id": "rect", "opacity": 100})
        self.assertEqual(transparency.Type, 0)
        run(doc, {"op": "transparency.gradient", "shape_id": "rect", "start_opacity": 100, "end_opacity": 20, "direction": "left_to_right"})
        self.assertEqual(transparency.fountain, (0, 80, 1, 0.0))

    def test_shadow_offsets_use_downward_y(self):
        doc = build_scene()
        run(doc, {"op": "effect.drop_shadow", "shape_id": "rect", "offset_x": 3, "offset_y": 4, "opacity": 60, "feather": 10, "color": "#000000"})
        effect = shape(doc, "rect").effects[5]
        self.assertEqual(effect.args[:5], (0, 60, 10, 3.0, -4.0))
        self.assertEqual(effect.args[5].value, ("rgb", 0, 0, 0))
        run(doc, {"op": "effect.clear", "shape_id": "rect", "type": "drop_shadow"})
        self.assertNotIn(5, shape(doc, "rect").effects)

    def test_sticker_outline_builds_a_contour(self):
        doc = build_scene()
        result = run(doc, {"op": "recipe.sticker_outline", "shape_id": "rect", "border": 4, "cut_line": [0, 100, 0, 0], "separate": True})[0]
        effect = shape(doc, "rect").effects[6]
        self.assertEqual(effect.args, (1, 4.0, 1))
        self.assertEqual(effect.Contour.FillColor.value, ("rgb", 255, 255, 255))
        self.assertEqual(effect.Contour.OutlineColor.value, ("cmyk", 0, 100, 0, 0))
        self.assertEqual(effect.Contour.CornerType, 2)
        self.assertEqual(len(result["separated"]), 2)

    def test_boolean_uses_the_source_and_the_other_shape(self):
        doc = build_scene()
        source, other = shape(doc, "rect").StaticID, shape(doc, "rect2").StaticID
        new_id = run(doc, {"op": "shape.boolean", "mode": "trim", "shape_id": "rect", "other": "rect2", "keep_other": True, "name": "cut"})[0]["shape_id"]
        self.assertEqual(shape(doc, "cut").calls[0], ("Trim", source, other, False, True))
        self.assertEqual(str(shape(doc, "cut").StaticID), new_id)

    def test_text_styling_and_ranges(self):
        doc = build_scene()
        run(
            doc,
            {"op": "text.set_style", "shape_id": "title", "alignment": "right", "underline": True, "all_caps": True, "line_spacing": 120, "color": [0, 0, 0, 100]},
            {"op": "text.set_ranges", "shape_id": "title", "ranges": [{"from": 0, "to": 5, "font_family": "Impact", "font_size_pt": 30, "color": "red"}]},
            {"op": "text.replace", "find": "{{Name}}", "replace": "Akash"},
        )
        text = shape(doc, "title").Text
        self.assertEqual((text.Story.Alignment, text.Story.Underline, text.Story.Case, text.Story.LineSpacing), (2, 1, 2, 120.0))
        self.assertEqual(shape(doc, "title").Fill.UniformColor.value, ("cmyk", 0, 0, 0, 100))
        self.assertEqual((text.ranges[(0, 5)].Font, text.ranges[(0, 5)].Size), ("Impact", 30.0))
        self.assertEqual(text.ranges[(0, 5)].Fill.UniformColor.value, ("rgb", 255, 0, 0))
        self.assertEqual(text.Story.Text, "Hello Akash")

    def test_powerclip_round_trip_and_structure_changes_stay_addressable(self):
        doc = build_scene()
        run(
            doc,
            {"op": "powerclip.place", "shape_ids": ["photo"], "container": "rect"},
            {"op": "powerclip.extract", "shape_id": "rect"},
            {"op": "shape.move", "shape_id": "photo", "x": 0, "y": 0},
            {"op": "shape.group", "shape_ids": ["rect", "rect2"], "name": "pair"},
            {"op": "shape.ungroup", "shape_id": "pair"},
            {"op": "shape.convert_to_bitmap", "shape_id": "rect"},
            {"op": "adjust.invert", "shape_id": "rect"},
        )
        self.assertEqual(shape(doc, "rect").Type, 5)
        self.assertEqual((top_left(doc, "photo")["x"], top_left(doc, "photo")["y"]), (0.0, 0.0))

    def test_page_switch_retargets_later_operations(self):
        doc = build_scene()
        run(
            doc,
            {"op": "page.activate", "page_index": 2},
            {"op": "shape.create_rectangle", "name": "back", "bounds": BOX},
            {"op": "page.set_background", "color": "none"},
        )
        self.assertEqual([s.Name for s in doc.pages[1].top_level], ["back"])
        with self.assertRaisesRegex(ValueError, "not found on active page"):
            run(doc, {"op": "shape.delete", "shape_id": "rect"})


if __name__ == "__main__":
    unittest.main()
