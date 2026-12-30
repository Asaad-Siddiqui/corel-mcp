import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import prepare_release


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.version = "1.0.0-preview.9"
        self.archive = Path(folder.name) / f"Corel-MCP-Windows-{self.version}.zip"
        self.archive.write_bytes(b"tested bytes")
        self.notes = self.archive.parent / "notes.md"

    def test_first_preview_has_a_direct_link_and_the_exact_hash(self):
        with patch.object(prepare_release, "git", return_value=""):
            prepare_release.prepare(self.archive, self.version)
        digest = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        self.assertEqual(self.archive.with_suffix(".zip.sha256").read_bytes(),
                         f"{digest}  {self.archive.name}\n".encode())
        body = self.notes.read_text(encoding="utf-8")
        self.assertIn(f"/releases/download/v{self.version}/{self.archive.name}", body)
        self.assertIn(digest, body)
        self.assertIn("Asaad-Siddiqui", body)

    def test_next_preview_uses_previous_tag_and_commit_summaries(self):
        tags = "v1.0.0-preview.9\nv1.0.0-preview.7\nv1.0.0-preview.5"
        history = "Internal fix\n\nRelease-note: Keep the original font.\0\nAdd page selection\0"
        with patch.object(prepare_release, "git", side_effect=[tags, history]) as git:
            prepare_release.prepare(self.archive, self.version)
        self.assertEqual(git.call_args.args[-1], "v1.0.0-preview.7..HEAD")
        body = self.notes.read_text(encoding="utf-8")
        self.assertIn("Keep the original font.", body)
        self.assertIn("Add page selection", body)
        self.assertNotIn("Internal fix", body)
        self.assertIn("compare/v1.0.0-preview.7...v1.0.0-preview.9", body)

    def test_unexpected_filename_or_version_cannot_be_published(self):
        for version in ("1.0.0-dev", "1.0.0-preview.8", "1.0.0-preview.9\ninvalid"):
            with self.assertRaises(ValueError):
                prepare_release.prepare(self.archive, version)
        self.assertFalse(self.notes.exists())

    def test_commit_subjects_cannot_embed_images_or_ping_accounts(self):
        entry, = prepare_release.changes(["![logo](example) @reader"])
        self.assertNotIn("![", entry)
        self.assertNotIn("@reader", entry)
