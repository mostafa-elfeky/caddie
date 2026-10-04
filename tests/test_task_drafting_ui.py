from pathlib import Path
import unittest

from caddie import board
from caddie import WEB_DIR


HOME = (WEB_DIR / "home.html").read_text()
ASKER = (WEB_DIR / "question-asker.js").read_text()


def board_page(assistant):
    catalogue = {"cases": []}
    run = {"id": "current", "title": "Current", "created": "", "results": {}}
    runs = [{"id": "current", "title": "Current", "created": "", "verdicts": 0}]
    report = {"ok": True, "counts": {"cases": 0}, "problems": []}
    return board.page(catalogue, run, runs, report, "tasks", "/repo", "Local", assistant)


class QuestionAskerContractTest(unittest.TestCase):
    def test_setup_and_task_followups_use_the_same_component(self):
        page = board_page({"available": True, "authenticated": True, "label": "Codex"})
        self.assertIn("new ConsoleQuestionAsker", HOME)
        self.assertIn("new ConsoleQuestionAsker", page)
        self.assertIn('<script src="/question-asker.js"></script>', HOME)
        self.assertIn('<script src="/question-asker.js"></script>', page)
        self.assertEqual(1, ASKER.count("class QuestionAsker"))

    def test_component_preserves_external_answers_and_recounts_questions(self):
        self.assertIn("this.answers = options.answers", ASKER)
        self.assertIn("this.getQuestions(this.answers)", ASKER)
        self.assertIn("Question ${this.index + 1} of ${questions.length}", ASKER)
        self.assertIn("I don\\u2019t know yet", ASKER)
        self.assertIn("data-asker-action=\"back\"", ASKER)
        self.assertIn("data-asker-text", ASKER)

    def test_setup_adapts_conflicting_writes_after_shared_data(self):
        self.assertIn("architectureDraft.shared_data === 'no'", HOME)
        self.assertIn("question.id === 'conflicting_writes'", HOME)
        self.assertNotIn("Step ${architectureStep + 1}", HOME)


class TaskDraftingPageTest(unittest.TestCase):
    def test_ready_assistant_exposes_review_before_save_flow(self):
        page = board_page({"available": True, "authenticated": True, "label": "Codex"})
        self.assertIn("Describe it and let your assistant fill this in", page)
        self.assertIn('purpose: "task_draft"', page)
        self.assertIn('id="t-outcome"', page)
        self.assertIn('id="t-cases"', page)
        self.assertIn('document.querySelector("#add .dtitle").textContent = "Review task"', page)
        self.assertLess(page.index('await taskApi("/api/tasks"'), page.index('addDialog().close();', page.index('await taskApi("/api/tasks"')))

    def test_unavailable_assistant_is_visibly_disabled_and_links_to_settings(self):
        page = board_page({"available": False, "authenticated": False, "label": "Codex"})
        self.assertIn('id="task-assist-toggle" disabled', page)
        self.assertIn("Your configured assistant is not installed.", page)
        self.assertIn('<a href="/settings">Settings</a>', page)

    def test_followups_are_bounded_skippable_and_cancellable(self):
        page = board_page({"available": True, "authenticated": True, "label": "Codex"})
        self.assertIn('skipLabel: "Continue to form"', page)
        self.assertIn('id="task-draft-cancel"', page)
        self.assertIn('"/api/agent/cancel"', page)

    def test_followup_redraft_is_explicitly_billed_and_todo_is_default(self):
        page = board_page({"available": True, "authenticated": True, "label": "Codex"})
        self.assertIn("Redraft with my answers · uses your assistant subscription", page)
        self.assertIn('purpose:"task_redraft"', page)
        self.assertLess(page.index('<option value="todo">To do</option>'),
                        page.index('<option value="backlog">Backlog</option>'))


if __name__ == "__main__":
    unittest.main()
