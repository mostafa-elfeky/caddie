"""Caddie's own confirmation dialog replaces every native confirm popup.

These are static source checks plus the packaging and serving wiring; the
behaviour in a browser (focus, Escape, backdrop, 390px) is recorded in
.console/references/ui.md. The suite does not drive a browser."""
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

from caddie.work import board
from caddie.reference import public_package
from caddie import PACKAGE_DIR
from caddie.serving import web_assets

DIALOG_JS = web_assets.ASSETS['/confirm-dialog.js'].read_text()
DIALOG_CSS = web_assets.ASSETS['/confirm-dialog.css'].read_text()
HOME = web_assets.PAGES['home'].read_text()
SCRIPTS = web_assets.PAGES['scripts'].read_text()
SETTINGS = web_assets.PAGES['settings'].read_text()
NOTES = web_assets.PAGES['notes'].read_text()
SERVE = (PACKAGE_DIR / 'serving' / 'serve.py').read_text()
NATIVE_POPUP = re.compile(r'(?<![\w$.])(?:window\.)?(?:confirm|alert|prompt)\s*\(|window\.(?:confirm|alert|prompt)\b')


def tasks_page():
    catalogue = {'cases': []}
    run = {'id': 'current', 'title': 'Current', 'created': '', 'results': {}}
    runs = [{'id': 'current', 'title': 'Current', 'created': '', 'verdicts': 0}]
    report = {'ok': True, 'counts': {'cases': 0}, 'problems': []}
    return board.page(catalogue, run, runs, report, 'tasks', '/repo', 'Local',
                      {'available': False, 'authenticated': False, 'label': 'x'})


class NoNativeConfirmTest(unittest.TestCase):
    def test_no_page_or_script_calls_a_native_popup(self):
        sources = {path.name: path.read_text() for path in web_assets.files() if path.suffix in ('.html', '.js')}
        sources['board.py'] = (PACKAGE_DIR / 'work' / 'board.py').read_text()
        sources['board page'] = tasks_page()
        self.assertIn('home.html', sources)
        offenders = {name: NATIVE_POPUP.findall(text) for name, text in sources.items() if NATIVE_POPUP.search(text)}
        self.assertEqual({}, offenders)

    def test_the_dialog_itself_never_parses_markup(self):
        for forbidden in ('innerHTML', 'outerHTML', 'insertAdjacentHTML', 'document.write', 'eval('):
            self.assertNotIn(forbidden, DIALOG_JS)
        self.assertIn('textContent', DIALOG_JS)


class SharedAssetsTest(unittest.TestCase):
    def test_every_page_links_the_shared_dialog_once(self):
        pages = {'home': HOME, 'run': SCRIPTS, 'settings': SETTINGS, 'notes': NOTES, 'tasks': tasks_page()}
        for name, page in pages.items():
            self.assertEqual(1, page.count('<script src="/confirm-dialog.js"></script>'), name)
            self.assertEqual(1, page.count('<link rel="stylesheet" href="/confirm-dialog.css">'), name)

    def test_server_serves_both_files_and_they_exist(self):
        self.assertLessEqual({'/confirm-dialog.js', '/confirm-dialog.css'}, web_assets.WORKER_ASSETS)
        self.assertTrue(web_assets.ASSETS['/confirm-dialog.js'].is_file())
        self.assertTrue(web_assets.ASSETS['/confirm-dialog.css'].is_file())

    def test_the_built_package_contains_the_dialog_files(self):
        with tempfile.TemporaryDirectory() as directory:
            archive_path = Path(directory) / 'console.zip'
            public_package.build(archive_path)
            with zipfile.ZipFile(archive_path) as archive:
                names = set(archive.namelist())
        self.assertIn('caddie/src/caddie/web/components/confirm-dialog/confirm-dialog.js', names)
        self.assertIn('caddie/src/caddie/web/components/confirm-dialog/confirm-dialog.css', names)


