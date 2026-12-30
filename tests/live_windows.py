"""Manual smoke test. Uses a new document only. Requires a ready, empty CorelDRAW window."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from contextlib import contextmanager


@contextmanager
def client(command, env):
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8", env=env) as proc:
        seq = 0

        def rpc(method, params):
            nonlocal seq
            seq += 1
            message = dict(jsonrpc="2.0", method=method, params=params)
            if not method.startswith("notifications/"):
                message["id"] = seq
            proc.stdin.write(json.dumps(message) + "\n")
            proc.stdin.flush()
            if "id" in message:
                line = proc.stdout.readline()
                if not line:
                    raise RuntimeError(f"Server stopped during {method}")
                reply = json.loads(line)
                assert reply["id"] == seq and "result" in reply, reply
                return reply["result"]

        def call(name, reject=False, **args):
            result = rpc("tools/call", {"name": name, "arguments": args})
            raw = result["content"][0]["text"]
            if result.get("isError"):
                assert reject, (name, raw)
                return raw
            data = json.loads(raw)
            if reject:
                assert data.get("success") is False, (name, raw)
                return data["error"]
            assert data.get("success", True), (name, raw)
            return data.get("data", data)

        try:
            hello = rpc("initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                          clientInfo=dict(name="smoke", version="1")))
            print(hello["serverInfo"], flush=True)
            rpc("notifications/initialized", {})
            yield call
        finally:
            proc.stdin.close()
            proc.wait(timeout=20)


def run(exe, legacy):
    env = dict(os.environ, PYTHONUNBUFFERED="1", COREL_TOOL_PROFILE="compact")
    root = Path(__file__).resolve().parents[1]
    desktop = [str(exe.resolve()), "--direct"]
    command = [sys.executable, str(root / "server/server.py"), "--transport", "stdio"] if legacy else desktop
    folder = Path(tempfile.mkdtemp(prefix="corelmcp-test-"))
    print("Test outputs", folder, flush=True)
    cdr = folder / "check.cdr"
    with client(command, env) as call:
        status = call("corel_status")
        print(status["version"], status["connection_method"], status["window_handle"], flush=True)
        assert status["connected"] and not status["documents"], "Use an empty CorelDRAW session"
        if not legacy:
            call("get_operation_schema", prefix="text.")
        fonts = call("list_fonts", query="Arial", limit=1)
        assert fonts["source"] == "corel" and fonts["fonts"] == ["Arial"]
        assert "Georgia" in call("list_fonts", query="georgia")["fonts"]
        session = call("create_new_document", width_mm=210, height_mm=297)
        sid = session["session_id"]

        def inspect():
            result = call("inspect_document", session_id=sid)
            return result["revision"], result["result" if legacy else "document"]

        def apply(rev, op, reject=False):
            return call("apply_operations", reject=reject, session_id=sid, expected_revision=rev,
                        operations=[op], label="Corel MCP smoke test")

        rev, before = inspect()
        assert not before["shapes"]
        apply(rev, dict(op="text.create_frame", text="Proof", font_family="Arial", font_size_pt=24,
                        bounds=dict(x=15, y=15, width=110, height=30)))
        rev, first = inspect()
        shape = first["shapes"][0]
        print("Frame", shape, flush=True)
        assert first["modified" if legacy else "dirty"]
        assert shape.get("type_name", shape["type"]) == "text" and shape["editable_text"]
        assert shape["font_size_pt"] == 24 and shape["font_family"] == "Arial"
        assert all(abs(shape["bounds"][k] - 15) < 0.01 for k in ("x", "y"))
        change = dict(op="text.set_style", shape_id=shape["shape_id"], expected_text=shape["text"], font_family="Georgia")
        if not legacy:
            assert "Unavailable" in apply(rev, dict(change, font_family="Unavailable Test Font 999"), True)
        apply(rev, change)
        rev, changed = inspect()
        updated = changed["shapes"][0]
        assert updated["font_family"] == "Georgia" and updated["text"] == shape["text"]
        assert updated["font_size_pt"] == 24 and updated["overflow"] is False
        assert changed["document_unit"] == first["document_unit"]
        if not legacy:
            ops = [dict(op="layer.create", name="Grid")]
            for row in range(2):
                for column in range(2):
                    x, y = 15+45*column, 60+20*row
                    ops.extend([dict(op="shape.create_rectangle", bounds=dict(x=x, y=y, width=45, height=20),
                                     stroke="#112233", stroke_mm=0.25),
                                dict(op="text.create_frame", text=f"{row}-{column}", font_size_pt=11,
                                     bounds=dict(x=x+2, y=y+2, width=41, height=16))])
            call("apply_operations", session_id=sid, expected_revision=rev, label="Test grid", operations=ops)
            grid = call("inspect_table", session_id=sid, layer="Grid")
            table = grid["table"]
            assert table["inferred"] and (table["row_count"], table["column_count"]) == (2, 2)
            assert not table["unassigned_text_ids"] and not table["overlapping_anchors"]
            cell = table["cells"][3]
            assert cell["text"][0]["text"] == "1-1"
            apply(grid["revision"], dict(op="outline.set", shape_id=cell["rectangle"]["shape_id"],
                                         stroke="#0055AA", stroke_mm=0.6))
            cells = call("inspect_table", session_id=sid, layer="Grid")["table"]["cells"]
            assert abs(cells[3]["rectangle"]["stroke_mm"]-0.6) < 0.001
        png = folder / "proof.png"
        call("render_preview", session_id=sid, destination_path=str(png), width_px=640)
        assert png.read_bytes().startswith(b"\x89PNG")
        existing = folder / "occupied.cdr"
        existing.write_bytes(b"untouched")
        error = call("save_document_as", reject=True, session_id=sid, destination_path=str(existing))
        assert "exist" in error.lower() and existing.read_bytes() == b"untouched"
        call("save_document_as", session_id=sid, destination_path=str(cdr), overwrite=False)
        assert cdr.stat().st_size > 0
        rev, saved = inspect()
        assert not saved["modified" if legacy else "dirty"] and saved["name"].lower() == cdr.name
        original = cdr
        original_bytes = original.read_bytes()
        cdr = folder / "copy.cdr"
        call("save_document_as", session_id=sid, destination_path=str(cdr), overwrite=False)
        rev, copy = inspect()
        assert copy["name"].lower() == cdr.name and original.read_bytes() == original_bytes
        call("detach_document", session_id=sid)

    with client(desktop, env) as call:
        assert call("corel_status")["connected"]
        for action, path_arg in (("attach_open_document", "name_or_path"), ("open_document", "path")):
            sid = call(action, **{path_arg: str(cdr)})["session_id"]
            snapshot = call("inspect_document", session_id=sid)
            row = next(s for s in snapshot["document"]["shapes"] if s.get("text") == shape["text"])
            assert row["text"] == shape["text"] and row["font_family"] == "Georgia"
            call("close_saved_document", session_id=sid, expected_revision=snapshot["revision"], path=str(cdr))
    print("Live save, reopen, identity, text, units and font checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=Path("dist/CorelMcp.exe"))
    parser.add_argument("--python", action="store_true", help="Use the Python server for creation, edit and save")
    args = parser.parse_args()
    run(args.exe, args.python)
