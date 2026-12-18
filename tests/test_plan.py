import unittest

from linux_mentor import plan


class PlanTest(unittest.TestCase):
    def test_seven_modules_39_lessons_unique_ids(self):
        ls = plan.lessons()
        self.assertEqual([l.module for l in ls if l.id.endswith(".1")], [
            "1. Pliki i terminal", "2. Procesy i system", "3. Uprawnienia i użytkownicy",
            "4. Pakiety", "5. Sieć i ssh", "6. Skrypty powłoki", "7. Git i GitHub"])
        self.assertEqual(len(ls), 39)
        self.assertEqual(len({l.id for l in ls}), 39)
        self.assertTrue(all(l.title and l.scope for l in ls))

    def test_render_plan_lists_every_lesson(self):
        text = plan.render_plan_markdown()
        self.assertIn("## Plan lekcji", text)
        for lesson in plan.lessons():
            self.assertIn(f"{lesson.id} {lesson.title}", text)