class DialogContractTest(unittest.TestCase):
    def test_promise_api_resolves_true_only_from_the_primary_button(self):
        self.assertIn('window.CaddieConfirm = Object.freeze({', DIALOG_JS)
        self.assertIn("ask: function (options) { return enqueue('ask', options); }", DIALOG_JS)
        self.assertEqual(1, DIALOG_JS.count("finish(kind === 'ask' ? true : undefined)"))
        self.assertEqual(1, DIALOG_JS.count('finish(value)'))
        self.assertIn("primary.addEventListener('click', function () {", DIALOG_JS)
        self.assertIn("window.CaddieConfirm = Object.freeze({", DIALOG_JS)
        # Escape, the backdrop, Cancel, a stray close and a browser without <dialog> all decline.
        self.assertIn("root.addEventListener('cancel', function (event) { event.preventDefault(); finish(cancelValue); })", DIALOG_JS)
        self.assertIn("root.addEventListener('close'", DIALOG_JS)
        self.assertIn('if (!guarded()) finish(cancelValue);', DIALOG_JS)
        self.assertIn("typeof HTMLDialogElement !== 'function'", DIALOG_JS)

    def test_accessibility_and_focus(self):
        self.assertIn("tone === 'default' ? 'dialog' : 'alertdialog'", DIALOG_JS)
        self.assertIn("'aria-labelledby'", DIALOG_JS)
        self.assertIn("'aria-describedby'", DIALOG_JS)
        self.assertIn('showModal()', DIALOG_JS)
        self.assertIn("options.focus ? options.focus === 'confirm' : tone === 'default'", DIALOG_JS)
        self.assertIn("event.key !== 'Tab'", DIALOG_JS)
        self.assertIn('restoreFocus(opener, options.returnFocus)', DIALOG_JS)
        self.assertIn('document.activeElement', DIALOG_JS)

    def test_held_keys_and_early_clicks_never_confirm(self):
        # A key held from the press that opened the dialog repeats into it.
        self.assertIn('event.repeat && isActivationKey(event)', DIALOG_JS)
        self.assertIn('event.preventDefault(); return; }', DIALOG_JS)
        # The primary ignores clicks for GUARD_MS after opening, and the page
        # underneath ignores the tail of a double-click after closing.
        self.assertIn('var GUARD_MS = 300;', DIALOG_JS)
        self.assertIn('function guarded() { return Date.now() - openedAt < GUARD_MS; }', DIALOG_JS)
        self.assertIn('if (guarded()) return;', DIALOG_JS)
        self.assertIn('var openedAt = Infinity;', DIALOG_JS)
        self.assertLess(DIALOG_JS.index('root.showModal()'), DIALOG_JS.index('openedAt = Date.now();'))
        self.assertIn('shieldGesture();', DIALOG_JS)
        self.assertIn("'dblclick'", DIALOG_JS)

    def test_dialog_resets_page_button_styles(self):
        self.assertIn('text-transform:none;letter-spacing:normal', DIALOG_CSS)
        self.assertGreaterEqual(DIALOG_CSS.count('text-transform:none'), 2)

    def test_tasks_detail_form_buttons_never_submit_the_card_form(self):
        source = (PACKAGE_DIR / 'work' / 'board.py').read_text()
        region = source[source.index('function shotFigure'):source.index('function growNotes')]
        buttons = re.findall(r'<button\b[^>]*>', region)
        self.assertGreaterEqual(len(buttons), 5)
        # Only the Save button is a submit; the screenshot remove button once had no type.
        self.assertEqual(['<button class="go" type="submit">'], [b for b in buttons if 'type="button"' not in b])

    def test_backdrop_dismissal_obeys_the_opening_guard(self):
        # A double-click on the trigger must not dismiss the dialog it opened.
        click = DIALOG_JS[DIALOG_JS.index("root.addEventListener('click'"):DIALOG_JS.index('if (cancel) cancel.addEventListener')]
        self.assertIn('event.target === root && pressedOnBackdrop', click)
        self.assertIn('if (!guarded()) finish(cancelValue);', click)
        self.assertIn('else focusFirst();', click)

    def test_a_held_key_cannot_reopen_the_trigger_after_close(self):
        shield = DIALOG_JS[DIALOG_JS.index('function shieldGesture'):DIALOG_JS.index('function text(')]
        self.assertIn("window.addEventListener('keydown', keydown, true)", shield)
        self.assertIn("window.addEventListener('keyup', keyup, true)", shield)
        self.assertIn('if (!event.repeat || !isActivationKey(event)) return;', shield)
        self.assertIn('event.stopImmediatePropagation()', shield)
        self.assertIn('function keyup(event) { if (isActivationKey(event)) end(); }', shield)

    def test_prompt_variant_contract(self):
        self.assertIn('prompt: function (options) { return enqueue(\'prompt\', options); }', DIALOG_JS)
        self.assertIn('notify: function (options) { return enqueue(\'notify\', options); }', DIALOG_JS)
        self.assertIn('label.htmlFor = input.id', DIALOG_JS)
        self.assertIn('input.focus(); input.select(); return;', DIALOG_JS)
        self.assertIn("event.key === 'Enter' && event.target === input && !event.isComposing", DIALOG_JS)
        self.assertIn('options.validate(value)', DIALOG_JS)
        self.assertIn("input.setAttribute('aria-invalid', 'true')", DIALOG_JS)
        self.assertIn("kind === 'prompt' ? null", DIALOG_JS)
        # The field is built from text only; the typed value is trimmed before it is returned.
        self.assertIn('input.value = text(options.value)', DIALOG_JS)
        self.assertIn('input.value.trim()', DIALOG_JS)
        for rule in ('.caddie-confirm .cc-input', '.caddie-confirm .cc-label', '.caddie-confirm .cc-error'):
            self.assertIn(rule, DIALOG_CSS)

    def test_one_dialog_at_a_time(self):
        self.assertIn('queue.then(function () { return show(kind, settings, opener); })', DIALOG_JS)

    def test_style_handles_tones_motion_and_narrow_screens(self):
        for rule in ('[data-tone="caution"]', '[data-tone="danger"]', 'prefers-reduced-motion:no-preference',
                     'prefers-reduced-motion:reduce', 'max-width:440px', 'overflow-wrap:anywhere',
                     'min-height:32px', 'transition:border-color 150ms'):
            self.assertIn(rule, DIALOG_CSS)
        self.assertIn('white-space:pre-wrap', DIALOG_CSS)
        self.assertIn('max-width:calc(100vw - 32px)', DIALOG_CSS)


