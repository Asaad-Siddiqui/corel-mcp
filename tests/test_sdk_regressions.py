"""Offline contracts for the VGCore automation signatures used by both Python profiles."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))

from core import connection, sessions
from core.operations import _shape_type_name, apply_operations_raw, inspect_document_raw
from core.saving import save_as_cdr
from core.sdk import font_families, modified
from test_operations import Collection, Document, Shape
from test_sessions import DocumentConnection
from tools import live, preflight, text


class SDKTests(unittest.TestCase):
    def test_shape_names_are_vgcore_values(self):
        names = ["rectangle", "ellipse", "curve", "polygon", "bitmap", "text", "group"]
        for kind, name in enumerate(names, 1):
            self.assertEqual(_shape_type_name(SimpleNamespace(Type=kind)), name)
        self.assertEqual(text._CDR_TEXT_SHAPE, 6)
        self.assertEqual(preflight._CDR_TEXT_SHAPE, 6)

    def test_real_text_frame_readback_and_style(self):
        doc = Document()
        doc.Dirty = True
        doc.Unit = 3
        doc.Application = SimpleNamespace(FontList=SimpleNamespace(Count=2, Item=lambda i: ["Arial", "Georgia"][i-1]))
        apply_operations_raw(doc, [dict(op="text.create_frame", text="Original", font_size_pt=24,
                                        bounds=dict(x=15, y=15, width=95, height=20))])
        frame = doc.ActivePage.Shapes(1)
        frame.Text.Overflow = True
        frame.Text.FramesInLink = 2
        apply_operations_raw(doc, [dict(op="text.set_style", shape_id="1", expected_text="Original",
                                        font_family="Georgia", italic=True, alignment="right")])
        snapshot = inspect_document_raw(doc)
        self.assertTrue(snapshot["modified"])
        self.assertEqual(snapshot["document_unit"], "mm")
        row = snapshot["shapes"][0]
        self.assertEqual((row["type"], row["text"], row["editable_text"]), ("text", "Original", True))
        self.assertEqual((row["font_family"], row["font_size_pt"], row["italic"]), ("Georgia", 24, True))
        self.assertEqual((row["overflow"], row["linked_frames"], row["alignment_id"]), (True, 2, 2))
        self.assertEqual((row["bounds"]["x"], row["bounds"]["y"]), (15, 15))
        with self.assertRaisesRegex(ValueError, "differs"):
            apply_operations_raw(doc, [dict(op="text.set_style", shape_id="1", expected_text="wrong", bold=True)])
        with self.assertRaisesRegex(ValueError, "Unavailable"):
            apply_operations_raw(doc, [dict(op="text.set_style", shape_id="1", font_family="Missing")])
        self.assertFalse(frame.Text.Story.Bold)
        self.assertEqual(frame.Text.Story.Font, "Georgia")

    def test_reference_and_unit_restore_with_offset(self):
        doc = Document()
        doc.Unit = 1
        doc.ToUnits = lambda n, unit: n / 25.4
        page = doc.ActivePage
        page.SizeWidth, page.SizeHeight = 210 / 25.4, 297 / 25.4
        page.LeftX, page.BottomY = -10, 2
        create = page.ActiveLayer.CreateParagraphText

        def at_bottom_left(*args):
            self.assertEqual(doc.ReferencePoint, 5)
            return create(*args)

        page.ActiveLayer.CreateParagraphText = at_bottom_left
        apply_operations_raw(doc, [dict(op="text.create_frame", text="Test",
                                        bounds=dict(x=15, y=15, width=100, height=25))])
        shape = page.Shapes(1)
        self.assertAlmostEqual(shape.PositionX, -10 + 15 / 25.4)
        self.assertAlmostEqual(shape.PositionY, 2 + (297-15-25) / 25.4)
        apply_operations_raw(doc, [dict(op="shape.move", shape_id="1", x=10, y=22)])
        snapshot = inspect_document_raw(doc)
        self.assertEqual(snapshot["document_unit"], "inch")
        self.assertEqual(snapshot["shapes"][0]["bounds"], dict(x=10, y=22, width=100, height=25))
        with self.assertRaises(ValueError):
            apply_operations_raw(doc, [dict(op="unknown")])
        self.assertEqual((doc.ReferencePoint, doc.Unit), (9, 1))

    def test_non_text_items_and_unknown_state(self):
        doc = Document()
        doc.ActivePage.Shapes.values.extend(Shape(i, kind, 0, 0, 10, 10) for i, kind in enumerate((3, 5), 1))
        items = inspect_document_raw(doc, max_shapes=2)
        self.assertFalse(items["truncated"])
        self.assertTrue(all("editable_text" not in row for row in items["shapes"]))
        self.assertIsNone(modified(object()))
        self.assertFalse(modified(doc))

    def test_fonts_are_one_based_and_distinct(self):
        names = {1: "Georgia", 2: "Arial", 3: "Georgia"}
        app = SimpleNamespace(FontList=SimpleNamespace(Count=3, Item=names.__getitem__))
        self.assertEqual(font_families(app), ["Arial", "Georgia"])

    def test_short_and_long_paths_share_one_document_identity(self):
        doc = Document()
        doc.Unit = 3
        doc.Activate = Mock()
        doc.FilePath = str(Path.cwd() / "SHORT~1")
        long_path = str(Path.cwd() / "Short folder" / doc.FileName)
        conn = DocumentConnection(doc)
        manager = sessions.SessionManager()
        with patch.object(sessions, "get_connection", return_value=conn), patch.object(
            sessions.os.path, "realpath", side_effect=lambda path: path.replace("SHORT~1", "Short folder")
        ):
            session = manager.attach_by_name(long_path)
            self.assertEqual(session.file_path, os.path.normcase(long_path))
            doc.FilePath = str(Path.cwd() / "Short folder")
            self.assertIs(manager._resolve_document(session), doc)

    def test_same_name_cannot_redirect_closed_document(self):
        doc = Document()
        doc.Unit = 3
        doc.Activate = Mock()
        conn = DocumentConnection(doc)
        manager = sessions.SessionManager()
        with patch.object(sessions, "get_connection", return_value=conn):
            with self.assertRaisesRegex(RuntimeError, "unique"):
                manager.attach_by_name(str(Path.cwd() / doc.FileName))
            session = manager.attach_by_name(doc.FileName)
            doc.FilePath = str(Path.cwd())
            with self.assertRaisesRegex(RuntimeError, "no longer open"):
                manager.execute(session.session_id, lambda d: d.FileName)


class SaveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.target = Path(temp.name).resolve() / "copy.cdr"
        self.doc = Document()
        self.doc.Unit = 3
        self.doc.Activate = Mock()
        self.doc.FullFileName = str(self.target.with_name("original.cdr"))
        self.doc.FileName = "original.cdr"
        self.doc.FilePath = temp.name
        self.options = SimpleNamespace()
        self.doc.Application = SimpleNamespace(Documents=Collection([self.doc]),
                                               CreateStructSaveAsOptions=lambda: self.options)
        self.doc.SaveAs = Mock(side_effect=self.save)
        self.conn = DocumentConnection(self.doc)
        self.conn.safe_call = Mock(wraps=self.conn.safe_call)
        self.manager = sessions.SessionManager()
        for context in (patch.object(sessions, "get_connection", return_value=self.conn),
                        patch.object(live, "session_manager", self.manager),
                        patch.dict(os.environ, COREL_OUTPUT_ROOT=temp.name)):
            context.start()
            self.addCleanup(context.stop)
        self.session = self.manager.attach_by_name(self.doc.FileName)

    def save(self, path, options):
        self.assertIs(options, self.options)
        self.assertEqual(options.Filter, 1795)
        Path(path).write_bytes(b"saved")
        self.doc.FullFileName = path
        self.doc.FileName = Path(path).name

    def test_options_and_rebound_session(self):
        result = live.save_document_as(self.session.session_id, str(self.target))
        self.assertTrue(result.success, result.error)
        self.doc.SaveAs.assert_called_once_with(str(self.target), self.options)
        self.assertFalse(self.options.Overwrite)
        self.assertFalse(self.conn.safe_call.call_args.kwargs["idempotent"])
        self.assertEqual(result.data["session"]["document_name"], "copy.cdr")
        self.assertEqual(self.session.file_path, os.path.normcase(str(self.target)))

    def test_no_overwrite_and_open_target(self):
        self.target.write_bytes(b"protected")
        with self.assertRaises(FileExistsError):
            save_as_cdr(self.doc, self.target)
        with self.assertRaisesRegex(FileExistsError, "open"):
            save_as_cdr(self.doc, self.doc.FullFileName, overwrite=True)
        self.doc.SaveAs.assert_not_called()
        self.assertEqual(self.target.read_bytes(), b"protected")
        save_as_cdr(self.doc, self.target, overwrite=True)
        self.assertTrue(self.options.Overwrite)

    def test_save_failure_is_not_replayed_or_rebound(self):
        self.doc.SaveAs.side_effect = RuntimeError("COM conversion")
        result = live.save_document_as(self.session.session_id, str(self.target))
        self.assertEqual(result.code, "SAVE_AS_FAILED")
        self.doc.SaveAs.assert_called_once()
        self.assertFalse(self.conn.safe_call.call_args.kwargs["idempotent"])
        self.assertEqual(self.session.document_name, "original.cdr")
        self.assertFalse(self.target.exists())

    def test_silent_failure_does_not_report_success(self):
        self.doc.SaveAs.side_effect = None
        with self.assertRaisesRegex(OSError, "verified"):
            save_as_cdr(self.doc, self.target)


class AttachTests(unittest.TestCase):
    def test_dispatch_is_opt_in_and_identifies_actual_version(self):
        client = Mock()
        error = RuntimeError("not in ROT")
        error.hresult = -2147221021
        client.GetActiveObject.side_effect = error
        client.Dispatch.return_value = SimpleNamespace(Version="26.0.0.101", VersionMajor=26,
                                                      Visible=True, AppWindow=SimpleNamespace(Handle=4321))
        conn = object.__new__(connection.CorelDrawConnection)
        conn.config = connection.ConnectionConfig(app_name="CorelDRAW.Application.26", attach_policy="existing_only")
        conn._com_thread = SimpleNamespace(call=lambda fn: fn())
        with patch.object(connection.sys, "platform", "win32"), patch.object(
            connection, "win32com", SimpleNamespace(client=client), create=True
        ):
            self.assertFalse(conn.connect())
            self.assertIn("MK_E_UNAVAILABLE", conn.status.last_error)
            conn.config.attach_policy = "typo"
            self.assertFalse(conn.connect())
            client.Dispatch.assert_not_called()
            conn.config.attach_policy = "attach_or_launch"
            self.assertTrue(conn.connect())
            self.assertEqual(conn.status.connection_method, "dispatch")
            self.assertEqual(conn.status.window_handle, 4321)
            client.Dispatch.return_value.VersionMajor = 24
            self.assertFalse(conn.connect())
            self.assertIn("different major", conn.status.last_error)
