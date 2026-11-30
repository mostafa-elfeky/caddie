from pathlib import Path
import unittest

from caddie.work import board
from caddie.serving import web_assets


HOME = web_assets.PAGES["home"].read_text()
ASKER = web_assets.ASSETS["/question-asker.js"].read_text()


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

    def test_the_draft_fills_the_story_selector_with_a_story_still_on_the_board(self):
        page = board_page({"available": True, "authenticated": True, "label": "Codex"})
        self.assertIn('<select id="t-story"', page)
        self.assertIn('<option value="story">Story</option>', page)
        fill = page[page.index("function fillTaskDraft"):page.index("function showTaskFollowups")]
        self.assertIn('fillStorySelect(document.getElementById("t-story"), storyById(taskDraftResult.story_id || "")', fill)
        self.assertIn("applyComposeKind();", fill)
        # The new card carries the picked story, or a story's criteria, never both.
        submit = page[page.index('if (form.id === "compose")'):page.index('if (form.id !== "dform"')]
        self.assertIn('{story: document.getElementById("t-story").value}', submit)
        self.assertIn("acceptance: document.getElementById(\"t-accept\").value.split", submit)


class StoryBoardPageTest(unittest.TestCase):
    def setUp(self):
        self.page = board_page({"available": True, "authenticated": True, "label": "Codex"})

    def test_story_cards_show_progress_and_linked_cards_name_their_story(self):
        page = self.page
        self.assertIn('story: "Story"', page)
        self.assertIn('return p.total ? p.done + " of " + p.total + " done" : "No cards yet";', page)
        card = page[page.index("function taskCard"):page.index("/* ---- the detail dialog")]
        self.assertIn("storyProgressInner(storyProgress(t.id))", card)
        self.assertIn('class="storyref" data-story="', card)
        # The story's title is written as text after the markup is in place.
        refs = page[page.index("function fillStoryRefs"):page.index("/* ---- what the task board says")]
        self.assertIn("document.createTextNode(story ? story.title", refs)
        self.assertNotIn("innerHTML", refs)

    def test_one_story_filter_shows_the_story_and_its_cards(self):
        page = self.page
        self.assertIn('<select id="task-story" aria-label="Show one story and its cards">', page)
        self.assertIn('owner: "all", story: "all",', page)
        self.assertIn('t.id !== tstate.story && (t.story || "") !== tstate.story) return false;', page)
        self.assertIn('tstate.story = ev.target.value || "all";', page)

    def test_story_detail_lists_cards_and_edits_acceptance_as_text(self):
        page = self.page
        self.assertIn('id="d-story" name="story"', page)
        self.assertIn('id="d-accept-add"', page)
        self.assertIn('id="d-story-link"', page)
        self.assertIn("const MAX_ACCEPTANCE = 20, MAX_ACCEPTANCE_CHARS = 300;", page)
        cards = page[page.index("function fillStoryCards"):page.index("async function setCardStory")]
        self.assertIn("title.textContent = c.title;", cards)
        self.assertIn("opt.textContent = c.id", cards)
        self.assertNotIn("esc(", cards)
        save = page[page.index('if (form.id !== "dform"'):]
        self.assertIn('{story: "", acceptance: acceptValues()} : {story: data.get("story") || ""}', save)

    def test_long_titles_in_story_pickers_cannot_widen_the_dialogs(self):
        page = self.page
        # A <select> is as wide as its longest option; on a phone the dialog's one
        # column must not grow to it, and the add form's selects must shrink.
        self.assertIn("@media (max-width:760px){.dbody{grid-template-columns:minmax(0,1fr)}}", page)
        self.assertNotIn("{.dbody{grid-template-columns:1fr}}", page)
        self.assertIn("#compose select{min-width:0;max-width:100%}", page)
        self.assertIn(".dfield .slink select{flex:1 1 200px;min-width:0;max-width:100%;width:auto}", page)
        self.assertIn(".storyref{display:block;width:0;min-width:100%;", page)

    def test_deleting_a_story_says_its_cards_stay(self):
        page = self.page
        self.assertIn('" on the board without a story."', page)
        self.assertIn('tone: "danger", focus: "cancel"', page)
        # Leaving unsaved edits for another card asks through the Caddie dialog.
        self.assertIn("async function leaveDetailEdits()", page)


if __name__ == "__main__":
    unittest.main()
