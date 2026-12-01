import os
import tempfile
import unittest

from autocompositingpro.core import clamp, validate_media_path


class CoreTests(unittest.TestCase):
    def test_empty_path(self):
        self.assertIn("No file", validate_media_path(""))

    def test_missing_path(self):
        self.assertIn("does not exist", validate_media_path("/certainly/not/a/file.mov"))

    def test_existing_media_path(self):
        with tempfile.NamedTemporaryFile(suffix=".exr") as handle:
            self.assertIsNone(validate_media_path(handle.name))

    def test_unknown_suffix_is_advisory(self):
        with tempfile.NamedTemporaryFile(suffix=".unknown") as handle:
            self.assertIn("may still support", validate_media_path(handle.name))

    def test_clamp(self):
        self.assertEqual(clamp(3, -1, 1), 1.0)
        self.assertEqual(clamp(-4, -1, 1), -1.0)
        self.assertEqual(clamp(0.5, 0, 1), 0.5)


if __name__ == "__main__":
    unittest.main()
