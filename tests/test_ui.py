import os
import unittest
from unittest import mock

from linux_mentor import ui


class FakeStream:
    def __init__(self, tty):
        self.tty = tty

    def isatty(self):
        return self.tty


class UiTest(unittest.TestCase):
    def test_paint_wraps_text_when_forced(self):
        painted = ui.paint("Cześć", "teacher", force=True)
        self.assertTrue(painted.startswith("\033[36m"))
        self.assertTrue(painted.endswith(ui.RESET))
        self.assertIn("Cześć", painted)

    def test_paint_is_plain_without_color(self):
        self.assertEqual(ui.paint("Cześć", "teacher", force=False), "Cześć")

    def test_paint_ignores_unknown_style(self):
        self.assertEqual(ui.paint("Cześć", "nie-ma", force=True), "Cześć")

    def test_color_enabled_requires_tty(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertTrue(ui.color_enabled(FakeStream(True)))
            self.assertFalse(ui.color_enabled(FakeStream(False)))

    def test_no_color_environment_disables_colors(self):
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}, clear=True):
            self.assertFalse(ui.color_enabled(FakeStream(True)))
            self.assertEqual(ui.paint("x", "teacher", stream=FakeStream(True)), "x")

    def test_mentor_color_overrides_no_color(self):
        with mock.patch.dict(os.environ, {"NO_COLOR": "1", "MENTOR_COLOR": "1"}, clear=True):
            self.assertTrue(ui.color_enabled(FakeStream(False)))
        with mock.patch.dict(os.environ, {"MENTOR_COLOR": "0"}, clear=True):
            self.assertFalse(ui.color_enabled(FakeStream(True)))


if __name__ == "__main__":
    unittest.main()
