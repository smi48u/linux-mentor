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

    def test_palette_uses_ansi16_styles(self):
        self.assertEqual(ui.STYLES["heading"], "\033[1;35m")
        self.assertEqual(ui.STYLES["code"], "\033[1;33m")
        self.assertEqual(ui.STYLES["codeblock"], "\033[32m")
        self.assertEqual(ui.STYLES["shell"], "\033[90m")
        self.assertEqual(ui.STYLES["warning"], "\033[1;31m")
        self.assertEqual(ui.STYLES["info"], "\033[1;36m")
        self.assertEqual(ui.STYLES["prompt"], "\033[1;32m")
        self.assertEqual(ui.STYLES["dim"], "\033[2m")

    def test_format_teacher_without_color_returns_text_unchanged(self):
        text = "## Tytuł\nUżyj `ls -la`.\n```sh\nls\n```\n"
        self.assertEqual(ui.format_teacher(text, force=False), text)

    def test_format_teacher_colors_heading_inline_code_and_code_block(self):
        text = "## Tytuł\nUżyj `ls -la`.\n```sh\nls -la\n```\n"
        out = ui.format_teacher(text, force=True)
        self.assertIn("\033[1;35m## Tytuł\033[0m", out)
        self.assertIn("\033[1;33m`ls -la`\033[0m", out)
        self.assertIn("\033[32mls -la\033[0m", out)
        self.assertIn("\033[2m```sh\033[0m", out)
        block = out.split("```sh", 1)[1].split("```", 1)[0]
        self.assertNotIn("\033[1;33m", block)

    def test_format_teacher_leaves_plain_prose_and_empty_text_unchanged(self):
        self.assertEqual(ui.format_teacher("", force=True), "")
        self.assertEqual(ui.format_teacher("Zwykły tekst.\n", force=True), "Zwykły tekst.\n")

    def test_format_teacher_handles_multiple_inline_spans_and_unclosed_fence(self):
        out = ui.format_teacher("Użyj `ls` i `pwd`.\n```\nbez końca", force=True)
        self.assertIn("\033[1;33m`ls`\033[0m", out)
        self.assertIn("\033[1;33m`pwd`\033[0m", out)
        self.assertIn("\033[32mbez końca\033[0m", out)

    def test_format_teacher_preserves_crlf_and_missing_final_newline(self):
        self.assertEqual(ui.format_teacher("proza\r\n`x`", force=True),
                         "proza\r\n\033[1;33m`x`\033[0m")

    def test_format_teacher_styles_heading_with_inline_code(self):
        self.assertEqual(ui.format_teacher("# `ls`", force=True),
                         "\033[1;35m# `ls`\033[0m")

    def test_format_teacher_handles_tilde_fence_and_blank_lines(self):
        out = ui.format_teacher("~~~\nls\n~~~\n\n`x`", force=True)
        self.assertIn("\033[2m~~~\033[0m", out)
        self.assertIn("\033[32mls\033[0m", out)
        self.assertIn("\n\n", out)
        self.assertIn("\033[1;33m`x`\033[0m", out)


if __name__ == "__main__":
    unittest.main()
