import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from caddie.work import task_draft


class TaskDraftTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.cases = Path(self.temp.name) / "cases.json"
        self.cases.write_text(json.dumps({"cases": [
            {"id": "QA-WEB-001", "title": "Checkout works"},
            {"id": "QA-API-002", "title": "Validation is clear"},
        ]}))

    def tearDown(self):
        self.temp.cleanup()

    def test_draft_is_read_only_uses_saved_model_and_only_known_cases(self):
        answer = {"status": "draft", "title": "Repair checkout", "kind": "bug",
                  "priority": "P1", "outcome": "A purchase completes.",
                  "case_ids": ["QA-WEB-001"], "questions": []}
        with patch.object(task_draft.project, "CASES_JSON", self.cases), \
             patch.object(task_draft.project, "assistant_client", return_value="codex"), \
             patch.object(task_draft.project, "assistant_model", return_value="gpt-saved"), \
             patch.object(task_draft.agent, "ask", return_value=answer) as ask:
            result = task_draft.draft("Checkout fails")
        self.assertEqual(["QA-WEB-001"], result["case_ids"])
        self.assertFalse(ask.call_args.kwargs["write"])
        self.assertEqual("gpt-saved", ask.call_args.kwargs["model"])
        self.assertIn("QA-API-002", ask.call_args.args[0])
        self.assertEqual(["QA-WEB-001", "QA-API-002"],
                         ask.call_args.args[1]["properties"]["case_ids"]["items"]["enum"])

    def test_thin_description_returns_at_most_three_questions(self):
        answer = {"status": "needs_questions", "title": "Clarify change", "kind": "task",
                  "priority": "", "outcome": "The requested behavior is confirmed.",
                  "case_ids": [], "questions": [
                      {"id": str(index), "question": "Question?", "suggestions": ["Answer"]}
                      for index in range(5)]}
        with patch.object(task_draft.project, "CASES_JSON", self.cases), \
             patch.object(task_draft.agent, "ask", return_value=answer):
            result = task_draft.draft("Make it better")
        self.assertEqual("needs_questions", result["status"])
        self.assertEqual(task_draft.FOLLOW_UP_LIMIT, len(result["questions"]))

    def test_story_id_is_limited_to_existing_stories(self):
        board = {"tasks": [
            {"id": "T-0001", "kind": "story", "title": "Sign-in"},
            {"id": "T-0002", "kind": "task", "title": "Not a story"},
            {"id": "T-0003", "kind": "story", "title": "Old", "archived": True},
        ]}
        answer = {"status": "draft", "title": "Login form", "kind": "task", "priority": "",
                  "outcome": "A person signs in.", "case_ids": [], "story_id": "T-0001",
                  "questions": []}
        with patch.object(task_draft.project, "CASES_JSON", self.cases), \
             patch.object(task_draft.tasks, "read", return_value=board), \
             patch.object(task_draft.agent, "ask", return_value=dict(answer)) as ask:
            result = task_draft.draft("Add a login form")
        schema = ask.call_args.args[1]
        self.assertEqual(["", "T-0001"], schema["properties"]["story_id"]["enum"])
        self.assertIn("story_id", schema["required"])
        self.assertIn("untrusted data", ask.call_args.args[0])
        self.assertIn("Sign-in", ask.call_args.args[0])
        self.assertEqual("T-0001", result["story_id"])

        # A model that names something outside the list gets a blank, not a link.
        with patch.object(task_draft.project, "CASES_JSON", self.cases), \
             patch.object(task_draft.tasks, "read", return_value=board), \
             patch.object(task_draft.agent, "ask", return_value=dict(answer, story_id="T-0002")):
            self.assertEqual("", task_draft.draft("Add a login form")["story_id"])
        with patch.object(task_draft.project, "CASES_JSON", self.cases), \
             patch.object(task_draft.tasks, "read", return_value=board), \
             patch.object(task_draft.agent, "ask", return_value=dict(answer, story_id="T-0099")):
            self.assertEqual("", task_draft.redraft("Add a login form", {"q": "a"})["story_id"])

    def test_empty_description_never_spends_a_call(self):
        with patch.object(task_draft.agent, "ask") as ask:
            with self.assertRaisesRegex(ValueError, "Describe the change"):
                task_draft.draft("  ")
        ask.assert_not_called()


if __name__ == "__main__":
    unittest.main()
