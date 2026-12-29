import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from ramu.editor import edit_draft
from ramu.enhance import Enhancer, RamuError


class EditorTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "draft.txt"
        self.original = "Tambahkan fitur infinite scroll\r\n"
        self.path.write_bytes(self.original.encode())
        self.model = Mock()
        self.model.complete.return_value = "Implementasikan infinite scroll dan uji paginasi."
        self.enhancer = Enhancer(self.model)

    def simulate(self, answer, interactive=True):
        source = io.StringIO(answer)
        output = io.StringIO()
        with patch.object(source, "isatty", return_value=interactive):
            changed = edit_draft(self.path, self.enhancer, source, output)
        return changed, output.getvalue()

    def test_accept_replaces_draft_only(self):
        changed, preview = self.simulate("y\n")
        self.assertTrue(changed)
        self.assertIn("Original draft:", preview)
        self.assertIn("Enhanced draft:", preview)
        self.assertIn("then press Enter", preview)
        self.assertEqual(self.path.read_text(), self.model.complete.return_value)

    def test_default_and_cancel_preserve_exact_bytes(self):
        for answer in ("\n", "n\n", ""):
            changed, preview = self.simulate(answer)
            self.assertFalse(changed)
            self.assertIn("Draft unchanged", preview)
            self.assertEqual(self.path.read_bytes(), self.original.encode())

    def test_model_error_leaves_original(self):
        self.model.complete.side_effect = RamuError("model unavailable")
        with self.assertRaises(RamuError):
            self.simulate("y\n")
        self.assertEqual(self.path.read_bytes(), self.original.encode())

    def test_noninteractive_rejected(self):
        with self.assertRaises(RamuError):
            self.simulate("y\n", False)
        self.model.complete.assert_not_called()
        self.assertEqual(self.path.read_bytes(), self.original.encode())

    def test_concurrent_draft_change_not_overwritten(self):
        def complete(*args):
            self.path.write_text("New draft")
            return "Enhanced draft"
        self.model.complete.side_effect = complete
        with self.assertRaisesRegex(RamuError, "Draft changed"):
            self.simulate("y\n")
        self.assertEqual(self.path.read_text(), "New draft")

    def test_slash_and_shell_commands_not_rewritten(self):
        for command in ("/help", "!git status", ""):
            self.path.write_text(command)
            changed, _ = self.simulate("y\n")
            self.assertFalse(changed)
            self.assertEqual(self.path.read_text(), command)
        self.model.complete.assert_not_called()

if __name__ == "__main__":
    unittest.main()
