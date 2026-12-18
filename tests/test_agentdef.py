import unittest
from pathlib import Path

from linux_mentor import agentdef, plan

REPO = Path(__file__).resolve().parent.parent


class AgentDefTest(unittest.TestCase):
    def inputs(self):
        template = (REPO / "agent" / "linux-mentor.md").read_text(encoding="utf-8")
        instructions = (REPO / "nauczyciel" / "nauczyciel.md").read_text(encoding="utf-8")
        return template, instructions

    def render(self):
        template, instructions = self.inputs()
        return agentdef.render_agent(
            template, instructions, plan.render_plan_markdown(),
            "/home/x/Brain", "/home/x/linux-cwiczenia", "opencode-go/deepseek-v4.1-flash")

    def test_deny_rule_is_first_and_paths_and_plan_are_substituted(self):
        text = self.render()
        rules = [line.strip() for line in text.splitlines()
                 if line.strip().startswith("- {action:")]
        self.assertTrue(rules)
        self.assertIn("effect: deny", rules[0])
        self.assertTrue(any("effect: allow" in rule for rule in rules[1:]))
        self.assertTrue(all("effect: deny" not in rule for rule in rules[1:]))
        self.assertNotIn("{{", text)
        self.assertIn("/home/x/Brain", text)
        self.assertIn("/home/x/linux-cwiczenia", text)
        self.assertIn("model: opencode-go/deepseek-v4.1-flash", text)
        self.assertIn("## Plan lekcji", text)
        self.assertIn("7. Git i GitHub", text)

    def test_agent_definition_has_frontmatter_and_instruction_headings(self):
        text = self.render()
        self.assertTrue(text.startswith("---\n"))
        for heading in ("# Kim jesteś", "# Tryb korepetycje", "# Tryb doradca",
                        "# Zasady", "# Zapis w Brainie"):
            self.assertIn(heading, text)

    def test_teacher_instructions_have_headings_in_order(self):
        _, instructions = self.inputs()
        headings = ["# Kim jesteś", "# Tryb korepetycje", "# Tryb doradca",
                    "# Zasady", "# Zapis w Brainie"]
        positions = [instructions.index(h) for h in headings]
        self.assertEqual(positions, sorted(positions))

    def test_teacher_instructions_cover_saving_rules_and_modes(self):
        _, instructions = self.inputs()
        for expected in ("do zrobienia", "w trakcie", "zrobione", "do powtórki",
                         "Następna lekcja", "type: note", "area: linux",
                         "source: linux-mentor", "## Zadania", "doradca-szybko",
                         "szybko", "| Moduł | Lekcja | Status | Data |",
                         "Arch", "Debian", "Ubuntu", "serwer", "!"):
            self.assertIn(expected, instructions)

    def test_unknown_placeholder_raises(self):
        with self.assertRaises(ValueError):
            agentdef.render_agent("{{NIEZNANE}}", "", "", "/b", "/c", "m")


if __name__ == "__main__":
    unittest.main()
