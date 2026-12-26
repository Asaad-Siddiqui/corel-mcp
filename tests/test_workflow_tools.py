import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.fonts import read_font_names
from core.models import ToolResult
from fake_corel import build_scene
from tools import workflow


class StubSessions:
    """Runs session actions directly against a fake document."""

    def __init__(self, doc):
        self.doc = doc

    def execute(self, session_id, action, **kwargs):
        return {"result": action(self.doc), "revision": 2, "session": {"session_id": session_id}}


def fake_export(path, **kwargs):
    Path(path).write_bytes(b"fake")
    return ToolResult.ok("exported", path=path)


class WorkflowToolTests(unittest.TestCase):
    def setUp(self):
        self.doc = build_scene()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patches = [
            mock.patch.object(workflow, "session_manager", StubSessions(self.doc)),
            mock.patch.object(workflow.export_tools, "export_png", fake_export),
            mock.patch.object(workflow.export_tools, "export_jpeg", fake_export),
            mock.patch.object(workflow.export_tools, "export_pdf", fake_export),
            mock.patch.dict(os.environ, {"COREL_OUTPUT_ROOT": ""}),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def names(self):
        return sorted(shape.Name for shape in self.doc.selection)

    def test_capabilities_lists_operations_and_parity(self):
        result = workflow.get_capabilities("shadow")
        self.assertTrue(result.success)
        ops = [item["op"] for item in result.data["operations"]]
        self.assertIn("effect.drop_shadow", ops)
        self.assertNotIn("shape.move", ops)
        self.assertEqual(sum(workflow.get_capabilities().data["photoshop_parity_summary"].values()), 128)

    def test_selection_modes(self):
        self.assertEqual(workflow.select_shapes("s", ["rect", "title"]).data["count"], 2)
        self.assertEqual(self.names(), ["rect", "title"])
        workflow.select_shapes("s", ["photo"], mode="add")
        workflow.select_shapes("s", ["rect"], mode="remove")
        self.assertEqual(self.names(), ["photo", "title"])
        selected = workflow.get_selection("s").data["shapes"]
        self.assertEqual({item["name"] for item in selected}, {"photo", "title"})
        workflow.select_shapes("s", mode="invert")
        self.assertEqual(self.names(), ["curve", "grp", "rect", "rect2", "rect3"])
        self.assertEqual(workflow.select_shapes("s", mode="clear").data["count"], 0)
        self.assertEqual(workflow.select_shapes("s", mode="all").data["count"], 7)
        self.assertFalse(workflow.select_shapes("s", ["missing"]).success)
        self.assertFalse(workflow.select_shapes("s", mode="replace").success)

    def test_export_tiles_slices_from_the_top_left(self):
        result = workflow.export_tiles("s", self.tmp.name, columns=3, rows=2, dpi=100)
        self.assertTrue(result.success, result.error)
        self.assertEqual(len(result.data["files"]), 6)
        first_file, first_args = self.doc.exports[0]
        self.assertTrue(first_file.endswith("test_tile_1_1.png"))
        # Page is 210 x 297; the first tile is the top-left one, measured from the bottom-left.
        self.assertEqual(first_args[-1], (0.0, 148.5, 70.0, 148.5))
        self.assertEqual(self.doc.exports[-1][1][-1], (140.0, 0.0, 70.0, 148.5))
        self.assertEqual(result.data["tile_px"], [276, 585])
        again = workflow.export_tiles("s", self.tmp.name, columns=3, rows=2, dpi=100)
        self.assertFalse(again.success)
        self.assertIn("already exists", again.error)

    def test_export_pages_restores_the_active_page(self):
        result = workflow.export_pages("s", self.tmp.name, format="pdf", pages="1-2")
        self.assertTrue(result.success, result.error)
        self.assertEqual([item["page"] for item in result.data["files"]], [1, 2])
        self.assertIs(self.doc.ActivePage, self.doc.pages[0])
        self.assertFalse(workflow.export_pages("s", self.tmp.name, pages="5").success)
        self.assertFalse(workflow.export_pages("s", "relative/dir").success)

    def test_output_root_is_enforced(self):
        with mock.patch.dict(os.environ, {"COREL_OUTPUT_ROOT": self.tmp.name}):
            outside = tempfile.gettempdir()
            result = workflow.export_pages("s", outside)
            self.assertFalse(result.success)
            self.assertIn("COREL_OUTPUT_ROOT", result.error)

    def test_generate_from_csv_fills_exports_and_restores(self):
        csv_path = Path(self.tmp.name) / "names.csv"
        csv_path.write_text("Name,rect\nAsha,ignored\nRavi,ignored\n", encoding="utf-8")
        seen = []

        def capture(path, **kwargs):
            seen.append(self.doc.ActivePage.top_level[3].Text.Story.Text)
            return fake_export(path)

        with mock.patch.object(workflow.export_tools, "export_png", capture):
            dry = workflow.generate_from_csv("s", str(csv_path), dry_run=True)
            self.assertEqual((dry.data["matched_columns"], dry.data["rows"], seen), (["Name"], 2, []))
            out = Path(self.tmp.name) / "out"
            result = workflow.generate_from_csv("s", str(csv_path), str(out), filename_column="Name")
        self.assertTrue(result.success, result.error)
        self.assertEqual(seen, ["Hello Asha", "Hello Ravi"])
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["Asha.png", "Ravi.png"])
        # One undo per row brings the template back.
        self.assertEqual(self.doc.undo_calls, 2)

    def test_generate_from_csv_rejects_templates_without_fields(self):
        csv_path = Path(self.tmp.name) / "other.csv"
        csv_path.write_text("City\nPune\n", encoding="utf-8")
        result = workflow.generate_from_csv("s", str(csv_path), self.tmp.name)
        self.assertFalse(result.success)
        self.assertIn("No merge fields", result.error)
        self.assertEqual(self.doc.undo_calls, 0)

    def test_scripts_are_off_by_default(self):
        with mock.patch.dict(os.environ, {"COREL_ALLOW_SCRIPTS": ""}):
            result = workflow.execute_script("s", 1, "result = 1")
            self.assertFalse(result.success)
            self.assertIn("COREL_ALLOW_SCRIPTS", result.error)
        with mock.patch.dict(os.environ, {"COREL_ALLOW_SCRIPTS": "1"}):
            result = workflow.execute_script("s", 1, "result = page.Shapes.Count")
            self.assertEqual(result.data["result"], 7)

    def test_font_names_are_read_from_a_real_font_file(self):
        arial = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arial.ttf"
        if not arial.is_file():
            self.skipTest("arial.ttf is not available")
        names = read_font_names(arial)
        self.assertEqual((names["families"], names["kind"]), (["Arial"], "TrueType"))
        with self.assertRaises(ValueError):
            read_font_names(__file__)


if __name__ == "__main__":
    unittest.main()