class CallSiteTest(unittest.TestCase):
    def run_script(self):
        return SCRIPTS[SCRIPTS.index('async function runScript'):SCRIPTS.index('async function stopRun')]

    def test_run_approval_is_requested_from_the_server_only_after_the_dialog_agrees(self):
        body = self.run_script()
        ask = body.index('CaddieConfirm.ask(')
        declined = body.index('if (!agreed) return;')
        approve = body.index('/api/v1/project/action.approve')
        self.assertLess(ask, declined)
        self.assertLess(declined, approve)
        self.assertEqual(1, body.count('/api/v1/project/action.approve'))
        self.assertLess(body.index('/api/v1/project/action?script='), ask)
        self.assertLess(approve, body.index('/api/scripts/run'))

    def test_run_dialog_shows_name_environment_effects_and_command(self):
        body = self.run_script()
        for text in ('title: `Run "${preview.name}"?`', 'tag: preview.environment', 'message: preview.side_effects',
                     'detail: resolvedCmd(script)', "confirmLabel: 'Run'",
                     "tone: careful ? 'caution' : 'default'", "focus: careful ? 'cancel' : 'confirm'",
                     "toLowerCase() !== 'local'"):
            self.assertIn(text, body)

    def test_topology_warnings_ask_after_cancelling_the_click_then_open_the_link(self):
        helper = HOME[HOME.index('async function openAfterWarning'):HOME.index('function showTopologyTooltip')]
        self.assertIn("confirmLabel: 'Open anyway'", helper)
        self.assertIn("tone: 'caution'", helper)
        self.assertIn("focus: 'cancel'", helper)
        self.assertIn("window.open(address, '_blank', 'noopener,noreferrer')", helper)
        handler = HOME[HOME.index('function askBeforeWarnedLink'):HOME.index("addEventListener('auxclick', askBeforeWarnedLink)")]
        self.assertLess(handler.index('event.preventDefault()'), handler.index('openAfterWarning('))
        self.assertIn("event.button !== 1", handler)

    def test_tasks_errors_use_the_page_not_a_popup_and_the_run_name_uses_the_prompt_dialog(self):
        source = (PACKAGE_DIR / 'work' / 'board.py').read_text()
        # One definition, eleven former alert sites, the story link/unlink helper,
        # the note link/unlink helper and the ?card= link to a card that is gone.
        self.assertEqual(15, source.count('boardNotice('))
        self.assertIn('CaddieConfirm.prompt({', source)
        self.assertIn('title: "Name this run"', source)
        self.assertIn('validate: value => value ? "" : "Give the run a name."', source)
        self.assertIn('document.querySelector("dialog:modal")', source)
        self.assertIn('CaddieConfirm.notify({', source)
        self.assertIn('textContent = reason ? summary', source)

    def test_task_screenshots_are_addressed_inside_the_project_from_the_start(self):
        source = (PACKAGE_DIR / 'work' / 'board.py').read_text()
        figure = source[source.index('function shotFigure'):source.index('function detailHtml')]
        self.assertIn('window.caddieURL ? window.caddieURL(shot.url) : shot.url', figure)
        self.assertNotIn('esc(shot.url)', figure)
        routing = web_assets.INLINE_ROUTING.read_text()
        self.assertIn('window.caddieURL = scoped', routing)

    def test_failed_suggestion_add_returns_focus_to_the_plus_button(self):
        add = SCRIPTS[SCRIPTS.index('async function addSuggestion'):SCRIPTS.index('async function changeSuggestion')]
        failure = add[add.index("button.innerHTML = ConsoleIcons.icon('plus');"):add.index('registryIds = null;')]
        self.assertIn('button.focus();', failure)
        self.assertLess(failure.index('button.focus();'), failure.index("toast(err.message || 'Could not add it.')"))

    def test_settings_refresh_asks_before_discarding_and_declines_with_false(self):
        refresh = SETTINGS[SETTINGS.index('async function refreshSettings'):SETTINGS.index('const refreshSettingsNow')]
        self.assertIn('hasPendingSettings()&&!await CaddieConfirm.ask(', refresh)
        self.assertIn("confirmLabel:'Discard changes'", refresh)
        self.assertIn("tone:'danger'", refresh)
        self.assertIn("focus:'cancel'", refresh)
        self.assertIn('return false', refresh)

    def test_refresh_control_gives_focus_back_when_its_handler_asked_a_question(self):
        nav_source = (PACKAGE_DIR / 'serving' / 'nav.py').read_text()
        self.assertIn('var hadFocus = document.activeElement === button;', nav_source)
        self.assertIn('button.focus({preventScroll: true})', nav_source)
        # The dialog retries a trigger that is disabled while its handler waits.
        self.assertIn('target.disabled && (attempt || 0) < 10', DIALOG_JS)


if __name__ == '__main__':
    unittest.main()
