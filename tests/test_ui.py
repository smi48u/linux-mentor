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
        painted = ui.paint("Cześć", "heading", force=True)
        self.assertTrue(painted.startswith("\033[1;35m"))
        self.assertTrue(painted.endswith(ui.RESET))
        self.assertIn("Cześć", painted)

    def test_paint_is_plain_without_color(self):
        self.assertEqual(ui.paint("Cześć", "heading", force=False), "Cześć")

    def test_paint_ignores_unknown_style(self):
        self.assertEqual(ui.paint("Cześć", "nie-ma", force=True), "Cześć")

    def test_color_enabled_requires_tty(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertTrue(ui.color_enabled(FakeStream(True)))
            self.assertFalse(ui.color_enabled(FakeStream(False)))

    def test_no_color_environment_disables_colors(self):
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}, clear=True):
            self.assertFalse(ui.color_enabled(FakeStream(True)))
            self.assertEqual(ui.paint("x", "heading", stream=FakeStream(True)), "x")

    def test_mentor_color_overrides_no_color(self):
        with mock.patch.dict(os.environ, {"NO_COLOR": "1", "MENTOR_COLOR": "1"}, clear=True):
            self.assertTrue(ui.color_enabled(FakeStream(False)))
        with mock.patch.dict(os.environ, {"MENTOR_COLOR": "0"}, clear=True):
            self.assertFalse(ui.color_enabled(FakeStream(True)))

    def test_palette_uses_ansi16_styles(self):
        self.assertEqual(ui.STYLES["heading"], "\033[1;35m")
        self.assertEqual(ui.STYLES["bold"], "\033[1m")
        self.assertEqual(ui.STYLES["italic"], "\033[3m")
        self.assertEqual(ui.STYLES["code"], "\033[1;33m")
        self.assertEqual(ui.STYLES["codeblock"], "\033[32m")
        self.assertEqual(ui.STYLES["mentor"], "\033[1;36m")
        self.assertEqual(ui.STYLES["shell"], "\033[90m")
        self.assertEqual(ui.STYLES["warning"], "\033[1;31m")
        self.assertEqual(ui.STYLES["info"], "\033[1;36m")
        self.assertEqual(ui.STYLES["prompt"], "\033[1;32m")
        self.assertEqual(ui.STYLES["dim"], "\033[2m")
        self.assertNotIn("teacher", ui.STYLES)


if __name__ == "__main__":
    unittest.main()
