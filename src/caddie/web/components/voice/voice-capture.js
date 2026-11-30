// Voice capture: a button fixed bottom-right on every project page.
//
// Click it and speak: your words appear as you say them. Press Next and
// Caddie sorts them into tasks, bugs, stories, notes, QA test scenarios or
// Run-page scripts, shows them for review, and creates the ones you keep with
// one click. Nothing is written before that review. Typing always works.
//
//   Space             start or stop listening, when focus is not in a field or
//                     on a control Space presses (Settings, Voice can turn it off)
//   Space Space       start over: clear the text, drop any work, listen afresh
//   Ctrl+Shift+Space  start or stop listening (Control on a Mac too), anywhere
//   Esc               cancel the listening, the transcription or the sorting;
//                     at rest it closes the panel
//
// Speech engines, chosen per viewer in Settings, Voice (kept in this browser):
//   live      the browser's own speech recognition (SpeechRecognition), words
//             shown while you speak. On-device where the browser offers it
//             (processLocally); otherwise the browser's speech service hears
//             the audio, said once. Where it is missing or its service fails,
//             Whisper in this browser takes over.
//   browser   Whisper running in a Web Worker (voice-worker.js). Audio stays on
//             this device; words appear after you stop. The model downloads
//             once and stays in the cache.
//
// Polish after speaking (on by default, for live words): when listening stops,
// Whisper in this browser hears the same in-memory recording again and its
// text replaces that session's live words. Whisper Turbo where WebGPU runs,
// Whisper Small elsewhere; the download size is shown and agreed to first.
//   endpoint  an OpenAI-compatible /v1/audio/transcriptions endpoint the
//             project configured, reached through this console so its key
//             (CADDIE_STT_API_KEY) never reaches the page.
//   off       typing only.
//
// Every project or assistant derived string is set with textContent.
(function () {
  'use strict';
  if (window.CaddieVoice) return;

  var script = document.currentScript;
  var PAGE = (script && script.getAttribute('data-page')) || '';
  var SHORTCUT = 'Ctrl+Shift+Space';
  var KEYS = {engine: 'caddie.voice.engine', model: 'caddie.voice.model', ack: 'caddie.voice.endpoint-ack',
    lang: 'caddie.voice.lang', liveAck: 'caddie.voice.live-ack', liveBroken: 'caddie.voice.live-broken',
    polish: 'caddie.voice.polish', polishModel: 'caddie.voice.polish-model', space: 'caddie.voice.space',
    autoNext: 'caddie.voice.autonext', endWords: 'caddie.voice.endwords'};
  var ENGINES = {live: 1, browser: 1, endpoint: 1, off: 1};
  var MODELS = {base: 1, small: 1};
  var POLISH_MODELS = {turbo: 1, small: 1, base: 1};
  var LANG = /^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{1,8}){0,3}$/;
  var LIMIT_MS = 120000, SILENCE_MS = 2200, LIVE_SILENCE_MS = 4000, QUIET_MS = 10000, RATE = 16000;
  // Live words are given up for Whisper when the recognizer has not started
  // listening AUDIOSTART_MS after the microphone opened, or has sent no words
  // NO_WORDS_MS after the microphone heard SPEECH_MS of speech-level sound.
  var AUDIOSTART_MS = 3000, NO_WORDS_MS = 2500, SPEECH_MS = 400;
  var AUDIO_LIMIT = 1400000;
  // A second Space this soon after the first starts over.
  var DOUBLE_MS = 400;
  var TYPES = [
    ['task', 'Task'], ['bug', 'Bug'], ['story', 'Story'], ['note', 'Note'],
    ['test_scenario', 'Test scenario'], ['script', 'Run-page script'],
  ];
  var TYPE_NAMES = {action: 'Change'};
  TYPES.forEach(function (pair) { TYPE_NAMES[pair[0]] = pair[1]; });
  // Suggested changes to what already exists (Revision 4). The server checks
  // each again and applies it; nothing here deletes or runs anything.
  var OPS = {'card.move': 'Move card', 'card.update': 'Update card', 'note.link': 'Link note', 'open': 'Open', 'script.open': 'Show script'};
  var LAST_OPS = {'open': 1, 'script.open': 1};
  var COLUMNS = [['backlog', 'Backlog'], ['todo', 'To do'], ['doing', 'In progress'], ['testing', 'In testing'],
    ['review', 'Needs your review'], ['done', 'Done']];
  var PRIORITY_OPTIONS = [['', 'Not set'], ['P0', 'P0 · emergency'], ['P1', 'P1 · important'], ['P2', 'P2 · normal'], ['P3', 'P3 · low']];
  var DONE_KEY = 'caddie.voice.done';
  // Hands-free end of speech (Revision 5): Next is pressed for you after this
  // long with no new words, or END_WORD_MS after an end word (removed first);
  // a note word at the end saves a note instead. The last COUNT_MS show a
  // countdown that talking, Space or Esc cancels. The preview still waits.
  var AUTO_CHOICES = {off: 0, '3': 3000, '5': 5000, '8': 8000};
  var AUTO_DEFAULT = '5';
  var END_WORDS = 'done, next, send, over, \u062e\u0644\u0627\u0635, \u062a\u0645\u0627\u0645, \u064a\u0644\u0627';
  // Only explicit phrases: a sentence that just ends in "note" is not one.
  var NOTE_PHRASES = ['save as a note', 'as a note', 'save note', '\u0645\u0644\u0627\u062d\u0638\u0629', '\u0643\u0645\u0644\u0627\u062d\u0638\u0629'];
  var END_WORD_MS = 2000, COUNT_MS = 1500, END_WORDS_LIMIT = 300;
  var MIC = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><rect x="9" y="3" width="6" height="11" rx="3"/>' +
    '<path d="M5 11a7 7 0 0 0 14 0M12 18v3M8 21h8"/></svg>';
  var STOP = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>';
  var PRIVACY = 'Live words use this browser’s speech service, which may send the audio to the browser’s maker. ' +
    'To keep audio on this computer, choose Whisper in Settings, Voice.';

  function url(path) { return typeof window.caddieURL === 'function' ? window.caddieURL(path) : path; }

  // --- per-viewer preferences ------------------------------------------------
  function read(key) { try { return window.localStorage.getItem(key); } catch (error) { return null; } }
  function write(key, value) { try { window.localStorage.setItem(key, value); } catch (error) { /* private window */ } }
  function forget(key) { try { window.localStorage.removeItem(key); } catch (error) { /* private window */ } }
  function prefs() {
    var engine = read(KEYS.engine), model = read(KEYS.model), lang = read(KEYS.lang), polishModel = read(KEYS.polishModel);
    return {engine: ENGINES[engine] ? engine : 'live', model: MODELS[model] ? model : 'base',
      lang: lang && LANG.test(lang) ? lang : '', polish: read(KEYS.polish) !== 'off',
      polishModel: POLISH_MODELS[polishModel] ? polishModel : 'turbo', space: read(KEYS.space) !== 'off',
      autoNext: autoChoice(read(KEYS.autoNext)), endWords: endWordsPref()};
  }
  function autoChoice(value) { return Object.prototype.hasOwnProperty.call(AUTO_CHOICES, value) ? value : AUTO_DEFAULT; }
  function endWordsPref() { var value = read(KEYS.endWords); return value === null ? END_WORDS : value; }
  function setPrefs(next) {
    next = next || {};
    if (ENGINES[next.engine]) write(KEYS.engine, next.engine);
    if (MODELS[next.model]) write(KEYS.model, next.model);
    if (POLISH_MODELS[next.polishModel]) write(KEYS.polishModel, next.polishModel);
    if (next.polish === true || next.polish === 'on') forget(KEYS.polish);
    else if (next.polish === false || next.polish === 'off') write(KEYS.polish, 'off');
    if (next.space === true || next.space === 'on') forget(KEYS.space);
    else if (next.space === false || next.space === 'off') write(KEYS.space, 'off');
    if (next.autoNext !== undefined && Object.prototype.hasOwnProperty.call(AUTO_CHOICES, String(next.autoNext))) {
      if (String(next.autoNext) === AUTO_DEFAULT) forget(KEYS.autoNext); else write(KEYS.autoNext, String(next.autoNext));
    }
    if (typeof next.endWords === 'string') {
      var ends = next.endWords.split(/[,\u060c\n]/).map(function (word) { return word.trim().replace(/\s+/g, ' '); })
        .filter(Boolean).join(', ').slice(0, END_WORDS_LIMIT);
      if (ends === END_WORDS) forget(KEYS.endWords); else write(KEYS.endWords, ends);
    }
    if (typeof next.lang === 'string') {
      var lang = next.lang.trim();
      if (!lang) forget(KEYS.lang); else if (LANG.test(lang)) write(KEYS.lang, lang);
      checkLocal();
    }
    if (next.engine) {
      liveBroken = '';
      try { window.sessionStorage.removeItem(KEYS.liveBroken); } catch (error) { /* private window */ }
    }
    updateFab();
    if (state === 'idle' && panel) show('idle');
    return prefs();
  }
  function acknowledged(endpoint) {
    try { return (JSON.parse(read(KEYS.ack) || '[]') || []).indexOf(endpoint) >= 0; } catch (error) { return false; }
  }
  function acknowledge(endpoint) {
    var list = [];
    try { list = JSON.parse(read(KEYS.ack) || '[]') || []; } catch (error) { list = []; }
    if (list.indexOf(endpoint) < 0) list.push(endpoint);
    write(KEYS.ack, JSON.stringify(list.slice(-10)));
  }

  // --- live recognition support ------------------------------------------------
  function Recognition() { return window.SpeechRecognition || window.webkitSpeechRecognition || null; }
  function language() { return prefs().lang || navigator.language || 'en-US'; }
  // Why live words failed on this page (kept for this tab in sessionStorage);
  // Whisper takes over until the engine is changed in Settings, Voice.
  var liveBroken = (function () { try { return window.sessionStorage.getItem(KEYS.liveBroken) || ''; } catch (error) { return ''; } })();
  var onDevice = {};       // language -> true when the browser recognises it on this device

  // Whether the browser can recognise this language without its online
  // service (Chrome's processLocally). Asked ahead, so the click starts at once.
  function checkLocal() {
    var SR = Recognition(), lang = language();
    if (!SR || typeof SR.available !== 'function' || lang in onDevice) return;
    onDevice[lang] = false;
    try {
      SR.available({langs: [lang], processLocally: true}).then(function (answer) {
        onDevice[lang] = answer === 'available';
      }, function () { /* not offered */ });
    } catch (error) { /* not offered */ }
  }

  // The engine that will actually run: live falls back to Whisper in this
  // browser where live recognition is missing or failed.
  function engine() {
    var chosen = prefs().engine;
    if (chosen === 'live') return Recognition() && !liveBroken ? 'live' : 'browser';
    return chosen;
  }

  // Why the microphone cannot be used here, or '' when it can.
  function micReason() {
    var now = engine();
    if (now === 'off') return 'Voice is off in Settings, Voice. Type instead.';
    if (!window.isSecureContext) return 'The microphone needs a secure page (https or localhost). Type instead.';
    if (now !== 'live' && (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia)) {
      return 'This browser does not offer a microphone to pages. Type instead.';
    }
    if (now === 'browser' && (typeof Worker === 'undefined' || typeof WebAssembly === 'undefined')) {
      return 'This browser cannot run the speech model. Type instead, or use a speech endpoint in Settings, Voice.';
    }
    if (now === 'endpoint' && typeof MediaRecorder === 'undefined') {
      return 'This browser cannot record audio for the speech endpoint. Type instead.';
    }
    return blocked;
  }
  var blocked = '';
  var BLOCKED = 'Microphone access is blocked for this page. Allow it in the browser’s site settings, or type instead.';

  // Where the browser says so up front, a blocked microphone is known before
  // the first click (so the panel opens ready for typing), and allowing it
  // later in the site settings brings listening back without a reload.
  function watchPermission() {
    try {
      if (!navigator.permissions || !navigator.permissions.query) return;
      navigator.permissions.query({name: 'microphone'}).then(function (status) {
        function apply() {
          if (status.state === 'denied') blocked = BLOCKED;
          else if (blocked === BLOCKED) blocked = '';
          if (state === 'idle') show('idle'); else updateFab();
        }
        apply();
        status.onchange = apply;
      }, function () { /* this browser does not report microphone permission */ });
    } catch (error) { /* same */ }
  }

  // --- the shared confirmation dialog, loaded where the page has none -------
  var confirmReady = null;
  function confirmDialog() {
    if (window.CaddieConfirm) return Promise.resolve(window.CaddieConfirm);
    if (!confirmReady) {
      confirmReady = new Promise(function (resolve) {
        var link = document.createElement('link');
        link.rel = 'stylesheet';
        link.href = url('/confirm-dialog.css');
        document.head.appendChild(link);
        var tag = document.createElement('script');
        tag.src = url('/confirm-dialog.js');
        tag.onload = function () { resolve(window.CaddieConfirm || null); };
        tag.onerror = function () { confirmReady = null; resolve(null); };
        document.head.appendChild(tag);
      });
    }
    return confirmReady;
  }

  // --- markup ------------------------------------------------------------------
  function h(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (name) {
      var value = attrs[name];
      if (value === false || value == null) return;
      if (name === 'text') node.textContent = value;
      else if (name === 'className') node.className = value;
      else node.setAttribute(name, value === true ? '' : value);
    });
    (children || []).forEach(function (child) { if (child) node.appendChild(child); });
    return node;
  }

  var root, fab, panel, statusLine, text, liveView, clock, progressBox, progressBar, progressText;
  var micButton, goButton, noteButton, compose, preview, itemsList, droppedList, previewNote, createButton, backButton;
  var sourceLine, offerBox, offerText, offerYes, offerNo;
  var toast, toastList;

  function build() {
    fab = h('button', {type: 'button', className: 'vc-fab', 'aria-pressed': 'false', 'aria-haspopup': 'dialog',
      'aria-controls': 'vc-panel', 'aria-keyshortcuts': 'Control+Shift+Space'});
    fab.innerHTML = MIC + '<span class="vc-ring" aria-hidden="true"></span>';
    root = h('div', {className: 'vc-root', id: 'voice-capture'}, [fab]);

    statusLine = h('p', {className: 'vc-status', role: 'status', 'aria-live': 'polite', id: 'vc-status'});
    text = h('textarea', {id: 'vc-text', rows: '4', maxlength: '6000', spellcheck: 'true', dir: 'auto',
      'aria-label': 'What to capture', 'aria-describedby': 'vc-source', placeholder: 'Press the mic and speak, or type here.'});
    // While listening the words show here: said words plain, the phrase still
    // being heard dimmed at the end. Screen readers get the text box after.
    liveView = h('div', {className: 'vc-live', id: 'vc-live', dir: 'auto', 'aria-hidden': 'true', hidden: true});
    progressBar = h('progress', {max: '100', 'aria-labelledby': 'vc-progress-text'});
    progressText = h('span', {id: 'vc-progress-text'});
    progressBox = h('div', {className: 'vc-progress', hidden: true}, [progressText, progressBar]);
    micButton = h('button', {type: 'button', className: 'vc-mic', 'aria-pressed': 'false', 'aria-keyshortcuts': 'Control+Shift+Space'});
    clock = h('span', {className: 'vc-clock', 'aria-hidden': 'true'});
    goButton = h('button', {type: 'button', className: 'vc-btn vc-primary', text: 'Next'});
    // Saves the words as they are, as one note: no assistant (Revision 4).
    noteButton = h('button', {type: 'button', className: 'vc-btn vc-save', text: 'Note',
      title: 'Save the text as a note now, without sorting it'});
    // Which engine wrote the words, in one small line under them.
    sourceLine = h('p', {className: 'vc-source', id: 'vc-source', hidden: true});
    // Asked once per model before its first download: the size, then yes or skip.
    offerText = h('p', {className: 'vc-offer-text', id: 'vc-offer-text'});
    offerYes = h('button', {type: 'button', className: 'vc-btn vc-primary', text: 'Download and polish'});
    offerNo = h('button', {type: 'button', className: 'vc-btn', text: 'Skip'});
    offerBox = h('div', {className: 'vc-offer', role: 'group', 'aria-labelledby': 'vc-offer-text', hidden: true},
      [offerText, h('div', {className: 'vc-offer-actions'}, [offerNo, offerYes])]);
    compose = h('div', {className: 'vc-compose'}, [
      h('div', {className: 'vc-box'}, [text, liveView]), sourceLine, offerBox, progressBox,
      h('div', {className: 'vc-bar'}, [micButton, clock, h('div', {className: 'vc-go'}, [noteButton, goButton])]),
    ]);

    previewNote = h('p', {className: 'vc-note'});
    droppedList = h('ul', {className: 'vc-dropped', 'aria-label': 'Left out', hidden: true});
    itemsList = h('ol', {className: 'vc-items'});
    backButton = h('button', {type: 'button', className: 'vc-btn', text: 'Back'});
    createButton = h('button', {type: 'button', className: 'vc-btn vc-primary'});
    preview = h('div', {className: 'vc-preview', hidden: true}, [previewNote, droppedList, itemsList,
      h('div', {className: 'vc-actions'}, [backButton, createButton])]);

    var close = h('button', {type: 'button', className: 'vc-close', 'aria-label': 'Close capture', title: 'Close (Esc)'});
    close.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M6 6l12 12M18 6 6 18"/></svg>';
    close.addEventListener('click', function () { requestClose(); });
    panel = h('dialog', {className: 'vc-panel', id: 'vc-panel', 'aria-labelledby': 'vc-title'}, [
      h('div', {className: 'vc-head'}, [h('h2', {id: 'vc-title', text: 'Capture'}), close]),
      statusLine, compose, preview,
    ]);

    toastList = h('ul', {className: 'vc-toast-list'});
    var toastClose = h('button', {type: 'button', className: 'vc-btn vc-toast-close', text: 'Dismiss'});
    toastClose.addEventListener('click', function () { toast.hidden = true; });
    toast = h('div', {className: 'vc-toast', role: 'status', 'aria-live': 'polite', hidden: true}, [
      h('strong', {className: 'vc-toast-title'}), toastList, toastClose]);

    document.body.appendChild(root);
    document.body.appendChild(panel);
    document.body.appendChild(toast);

    fab.addEventListener('click', function () { toggle(); });
    micButton.addEventListener('click', function () {
      if (listening()) stopListening(); else if (state === 'idle') startListening();
    });
    goButton.addEventListener('click', function () {
      if (state === 'transcribing' || state === 'understanding' || state === 'polishing') { cancelWork(); return; }
      if (listening()) { nextAfterStop = true; noteAfterStop = false; markAuto('next'); stopListening(); return; }
      understand();
    });
    noteButton.addEventListener('click', function () {
      if (listening()) { nextAfterStop = true; noteAfterStop = true; markAuto('note'); stopListening(); return; }
      if (state === 'idle') saveNote();
    });
    offerYes.addEventListener('click', function () { answerOffer(true); });
    offerNo.addEventListener('click', function () { answerOffer(false); });
    backButton.addEventListener('click', function () { show('idle'); say(''); text.focus(); });
    createButton.addEventListener('click', createItems);
    text.addEventListener('input', function () {
      if (!text.value.trim()) { sourceBefore = null; setSource(''); spoken = false; }
      if (state === 'idle') syncGo();
    });
    text.addEventListener('keydown', function (event) {
      if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) { event.preventDefault(); understand(); }
    });
    // A modal panel would close itself on Esc; the same rules apply instead.
    panel.addEventListener('cancel', function (event) { event.preventDefault(); });
    watchSurroundings();
    show('idle');
    watchPermission();
    checkLocal();
    pendingToast();
  }

  // --- state -------------------------------------------------------------------
  var state = 'idle';      // idle | recording | transcribing | polishing | understanding | preview | creating
  var testMode = false;
  var spoken = false;      // whether any of the current text came from speech (set when spoken words land in the box)
  var route = null;
  var message = '', tone = '';
  var nextAfterStop = false;
  var noteAfterStop = false;
  var savingNote = false;  // the Note button's request is on its way
  var lead = '';           // said before the next "Listening…" ("Started over.")
  // The engine line and text from before the current recording: a recording
  // that adds nothing (cancelled, quiet, failed) puts that line back, so the
  // line never names an engine for words it did not write.
  var sourceBefore = null;

  function takeLead() { var value = lead; lead = ''; return value; }

  // One line under the panel says what is happening; with nothing to say it
  // says why the microphone cannot be used, if so.
  function say(next, nextTone) {
    message = next || '';
    tone = nextTone || '';
    paintStatus();
  }
  function paintStatus() {
    if (!statusLine) return;
    var reason = state === 'idle' ? micReason() : '';
    var shown = message || reason;
    statusLine.textContent = shown;
    statusLine.className = 'vc-status' + (message ? (tone ? ' ' + tone : '') : (reason ? ' warn' : ''));
  }

  function listening() { return state === 'recording'; }

  function show(next) {
    state = next;
    if (next !== 'recording') dropCount(false);
    var busy = next === 'recording' || next === 'transcribing' || next === 'polishing' || next === 'understanding' || next === 'creating';
    var working = next === 'transcribing' || next === 'polishing' || next === 'understanding';
    compose.hidden = next === 'preview' || next === 'creating';
    preview.hidden = !(next === 'preview' || next === 'creating');
    var live = next === 'recording' && !!liveSession;
    liveView.hidden = !live;
    text.hidden = live;
    // Polishing stays quiet (the status line and a soft pulse); its bar shows
    // only while the model downloads or loads (see downloading()).
    progressBox.hidden = next !== 'transcribing';
    offerBox.hidden = !(next === 'polishing' && offerResolve);
    compose.classList.toggle('vc-polishing', next === 'polishing');
    text.readOnly = working || next === 'recording';
    createButton.disabled = next === 'creating';
    backButton.disabled = next === 'creating';
    panel.setAttribute('aria-busy', busy ? 'true' : 'false');
    var reason = micReason();
    micButton.hidden = !!reason || working;
    micButton.innerHTML = next === 'recording' ? STOP : MIC;
    micButton.classList.toggle('recording', next === 'recording');
    var label = (next === 'recording' ? 'Stop listening' : testMode ? 'Record a test' : 'Start listening') + ' (' + keysText(next === 'recording') + ')';
    micButton.setAttribute('aria-label', label);
    micButton.title = label;
    micButton.setAttribute('aria-pressed', next === 'recording' ? 'true' : 'false');
    clock.hidden = next !== 'recording';
    if (next !== 'recording') clock.textContent = '';
    goButton.hidden = (testMode && !working) || (next === 'polishing' && !!offerResolve);
    noteButton.hidden = testMode || working;
    goButton.textContent = next === 'polishing' ? 'Skip' : working ? 'Cancel' : 'Next';
    if (next === 'polishing') goButton.title = 'Keep the live words (Esc)'; else goButton.removeAttribute('title');
    goButton.classList.toggle('vc-primary', !working);
    if (next === 'idle' && sourceBefore && !sourceLine.textContent) {
      var before = sourceBefore;
      sourceBefore = null;
      if (text.value.trim() === before.text.trim()) setSource(before.source);
    }
    syncGo();
    paintStatus();
    updateFab();
  }

  function syncGo() {
    if (savingNote) { goButton.disabled = true; noteButton.disabled = true; return; }
    if (state === 'idle') goButton.disabled = !text.value.trim();
    else goButton.disabled = state === 'creating';
    // Note: whenever the box has text (while listening it stops first, then saves).
    noteButton.disabled = !(state === 'recording' || (state === 'idle' && text.value.trim()));
  }

  // The keys named in labels and aria-keyshortcuts: Space only while it is on
  // and the microphone can be used (otherwise Space does nothing).
  function spaceKeys() { return prefs().space && !micReason(); }
  // While listening the names say what Space does then: it stops.
  function keysText(stopping) {
    if (!spaceKeys()) return SHORTCUT;
    return stopping ? 'Space stops; Space twice starts over; or ' + SHORTCUT : 'Space or ' + SHORTCUT + '; Space twice starts over';
  }
  function keysAria() { return spaceKeys() ? 'Space Control+Shift+Space' : 'Control+Shift+Space'; }

  function updateFab() {
    if (!fab) return;
    var recording = state === 'recording';
    var reason = micReason();
    fab.setAttribute('aria-pressed', recording ? 'true' : 'false');
    fab.classList.toggle('recording', recording);
    fab.classList.toggle('typed', !!reason);
    var label = recording ? 'Stop listening (' + keysText(true) + ')'
      : reason ? 'Capture by typing (' + SHORTCUT + ')' : 'Capture by voice or typing (' + keysText() + ')';
    fab.setAttribute('aria-label', label);
    fab.setAttribute('aria-keyshortcuts', keysAria());
    fab.title = label;
    if (micButton) micButton.setAttribute('aria-keyshortcuts', keysAria());
  }

  function setLevel(value) {
    var level = Math.max(0, Math.min(1, value)).toFixed(3);
    fab.style.setProperty('--vc-level', level);
    micButton.style.setProperty('--vc-level', level);
  }
  function clearLevel() {
    fab.style.removeProperty('--vc-level');
    micButton.style.removeProperty('--vc-level');
  }

  function isOpen() { return panel && panel.open; }

  function otherModal() {
    try { return !!document.querySelector('dialog:modal:not(#vc-panel)'); } catch (error) { return false; }
  }

  var returnFocus = null;
  function open() {
    if (isOpen()) return;
    returnFocus = document.activeElement;
    toast.hidden = true;
    // Above a page's own modal dialog only a modal can be reached; elsewhere
    // the page stays usable while the panel is open.
    if (otherModal()) panel.showModal(); else panel.show();
    if (state === 'idle') show('idle');
  }

  function close() {
    if (!isOpen()) return;
    nextAfterStop = false;
    stopEverything();
    // A transcription or sorting still running is dropped: its late answer is
    // ignored (job) and nothing it would have previewed is left behind.
    if (call || source) cancelCall();
    job += 1;
    polishing = null;
    answerOffer(false);
    sourceBefore = null;
    setSource('');
    route = null;
    itemsList.textContent = '';
    panel.close();
    testMode = false;
    show('idle');
    say('');
    var target = returnFocus;
    returnFocus = null;
    if (target && target !== document.body && typeof target.focus === 'function' && document.contains(target)) target.focus();
    else if (fab) fab.focus();
  }

  async function requestClose() {
    if (state === 'preview' && itemsList.children.length) {
      var dialog = await confirmDialog();
      if (dialog) {
        var ok = await dialog.ask({title: 'Discard the captured items?', message: 'Nothing has been created yet. Closing drops the items in this preview.',
          confirmLabel: 'Discard', cancelLabel: 'Keep reviewing', tone: 'danger', focus: 'cancel', returnFocus: createButton});
        if (!ok) return;
      }
    }
    close();
  }

  function busy() { return state === 'recording' || state === 'transcribing' || state === 'polishing' || state === 'understanding'; }

  function escape() {
    if (busy()) { cancelWork(); return; }
    if (state !== 'creating') requestClose();
  }

  function toggle(options) {
    if (savingNote) return;
    if (!isOpen()) {
      testMode = !!(options && options.test);
      open();
      if (!micReason()) startListening(); else { show(state); text.focus(); }
      return;
    }
    if (listening()) stopListening();
    else if (state === 'idle' && !micReason()) startListening();
    else if (state === 'idle') text.focus();
  }

  function cancelWork() {
    nextAfterStop = false;
    if (state === 'recording') {
      var session = liveSession;
      stopEverything();
      if (session) text.value = session.base;
      show('idle'); say('Cancelled; nothing from that recording was kept.'); text.focus(); return;
    }
    if (state === 'transcribing') { job += 1; show('idle'); say('Transcription cancelled.'); text.focus(); return; }
    if (state === 'polishing') {
      // The live words are already in the box; Whisper's late answer is ignored.
      job += 1;
      polishing = null;
      answerOffer(false);
      show('idle');
      setSource('Live words');
      say('Kept the live words; Whisper did not polish them.');
      text.focus();
      return;
    }
    if (state === 'understanding') { cancelCall(); show('idle'); say('Sorting cancelled. Your text is still here.'); text.focus(); }
  }

  function startListening() {
    if (state === 'recording') return;
    // The line under the text names the engine of the last recording; a new
    // one hides it until its own words are in (Revision 2 review finding 1).
    sourceBefore = {text: text.value, source: sourceLine.hidden ? '' : sourceLine.textContent};
    setSource('');
    if (engine() === 'live') { startLive(); return; }
    // Live words failed earlier on this page: say so once more, then use Whisper.
    startRecording(prefs().engine === 'live' && liveBroken ? fallbackNote() : '');
  }

  function stopListening(note) {
    if (liveSession) stopLive(note); else stopRecording(note);
  }

  // With Finish automatically on, a stop by Next or Note also drops a spoken
  // end word; 'auto' (the pause) lets the last word choose Next or a note.
  function markAuto(choice) {
    if (!autoMs()) return;
    if (liveSession) liveSession.auto = choice; else if (rec) rec.auto = choice;
  }

  // The spoken end word comes off; returns false when nothing is left to send.
  function endWords(words, choice) {
    var finished = finishWords(words);
    if (choice === 'auto') noteAfterStop = finished.note;
    return finished;
  }

  function stopEverything() {
    stopLiveNow();
    stopAudio();
  }

  // After the words are in the box: wait for Next, or go on if Next was pressed.
  function wordsReady(note, where) {
    if (!isOpen()) { nextAfterStop = false; return; }   // closed meanwhile: nothing goes to the assistant
    show('idle');
    if (testMode) {
      nextAfterStop = false;
      say((note ? note + ' ' : '') + 'Test transcript ready' + (where ? ' (' + where + ')' : '') + '. Nothing was sent to the assistant.', 'good');
      text.focus();
      return;
    }
    if (nextAfterStop && noteAfterStop) { nextAfterStop = false; noteAfterStop = false; saveNote(); return; }
    noteAfterStop = false;
    if (nextAfterStop) { nextAfterStop = false; understand(); return; }
    say((note ? note + ' ' : '') + 'Check the words, then press Next.');
    text.focus();
    text.setSelectionRange(text.value.length, text.value.length);
  }

  function nothingHeard(message) {
    nextAfterStop = false;
    noteAfterStop = false;
    show('idle');
    say(message || silentMessage(''), 'warn');
    text.focus();
  }

  // The microphone stayed quiet: name the one the browser chose, since the
  // usual cause is a different input than the one spoken into.
  function silentMessage(device) {
    return 'Nothing was heard' + (device ? ' from “' + device + '”' : '') +
      '. Check that this is the microphone you speak into (the browser’s site settings choose it), or type instead.';
  }

  function deviceName(audio) {
    try {
      var track = audio && audio.stream.getAudioTracks()[0];
      return track && track.label ? String(track.label).slice(0, 80) : '';
    } catch (error) { return ''; }
  }

  function joinWords(left, right) {
    left = String(left || ''); right = String(right || '').trim();
    if (!right) return left;
    if (!left.trim()) return right;
    return left.replace(/\s+$/, '') + (/\n$/.test(left) ? '' : ' ') + right;
  }

  function joinNote(left, right) { return [left, right].filter(Boolean).join(' '); }

  function time(ms) {
    var seconds = Math.floor(ms / 1000);
    return Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0');
  }

  function debug() {
    try { console.debug.apply(console, ['[caddie voice]'].concat(Array.prototype.slice.call(arguments))); } catch (error) { /* no console */ }
  }

  // --- hands-free end of speech (Revision 5) -------------------------------------------
  // How long a pause presses Next (0: off, and never in a test recording).
  function autoMs() { return testMode ? 0 : AUTO_CHOICES[prefs().autoNext] || 0; }

  // Words compared without case, accents, Arabic diacritics or tatweel, and
  // with the common Arabic letter variants made one.
  var SEPARATORS = /[\s\p{P}\p{S}]+/u;
  function fold(value) {
    return String(value || '').normalize('NFKD').replace(/[\p{M}\u0640]/gu, '').toLowerCase()
      .replace(/[\u0623\u0625\u0622\u0671]/g, '\u0627').replace(/\u0649/g, '\u064a').replace(/\u0629/g, '\u0647');
  }
  function tokens(value) { return fold(value).split(SEPARATORS).filter(Boolean); }
  function phraseList(list) {
    return (Array.isArray(list) ? list : String(list || '').split(/[,\u060c\n]/))
      .map(tokens).filter(function (words) { return words.length && words.length <= 4; });
  }
  var NOTE_TOKENS = phraseList(NOTE_PHRASES);

  // Whether the text ends with a note word or an end word: {note, size} (size
  // in words), the longest phrase winning, or null. Only the end counts.
  function ending(value) {
    var words = tokens(value);
    if (!words.length) return null;
    function last(phrases) {
      return phrases.filter(function (phrase) {
        return phrase.length <= words.length && phrase.every(function (word, i) { return words[words.length - phrase.length + i] === word; });
      }).sort(function (a, b) { return b.length - a.length; })[0];
    }
    var note = last(NOTE_TOKENS);
    if (note) return {note: true, size: note.length};
    var end = last(phraseList(prefs().endWords));
    return end ? {note: false, size: end.length} : null;
  }

  // The text without its last `size` words (and the comma or dash before them).
  function strip(value, size) {
    var left = String(value || '');
    for (var i = 0; i < size; i += 1) left = left.replace(/[\s\p{P}\p{S}]*$/u, '').replace(/[^\s\p{P}\p{S}]+$/u, '');
    return left.replace(/[\s,;:\u060c\u061b\-–—]+$/u, '');
  }

  // Removes a spoken end or note word: {text, note}; note says save a note.
  function finishWords(value) {
    var end = ending(value);
    return end ? {text: strip(value, end.size), note: end.note, ended: true} : {text: value, note: false, ended: false};
  }

  // The countdown before Next: a bar filling on the button it will press and
  // one status line, painted only when its text changes.
  var countdown = null;    // {saved: [message, tone], line}
  function paintCount(left, note) {
    var line = (note ? 'Saving as a note in ' : 'Sending in ') + Math.max(1, Math.ceil(left / 1000)) +
      's – Space or Esc to keep talking';
    if (!countdown) countdown = {saved: [message, tone], line: ''};
    var target = note ? noteButton : goButton, other = note ? goButton : noteButton;
    other.classList.remove('vc-counting');
    other.style.removeProperty('--vc-count');
    target.classList.add('vc-counting');
    target.style.setProperty('--vc-count', String(Math.min(1, Math.max(0, 1 - left / COUNT_MS)).toFixed(3)));
    if (countdown.line !== line) { countdown.line = line; say(line, 'good'); }
  }
  function dropCount(restore) {
    if (!countdown) return;
    var saved = countdown.saved;
    countdown = null;
    [goButton, noteButton].forEach(function (button) { button.classList.remove('vc-counting'); button.style.removeProperty('--vc-count'); });
    if (restore) say(saved[0], saved[1]);
  }
  function counting() { return !!countdown && state === 'recording'; }

  // Space or Esc during the countdown: keep listening. Live words start
  // counting again once new words arrive; Whisper once you speak again.
  function holdAuto() {
    if (liveSession) liveSession.hold = liveSession.last;
    else if (rec) rec.hold = true;
    dropCount(false);
    say('Still listening. Keep talking, or press Next when you are done.');
  }

  // Each tick while listening: how long it has been quiet, the text so far,
  // and whether a countdown was cancelled. Returns true when it is time.
  function autoDue(quiet, words, held) {
    var auto = autoMs();
    if (!auto || held) { dropCount(true); return null; }
    var end = ending(words);
    var left = (end ? END_WORD_MS : auto) - quiet;
    if (left <= 0) { dropCount(false); say(end && end.note ? 'Saving as a note…' : 'Sending…'); return {note: !!(end && end.note)}; }
    if (left <= COUNT_MS) paintCount(left, end && end.note); else dropCount(true);
    return null;
  }

  // --- the live engine: words while you speak --------------------------------------
  // The browser's recognizer can exist and still never answer (Brave, Arc,
  // Electron, Chromium without Google's speech service, a service that is
  // down). So the microphone is also opened here: it drives the level ring and
  // keeps the audio in memory, and when the recognizer stays silent while the
  // microphone hears speech, Whisper in this browser takes that same audio.
  var liveSession = null;

  function breakLive(reason) {
    liveBroken = String(reason || 'unknown error').slice(0, 120);
    try { window.sessionStorage.setItem(KEYS.liveBroken, liveBroken); } catch (error) { /* private window */ }
  }

  function startLive() {
    var opening = takeLead();
    var SR = Recognition();
    if (micReason() || !SR) { show('idle'); text.focus(); return; }
    // Made while the click still counts as a user gesture (see startRecording).
    var Context = window.AudioContext || window.webkitAudioContext;
    var context = null;
    try { context = Context ? new Context() : null; if (context) context.resume(); } catch (error) { context = null; }
    var session = {base: text.value.replace(/\s+$/, ''), done: '', final: '', interim: '', started: Date.now(), last: Date.now(),
      heard: false, stopping: false, failure: '', code: '', recognition: null, timer: null, quick: 0, began: 0, local: false,
      wait: null, opened: false, audio: null, audioPending: !!context, audioAt: 0, ended: false, speechAt: 0, note: '', micError: null};
    liveSession = session;

    function begin() {
      var recognition = new SR();
      var lang = language();
      recognition.lang = lang;
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.maxAlternatives = 1;
      session.local = !!onDevice[lang] && 'processLocally' in recognition;
      if (session.local) recognition.processLocally = true;
      recognition.onstart = function () { debug('recognizer start', lang, session.local ? 'on this device' : 'online'); };
      recognition.onaudiostart = function () { debug('recognizer audiostart'); if (liveSession === session) session.opened = true; };
      recognition.onspeechstart = function () { debug('recognizer speechstart'); if (liveSession === session) session.last = Date.now(); };
      recognition.onresult = function (event) {
        if (liveSession !== session) return;
        var said = '', hearing = '';
        for (var i = 0; i < event.results.length; i += 1) {
          var result = event.results[i];
          var words = result[0] ? result[0].transcript : '';
          if (result.isFinal) said = joinWords(said, words); else hearing = joinWords(hearing, words);
        }
        debug('recognizer result', (said + ' | ' + hearing).length, 'characters');
        session.final = said;
        session.interim = hearing;
        session.last = Date.now();
        if ((said + hearing).trim()) session.heard = true;
        if (!session.audio) setLevel(0.8);
        paintLive(session);
      };
      recognition.onerror = function (event) {
        var code = event && event.error || '';
        debug('recognizer error', code, event && event.message || '');
        if (liveSession !== session) return;
        if (code === 'no-speech' || code === 'aborted') return;   // onend restarts, or the stop is ours
        if (code === 'language-not-supported' && session.local) { onDevice[lang] = false; return; }   // retried online
        // Also what Electron and some Chromium builds say when they have no
        // speech service: decided by whether the microphone itself opens.
        if (code === 'not-allowed') { session.failure = 'denied'; session.code = 'the browser refused its speech recognition'; return; }
        if (code === 'audio-capture') { session.failure = 'No microphone was found. Connect one, or type instead.'; return; }
        // network, service-not-allowed, language-not-supported, …: Whisper takes over.
        session.failure = 'fallback';
        session.code = code || 'unknown error';
      };
      recognition.onend = function () {
        debug('recognizer end');
        if (liveSession !== session) return;
        session.done = joinWords(session.done, joinWords(session.final, session.interim));
        session.final = '';
        session.interim = '';
        if (session.stopping || session.failure) { finishLive(session); return; }
        // Chrome ends a continuous session after a pause; listening goes on.
        session.quick = Date.now() - session.began < 1000 ? session.quick + 1 : 0;
        if (session.quick >= 5) { session.failure = 'fallback'; session.code = 'the recognizer keeps stopping'; finishLive(session); return; }
        try { begin(); } catch (error) { session.failure = 'fallback'; session.code = String(error && error.name || 'start failed'); finishLive(session); }
      };
      session.recognition = recognition;
      session.began = Date.now();
      recognition.start();
    }

    try { begin(); } catch (error) {
      debug('recognizer did not start', error && error.name);
      liveSession = null;
      if (context) { try { context.close(); } catch (closing) { /* closed */ } }
      breakLive(String(error && error.name || 'start failed'));
      lead = opening;
      startRecording(fallbackNote());
      return;
    }
    show('recording');
    paintLive(session);
    var first = !session.local && !read(KEYS.liveAck);
    if (first) write(KEYS.liveAck, '1');
    say(joinNote(opening, first ? PRIVACY : (testMode ? 'Recording a test. Speak, then press Stop.' : 'Listening…')), first ? 'warn' : '');
    session.timer = window.setInterval(function () { tickLive(session); }, 80);
    tickLive(session);
    warmPolish(session);
    if (!context) return;
    captureAudio(context, 'browser').then(function (audio) {
      if (liveSession !== session) { release(audio); return; }
      session.audio = audio;
      session.audioPending = false;
      session.audioAt = Date.now();
      debug('microphone open', deviceName(audio) || '(unnamed)');
      if (session.ended) finishLive(session);
    }, function (error) {
      debug('microphone did not open', error && error.name);
      try { context.close(); } catch (closing) { /* closed */ }
      session.audioPending = false;
      var denied = error && (error.name === 'NotAllowedError' || error.name === 'SecurityError');
      if (liveSession !== session) {
        // Stopped while the browser was still asking: a refusal still counts.
        if (denied) { micError(error); if (state === 'idle') paintStatus(); updateFab(); }
        return;
      }
      if (denied) {
        micError(error);
        stopLiveNow();
        nextAfterStop = false;
        show('idle'); say(''); text.focus();
        return;
      }
      // Live words can still work without the level meter.
      session.micError = error || null;
      session.audioAt = Date.now();
      if (session.ended) finishLive(session);
    });
  }

  function paintLive(session) {
    var said = joinWords(session.base, joinWords(session.done, session.final));
    liveView.textContent = '';
    if (said) liveView.appendChild(document.createTextNode(said));
    if (session.interim) liveView.appendChild(h('span', {className: 'vc-hearing', text: (said ? ' ' : '') + session.interim}));
    if (!said && !session.interim) liveView.appendChild(h('span', {className: 'vc-waiting', text: 'Listening… start speaking.'}));
    liveView.scrollTop = liveView.scrollHeight;
  }

  // Whether the microphone heard speech-level sound in this session.
  function spoke(session) { return !!(session.audio && session.audio.heard >= SPEECH_MS); }

  function tickLive(session) {
    if (liveSession !== session) return;
    var now = Date.now(), elapsed = now - session.started;
    clock.textContent = time(elapsed);
    if (session.audio) {
      setLevel(Math.sqrt(measure(session.audio, 80)) * 2.4);
      if (!session.speechAt && spoke(session)) { session.speechAt = now; debug('speech-level sound at the microphone'); }
    } else {
      setLevel((parseFloat(micButton.style.getPropertyValue('--vc-level')) || 0) * 0.8);
    }
    if (session.stopping || session.ended) return;
    if (!session.audioPending && !session.heard) {
      // The recognizer never opened the microphone, or heard speech and sent no words.
      if (!session.opened && now - (session.audioAt || session.started) >= AUDIOSTART_MS) { toWhisper(session, 'the recognizer never started listening'); return; }
      if (session.speechAt && now - session.speechAt >= NO_WORDS_MS) { toWhisper(session, 'no words came back while you spoke'); return; }
    }
    if (elapsed >= LIMIT_MS) { stopLive('Stopped at the two-minute limit.'); return; }
    if (session.heard && autoMs()) {
      // Quiet since the last words, or since the microphone last heard speech.
      var quiet = now - session.last;
      if (session.audio && session.audio.floor !== null) quiet = Math.min(quiet, session.audio.silent);
      var due = autoDue(quiet, joinWords(session.done, joinWords(session.final, session.interim)), session.hold === session.last);
      if (due) { session.auto = 'auto'; nextAfterStop = true; noteAfterStop = due.note; stopLive(); }
      return;
    }
    if (session.heard && now - session.last >= LIVE_SILENCE_MS) { stopLive(); return; }
    if (!session.heard && elapsed >= QUIET_MS) { stopLive(); }
  }

  function stopLive(note) {
    var session = liveSession;
    if (!session || session.stopping) return;
    session.stopping = true;
    session.note = note || '';
    // The browser is still asking for the microphone: nothing will arrive
    // until that prompt is answered, so Stop ends now with what was heard.
    if (session.audioPending) { endBeforeMicrophone(session); return; }
    try { session.recognition.stop(); } catch (error) { finishLive(session); return; }
    // The last words arrive with onend; a browser that never sends it is not waited on forever.
    session.wait = window.setTimeout(function () { if (liveSession === session) finishLive(session); }, 2500);
  }

  function endBeforeMicrophone(session) {
    var words = joinWords(session.done, joinWords(session.final, session.interim));
    stopLiveNow();
    debug('stopped before the microphone opened');
    if (session.auto) words = endWords(words, session.auto).text;
    if (words.trim()) { text.value = joinWords(session.base, words); spoken = true; setSource('Live words'); wordsReady(session.note); return; }
    text.value = session.base;
    nextAfterStop = false;
    show('idle');
    say('Stopped before the microphone opened.');
    text.focus();
  }

  // Ends a live session without keeping or waiting for anything.
  function stopLiveNow() {
    var session = liveSession;
    liveSession = null;
    if (!session) return null;
    window.clearInterval(session.timer);
    window.clearTimeout(session.wait);
    try { session.recognition.onend = null; session.recognition.abort(); } catch (error) { /* ended */ }
    if (session.audio) { release(session.audio); session.audio = null; }
    clearLevel();
    return session;
  }

  function fallbackNote() {
    return 'Live words did not work here (' + liveBroken + '), so Whisper in this browser writes down your words after you stop.';
  }

  // Live words failed: Whisper takes the audio captured so far and goes on
  // recording it; everything is transcribed from the start, so nothing is lost
  // or written twice. The next press on this page goes straight to Whisper.
  function toWhisper(session, reason) {
    if (liveSession !== session) return;
    breakLive(reason);
    debug('live words failed:', reason, '- Whisper takes the same recording');
    var audio = session.audio, stopping = session.stopping, note = session.note;
    session.audio = null;
    stopLiveNow();
    text.value = session.base;
    if (!audio) {
      // Whisper records afresh; the earlier engine line stays hidden meanwhile.
      var before = sourceBefore;
      show('idle');
      sourceBefore = before;
      setSource('');
      startRecording(fallbackNote());
      return;
    }
    audio.engine = 'browser';
    audio.auto = session.auto || '';
    audio.hold = false;
    rec = audio;
    show('recording');
    say(fallbackNote(), 'warn');
    try { ensureWorker().postMessage({type: 'load', model: prefs().model}); } catch (error) { /* reported on transcription */ }
    // Stop was already pressed: the switch is said with the transcription, not lost.
    if (stopping) { stopRecording(joinNote(fallbackNote(), note)); return; }
    audio.timer = window.setInterval(function () { tick(audio); }, 80);
    tick(audio);
  }

  function finishLive(session) {
    if (liveSession !== session) return;
    session.done = joinWords(session.done, joinWords(session.final, session.interim));
    session.final = '';
    session.interim = '';
    var failed = session.failure === 'fallback' || session.failure === 'denied';
    if (failed && session.audioPending) { session.ended = true; return; }   // decided when the microphone answers
    if (session.failure === 'fallback') { toWhisper(session, session.code); return; }
    if (session.failure === 'denied') {
      if (session.audio) { toWhisper(session, session.code); return; }
      stopLiveNow();
      // The microphone's own answer names the cause (none connected, busy);
      // only a refusal is "blocked".
      if (session.micError) micError(session.micError); else blocked = BLOCKED;
      nextAfterStop = false; show('idle'); say(''); text.focus();
      return;
    }
    if (session.failure) { stopLiveNow(); nextAfterStop = false; show('idle'); say(session.failure, 'error'); text.focus(); return; }
    if (session.auto && session.done.trim()) {
      var finished = endWords(session.done, session.auto);
      if (finished.ended && !finished.text.trim()) {
        // Only the end word was said: what was typed before it goes on.
        stopLiveNow();
        text.value = session.base;
        if (session.base.trim()) { wordsReady(session.note); return; }
        nothingHeard('Only the end word was heard. Say what to capture, then the end word.');
        return;
      }
      session.done = finished.text;
    }
    if (!session.done.trim()) {
      // No words: Whisper if the microphone heard speech, otherwise it was quiet.
      if (spoke(session)) { toWhisper(session, 'no words came back while you spoke'); return; }
      var device = deviceName(session.audio);
      stopLiveNow();
      nothingHeard(silentMessage(device));
      return;
    }
    // The recording is kept (in memory only) for Whisper to polish.
    var audio = session.audio;
    var recorded = audio ? {chunks: audio.chunks, rate: audio.context.sampleRate} : null;
    stopLiveNow();
    text.value = joinWords(session.base, session.done);
    spoken = true;
    if (recorded && recorded.chunks.length && polishable()) {
      polish({base: session.base, live: session.done, chunks: recorded.chunks, rate: recorded.rate, note: session.note,
        auto: session.auto || ''});
      return;
    }
    setSource('Live words');
    wordsReady(session.note);
  }

  // --- recording audio for Whisper or the endpoint ------------------------------------
  var rec = null;          // the live recording
  var job = 0;             // bumps on cancel so a late answer is ignored

  var WORKLET = 'class CaddieCapture extends AudioWorkletProcessor{process(inputs){var c=inputs[0]&&inputs[0][0];' +
    'if(c&&c.length)this.port.postMessage(c.slice(0));return true}}registerProcessor("caddie-capture",CaddieCapture);';

  function endpointType() {
    var options = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4', 'audio/webm'];
    for (var i = 0; i < options.length; i += 1) {
      try { if (MediaRecorder.isTypeSupported(options[i])) return options[i]; } catch (error) { /* older browser */ }
    }
    return '';
  }

  // Why the microphone did not open, kept as the reason typing is offered.
  function micError(error) {
    var denied = error && (error.name === 'NotAllowedError' || error.name === 'SecurityError');
    blocked = denied ? BLOCKED
      : error && error.name === 'NotFoundError' ? 'No microphone was found. Connect one, or type instead.'
      : 'The microphone could not start (' + (error && error.name || 'unknown error') + '). Type instead.';
  }

  // Opens the microphone: its level for the ring and silence, and its audio in
  // memory (16 kHz later, for Whisper) or recorded for the endpoint.
  async function captureAudio(context, kind, endpoint) {
    var stream = await navigator.mediaDevices.getUserMedia({audio: {channelCount: 1, echoCancellation: true,
      noiseSuppression: true, autoGainControl: true}});
    try { await context.resume(); } catch (error) { /* already running */ }
    var source = context.createMediaStreamSource(stream);
    var analyser = context.createAnalyser();
    analyser.fftSize = 2048;
    source.connect(analyser);
    var current = {stream: stream, context: context, source: source, analyser: analyser, chunks: [], parts: [],
      recorder: null, node: null, started: Date.now(), heard: 0, silent: 0, floor: null, floorSamples: [],
      timer: null, engine: kind, endpoint: endpoint || null, mime: ''};
    if (kind === 'endpoint') {
      current.mime = endpointType();
      var options = {audioBitsPerSecond: 32000};
      if (current.mime) options.mimeType = current.mime;
      current.recorder = new MediaRecorder(stream, options);
      current.recorder.addEventListener('dataavailable', function (event) { if (event.data && event.data.size) current.parts.push(event.data); });
      current.recorder.start(1000);
      return current;
    }
    var mute = context.createGain();
    mute.gain.value = 0;
    mute.connect(context.destination);
    try {
      var blob = new Blob([WORKLET], {type: 'text/javascript'});
      var module = URL.createObjectURL(blob);
      await context.audioWorklet.addModule(module);
      URL.revokeObjectURL(module);
      current.node = new AudioWorkletNode(context, 'caddie-capture');
      current.node.port.onmessage = function (event) { current.chunks.push(event.data); };
    } catch (error) {
      // No AudioWorklet (older Safari): the deprecated processor still works.
      current.node = context.createScriptProcessor(4096, 1, 1);
      current.node.onaudioprocess = function (event) { current.chunks.push(new Float32Array(event.inputBuffer.getChannelData(0))); };
    }
    source.connect(current.node);
    current.node.connect(mute);
    return current;
  }

  async function startRecording(note) {
    var opening = takeLead();
    var reason = micReason();
    if (reason) { nextAfterStop = false; show('idle'); say(''); text.focus(); return; }
    if (state === 'recording') return;
    var kind = engine() === 'endpoint' ? 'endpoint' : 'browser';
    // Made while the click or key press still counts as a user gesture, so the
    // browser lets it run; the awaits below would otherwise leave it suspended.
    var Context = window.AudioContext || window.webkitAudioContext;
    var context = new Context();
    try { context.resume(); } catch (error) { /* already running */ }
    var endpoint = null;
    if (kind === 'endpoint') {
      try { endpoint = await endpointSettings(); } catch (error) { context.close(); show('idle'); say(error.message, 'error'); return; }
      if (!endpoint) { context.close(); return; }
    }
    var current;
    try {
      current = await captureAudio(context, kind, endpoint);
    } catch (error) {
      micError(error);
      try { context.close(); } catch (closing) { /* closed */ }
      nextAfterStop = false;
      show('idle');
      say('');
      text.focus();
      return;
    }
    if (rec || state === 'recording' || !isOpen()) { release(current); return; }   // cancelled or closed while starting
    rec = current;
    show('recording');
    say(joinNote(opening, note || (testMode ? 'Recording a test. Speak, then pause or press Stop.'
      : kind === 'endpoint' ? 'Listening. Your words appear after you stop.' : 'Listening. Whisper writes your words after you stop.')),
    note ? 'warn' : '');
    current.timer = window.setInterval(function () { tick(current); }, 80);
    tick(current);
    // The model loads while you speak, so the words come sooner after you stop.
    if (kind === 'browser') { try { ensureWorker().postMessage({type: 'load', model: prefs().model}); } catch (error) { /* reported on transcription */ } }
  }

  var buffer = null;
  function level(current) {
    var analyser = current.analyser;
    var sum = 0, n = analyser.fftSize;
    if (analyser.getFloatTimeDomainData) {
      if (!buffer || buffer.length !== n || !(buffer instanceof Float32Array)) buffer = new Float32Array(n);
      analyser.getFloatTimeDomainData(buffer);
      for (var i = 0; i < n; i += 1) sum += buffer[i] * buffer[i];
    } else {
      if (!buffer || buffer.length !== n || !(buffer instanceof Uint8Array)) buffer = new Uint8Array(n);
      analyser.getByteTimeDomainData(buffer);
      for (var j = 0; j < n; j += 1) { var v = (buffer[j] - 128) / 128; sum += v * v; }
    }
    return Math.sqrt(sum / n);
  }

  // Reads the level and counts speech and quiet. The room's own noise, learnt
  // from the first half second, sets what counts as speech.
  function measure(current, step) {
    var elapsed = Date.now() - current.started;
    var rms = level(current);
    if (current.floor === null) {
      current.floorSamples.push(rms);
      if (elapsed > 450) current.floor = Math.min.apply(null, current.floorSamples.concat([0.02]));
    }
    var threshold = Math.max(0.012, (current.floor || 0.006) * 2.5);
    if (rms > threshold) { current.heard += step; current.silent = 0; } else { current.silent += step; }
    return rms;
  }

  function tick(current) {
    if (rec !== current) return;
    var elapsed = Date.now() - current.started;
    setLevel(Math.sqrt(measure(current, 80)) * 2.4);
    clock.textContent = time(elapsed);
    if (elapsed >= LIMIT_MS) { stopRecording('Stopped at the two-minute limit.'); return; }
    if (current.heard >= 240 && autoMs()) {
      // The words come after the stop, so only the pause counts here.
      if (current.hold && current.silent < 160) current.hold = false;   // you spoke again
      var due = autoDue(current.silent, '', current.hold);
      if (due) { current.auto = 'auto'; nextAfterStop = true; noteAfterStop = false; stopRecording(); }
      return;
    }
    if (current.heard >= 240 && current.silent >= SILENCE_MS) { stopRecording(); return; }
    if (current.heard < 240 && elapsed >= QUIET_MS) {
      var device = deviceName(current);
      stopAudio();
      nothingHeard(silentMessage(device));
    }
  }

  function release(current) {
    if (!current) return;
    window.clearInterval(current.timer);
    try { if (current.recorder && current.recorder.state !== 'inactive') current.recorder.stop(); } catch (error) { /* stopped */ }
    current.stream.getTracks().forEach(function (track) { track.stop(); });
    try { current.source.disconnect(); } catch (error) { /* gone */ }
    try { if (current.node) current.node.disconnect(); } catch (error) { /* gone */ }
    try { current.context.close(); } catch (error) { /* closed */ }
  }

  function stopAudio() {
    var current = rec;
    rec = null;
    if (!current) return;
    release(current);
    clearLevel();
    return current;
  }

  async function stopRecording(note) {
    var current = rec;
    if (!current) return;
    var finished = current.recorder ? new Promise(function (resolve) {
      current.recorder.addEventListener('stop', resolve, {once: true});
    }) : null;
    var sampleRate = current.context.sampleRate;
    stopAudio();
    var ticket = ++job;
    show('transcribing');
    progressBar.removeAttribute('value');
    progressText.textContent = current.engine === 'endpoint' ? 'Sending the recording to the speech endpoint…' : 'Writing down your words…';
    say((note ? note + ' ' : '') + 'Transcribing…');
    try {
      var result;
      if (current.engine === 'endpoint') {
        await finished;
        result = await viaEndpoint(current, ticket);
      } else {
        result = await viaBrowser(current.chunks, sampleRate, ticket);
      }
      if (ticket !== job) return;
      result = result || {};
      result.note = note || '';
      result.auto = current.auto || '';
      heard(result);
    } catch (error) {
      if (ticket !== job) return;
      nextAfterStop = false;
      show('idle');
      say(error.message + ' Your typing still works.', 'error');
      text.focus();
    }
  }

  function heard(result) {
    if (!isOpen()) { nextAfterStop = false; return; }
    var words = (result && result.text || '').trim();
    if (words && result.auto) {
      var finished = endWords(words, result.auto);
      words = finished.text.trim();
      if (!words && finished.ended && text.value.trim()) { wordsReady(result.note || ''); return; }
    }
    if (!words) { nothingHeard(joinNote(result && result.note, 'Nothing was recognised. Try again, or type instead.')); return; }
    text.value = joinWords(text.value, words);
    spoken = true;
    setSource(result.device === 'endpoint' ? 'Speech endpoint' : (result.name || 'Whisper') + ' in this browser');
    var where = [result.language ? 'language ' + result.language : '', result.device ? 'on ' + result.device : ''].filter(Boolean).join(', ');
    wordsReady(result.note || '', where);
  }

  // --- the in-browser Whisper engine -------------------------------------------------
  var worker = null, waiting = {}, files = {};

  async function resample(chunks, rate) {
    var length = chunks.reduce(function (sum, chunk) { return sum + chunk.length; }, 0);
    var joined = new Float32Array(length), offset = 0;
    chunks.forEach(function (chunk) { joined.set(chunk, offset); offset += chunk.length; });
    if (!length || rate === RATE) return joined;
    var Offline = window.OfflineAudioContext || window.webkitOfflineAudioContext;
    var offline = new Offline(1, Math.ceil(length * RATE / rate), RATE);
    var audio = offline.createBuffer(1, length, rate);
    audio.copyToChannel ? audio.copyToChannel(joined, 0) : audio.getChannelData(0).set(joined);
    var source = offline.createBufferSource();
    source.buffer = audio;
    source.connect(offline.destination);
    source.start();
    var rendered = await offline.startRendering();
    return new Float32Array(rendered.getChannelData(0));
  }

  function ensureWorker() {
    if (worker) return worker;
    worker = new Worker(url('/voice-worker.js'), {type: 'module'});
    worker.addEventListener('message', function (event) {
      var message = event.data || {};
      if (message.type === 'progress') { files[message.file] = message; downloading(); return; }
      if (message.type === 'status') {
        if (message.stage === 'transcribing' && state === 'transcribing') {
          progressText.textContent = 'Writing down your words on this device…';
          progressBar.removeAttribute('value');
        }
        if (message.stage === 'transcribing' && state === 'polishing' && polishing) progressBox.hidden = true;
        return;
      }
      var pending = waiting[message.id];
      if (message.type === 'error' && message.id == null) {
        Object.keys(waiting).forEach(function (key) { waiting[key].reject(new Error(loadFailure(message.message))); });
        waiting = {};
        return;
      }
      if (!pending) return;
      delete waiting[message.id];
      if (message.type === 'result' || message.type === 'plan') pending.resolve(message);
      else pending.reject(new Error(message.stage === 'load' ? loadFailure(message.message) : 'Transcription failed: ' + message.message + '.'));
    });
    worker.addEventListener('error', function (event) {
      var reason = loadFailure(event && event.message || 'the worker did not start');
      Object.keys(waiting).forEach(function (key) { waiting[key].reject(new Error(reason)); });
      waiting = {};
      worker = null;
    });
    return worker;
  }

  function loadFailure(message) {
    return 'The in-browser speech model could not load (' + String(message || 'unknown reason').slice(0, 160) +
      '). Check the connection, or choose another engine in Settings, Voice.';
  }

  function downloading() {
    if (state !== 'transcribing' && !(state === 'polishing' && polishing)) return;
    var loaded = 0, total = 0;
    Object.keys(files).forEach(function (name) { loaded += files[name].loaded || 0; total += files[name].total || 0; });
    if (!total) return;
    var percent = Math.min(100, Math.round(loaded / total * 100));
    var model = state === 'polishing' ? polishName() : 'the speech model';
    var fromCache = state === 'polishing' && polishing.plan && polishing.plan.cached;
    progressBar.value = percent;
    if (state === 'polishing' && !offerResolve) progressBox.hidden = false;
    progressText.textContent = percent >= 100 ? 'Starting ' + model + '…'
      : fromCache ? 'Loading ' + model + ' from this browser: ' + percent + '%'
      : 'Downloading ' + model + ', first time only: ' + percent + '% of ' + size(total);
  }

  function size(bytes) {
    return bytes >= 1e9 ? (bytes / 1e9).toFixed(1) + ' GB' : Math.max(1, Math.round(bytes / 1e6)) + ' MB';
  }

  async function viaBrowser(chunks, rate, ticket, model, hint) {
    var audio = await resample(chunks, rate);
    if (audio.length < RATE * 0.3) return {text: ''};
    downloading();
    var instance;
    try { instance = ensureWorker(); } catch (error) { throw new Error(loadFailure(error.message)); }
    // Only a language pinned in Settings, Voice is passed; otherwise Whisper detects it.
    return new Promise(function (resolve, reject) {
      var id = 'job-' + ticket;
      waiting[id] = {resolve: resolve, reject: reject};
      instance.postMessage({type: 'transcribe', id: id, model: model || prefs().model, language: prefs().lang, hint: hint || '',
        audio: audio}, [audio.buffer]);
    });
  }

  var asked = 0;
  function ask(message) {
    var instance = ensureWorker();
    return new Promise(function (resolve, reject) {
      var id = 'ask-' + (++asked);
      waiting[id] = {resolve: resolve, reject: reject};
      instance.postMessage(Object.assign({id: id}, message));
    });
  }

  // --- polishing: Whisper rewrites this session's live words after you stop ------
  // The browser's recognizer is quick but guesses as it goes. When listening
  // stops, Whisper hears the same recording (still in memory, never stored)
  // and its text replaces the live words of that session; text that was in the
  // box before stays. Esc or Skip keeps the live words. A model is downloaded
  // only after its size was shown and agreed to; the browser then caches it.
  var polishing = null;    // {base, live, chunks, rate, note, plan}
  var offerResolve = null;

  function polishable() {
    return prefs().polish && typeof Worker !== 'undefined' && typeof WebAssembly !== 'undefined';
  }

  function polishName() { return polishing && polishing.plan ? polishing.plan.name : 'Whisper'; }

  // Which model would polish here, its size and whether it is cached. Asking
  // starts the worker but downloads nothing.
  function polishPlan() {
    try { return ask({type: 'plan', model: prefs().polishModel}).catch(function () { return null; }); } catch (error) { return Promise.resolve(null); }
  }

  // A model already in the cache starts loading while you speak.
  function warmPolish(session) {
    if (!polishable()) return;
    polishPlan().then(function (plan) {
      if (plan && plan.cached && liveSession === session) ensureWorker().postMessage({type: 'load', model: prefs().polishModel});
    });
  }

  function setSource(value) {
    if (!sourceLine) return;
    if (value) sourceBefore = null;
    sourceLine.textContent = value || '';
    sourceLine.hidden = !value;
  }

  async function polish(work) {
    var ticket = ++job;
    polishing = work;
    files = {};
    show('polishing');
    say(joinNote(work.note, 'Polishing your words with Whisper…'));
    var plan = await polishPlan();
    if (ticket !== job) return;
    if (!plan) { polished(work, null, 'the speech model could not start'); return; }
    work.plan = plan;
    if (!plan.cached) {
      // Hands-free: no question in between; the live words go on unpolished.
      if (work.auto) { polished(work, null, 'skipped'); return; }
      var agreed = await offerDownload(plan);
      if (ticket !== job) return;
      if (!agreed) { polished(work, null, 'skipped'); return; }
    }
    show('polishing');
    say(joinNote(work.note, 'Polishing your words with ' + plan.name + '…'));
    try {
      // The live words go along as a hint: their script narrows Whisper's
      // language guess, and mixed languages are decoded with them as context.
      var result = await viaBrowser(work.chunks, work.rate, ticket, prefs().polishModel, work.live);
      if (ticket !== job) return;
      polished(work, result, '');
    } catch (error) {
      if (ticket !== job) return;
      polished(work, null, error && error.message || 'unknown error');
    }
  }

  function offerDownload(plan) {
    var requested = prefs().polishModel;
    var swap = requested === 'turbo' && plan.model !== 'turbo'
      ? 'Whisper Turbo needs WebGPU, which this browser cannot use, so ' + plan.name + ' polishes instead. ' : '';
    offerText.textContent = swap + 'Polish your words with ' + plan.name + '? It downloads about ' + size(plan.bytes) +
      ' once, then this browser keeps it. Skip keeps the live words.';
    offerYes.textContent = 'Download ' + size(plan.bytes);
    return new Promise(function (resolve) {
      offerResolve = resolve;
      show('polishing');
      say('');
      // Skip, the choice that downloads nothing, has focus: a Space pressed
      // to start over a moment too late, or a stray Enter, never agrees.
      offerNo.focus();
    });
  }

  function answerOffer(yes) {
    var resolve = offerResolve;
    offerResolve = null;
    if (offerBox) offerBox.hidden = true;
    if (resolve) resolve(!!yes);
  }

  // Letters per writing system: Latin, and every other script together.
  function letters(value) {
    var counts = {latin: 0, other: 0};
    var found = String(value || '').match(/\p{L}/gu) || [];
    found.forEach(function (letter) { if (/\p{Script=Latin}/u.test(letter)) counts.latin += 1; else counts.other += 1; });
    return counts;
  }

  // Whether Whisper's text lost a good part of what the live words had: much
  // shorter overall, or most of one writing system gone (a language dropped).
  function leftOut(live, polished) {
    var before = letters(live), after = letters(polished);
    var total = before.latin + before.other;
    if (total >= 12 && after.latin + after.other < total * 0.75) return true;
    return ['latin', 'other'].some(function (kind) { return before[kind] >= 12 && after[kind] < before[kind] * 0.6; });
  }

  function polished(work, result, failure) {
    polishing = null;
    if (!isOpen()) { nextAfterStop = false; return; }
    var words = result && (result.text || '').trim();
    if (words && work.auto) words = finishWords(words).text.trim();
    var note = work.note;
    if (words && leftOut(work.live, words)) {
      // Whisper writes one language at a time and can drop the other one's
      // phrases: then the live words, which have them, are the better text.
      debug('polished text left words out:', JSON.stringify(letters(work.live)), JSON.stringify(letters(words)));
      setSource('Live words');
      wordsReady(joinNote(note, 'Whisper left out part of what you said, so the live words are kept.'));
      return;
    }
    if (words) {
      text.value = joinWords(work.base, words);
      setSource('Live words · polished with ' + (result.name || 'Whisper'));
    } else {
      setSource('Live words');
      if (failure && failure !== 'skipped') debug('polishing failed:', String(failure).slice(0, 200));
      if (failure !== 'skipped') note = joinNote(note, failure ? 'Polishing did not work, so the live words are kept.' : 'Whisper heard nothing to polish, so the live words are kept.');
    }
    wordsReady(note);
  }

  // --- the endpoint engine ---------------------------------------------------------
  async function endpointSettings() {
    var response = await fetch(url('/api/v1/project/voice'));
    var voice = await response.json().catch(function () { return {}; });
    if (!response.ok || voice.error) throw new Error('Could not read the voice settings: ' + (voice.error || response.status) + '.');
    if (!voice.endpoint_url) {
      throw new Error('No speech endpoint is set for this project. Add one in Settings, Voice, or choose another engine there.');
    }
    if (acknowledged(voice.endpoint_url)) return voice;
    var dialog = await confirmDialog();
    if (!dialog) throw new Error('The privacy notice could not be shown, so no audio was sent.');
    var ok = await dialog.ask({
      title: 'Send recordings to this speech endpoint?',
      message: ['Your recording leaves this computer: Caddie forwards it to the endpoint below and keeps only the text it returns.',
        'The endpoint’s operator receives the audio under their own terms. You are asked once per endpoint in this browser.'],
      tag: 'Privacy', detail: voice.endpoint_url + (voice.endpoint_model ? '\nmodel: ' + voice.endpoint_model : ''),
      confirmLabel: 'Send audio there', cancelLabel: 'Not now', tone: 'caution', focus: 'cancel', returnFocus: micButton,
    });
    if (!ok) { show('idle'); say('Nothing was recorded. Type instead, or choose another engine in Settings, Voice.'); text.focus(); return null; }
    acknowledge(voice.endpoint_url);
    return voice;
  }

  function dataURL(blob) {
    return new Promise(function (resolve, reject) {
      var reader = new FileReader();
      reader.onload = function () { resolve(String(reader.result)); };
      reader.onerror = function () { reject(new Error('The recording could not be read.')); };
      reader.readAsDataURL(blob);
    });
  }

  async function viaEndpoint(current, ticket) {
    var blob = new Blob(current.parts, {type: (current.mime || 'audio/webm').split(';')[0]});
    if (!blob.size) return {text: ''};
    if (blob.size > AUDIO_LIMIT) throw new Error('The recording is too large to send.');
    var response = await fetch(url('/api/capture/transcribe'), {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({audio: await dataURL(blob), type: blob.type, endpoint: current.endpoint.endpoint_url})});
    var result = await response.json().catch(function () { return {}; });
    if (ticket !== job) return {text: ''};
    if (!response.ok || result.error) throw new Error((result.error || 'The speech endpoint failed (' + response.status + ')') + '.');
    return {text: result.text || '', language: result.language || '', device: 'endpoint'};
  }

  // --- understanding ---------------------------------------------------------------
  var call = null, source = null;

  function context() {
    var extra = {};
    try { extra = typeof window.caddieCaptureContext === 'function' ? window.caddieCaptureContext() || {} : {}; } catch (error) { extra = {}; }
    return {page: PAGE, card: typeof extra.card === 'string' ? extra.card : ''};
  }

  function cancelCall() {
    var id = call;
    call = null;
    if (source) { source.close(); source = null; }
    if (id) cancelRemote(id);
  }

  function cancelRemote(id) {
    fetch(url('/api/agent/cancel'), {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({call: id})}).catch(function () { /* the stream closing cancels it too */ });
  }

  async function understand() {
    var words = text.value.trim();
    if (!words) { say('Say or type something first.', 'warn'); text.focus(); return; }
    if (state === 'understanding' || testMode || savingNote) return;
    var ticket = ++job;
    show('understanding');
    say('Sorting this into items…');
    try {
      var response = await fetch(url('/api/agent/start'), {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({purpose: 'capture_route', text: words, context: context()})});
      var started = await response.json().catch(function () { return {}; });
      if (ticket !== job) {
        // Cancelled or closed while the call was starting: stop it too.
        if (started.call) cancelRemote(started.call);
        return;
      }
      if (!response.ok || started.error) throw new Error(started.error || 'The console answered ' + response.status);
      call = started.call;
      source = new EventSource(url('/api/agent/stream?call=' + encodeURIComponent(started.call)));
      source.addEventListener('capture_route', function (event) {
        if (ticket !== job) return;
        var payload = JSON.parse(event.data);
        finishCall();
        review(payload.route);
      });
      source.addEventListener('error', function (event) {
        if (ticket !== job) return;
        var message = '';
        try { message = event.data ? JSON.parse(event.data).message : ''; } catch (error) { message = ''; }
        finishCall();
        review(localNote(words, message || 'The connection to the assistant was lost'));
      });
    } catch (error) {
      if (ticket !== job) return;
      finishCall();
      if (/exceeds|characters/i.test(error.message)) { show('idle'); say(error.message + '.', 'error'); return; }
      review(localNote(words, error.message));
    }
  }

  function finishCall() {
    call = null;
    if (source) { source.close(); source = null; }
  }

  function localNote(words, reason) {
    var first = (words.split(/\n/).find(function (line) { return line.trim(); }) || 'Voice note').trim().slice(0, 80);
    var card = context().card;
    return {fallback: true, reason: reason, defaults: {story: '', card: card}, stories: [], transcript: words,
      items: [{type: 'note', title: first, details: words, priority: '', story: '', acceptance: [], cards: card ? [card] : [],
        objective: '', preconditions: [], steps: [], pass_criteria: [], cmd: '', cwd: '', side_effects: ''}]};
  }

  // --- preview -------------------------------------------------------------------------
  var stories = [];

  function review(payload) {
    route = payload || {items: []};
    stories = route.stories || [];
    itemsList.textContent = '';
    (route.items || []).forEach(function (item, index) { itemsList.appendChild(row(item, index)); });
    var count = (route.items || []).length;
    var changes = (route.items || []).some(function (item) { return item.type === 'action'; });
    var dropped = route.dropped || [];
    previewNote.textContent = route.fallback
      ? 'The assistant could not sort this' + (route.reason ? ' (' + route.reason + ')' : '') + ', so it is offered as one note.'
      : !count ? 'Nothing here can be done as asked.'
      : (count === 1 ? 'One item' : count + ' items') + ' to review. Nothing ' + (changes ? 'changes' : 'is created') +
        ' until you press ' + (changes ? 'Do it' : 'Create') + '.';
    previewNote.className = 'vc-note' + (route.fallback || !count ? ' warn' : '');
    // Suggestions the project cannot take (an unknown card, a missing note) are
    // shown with their reason, never offered.
    droppedList.textContent = '';
    dropped.forEach(function (entry) {
      droppedList.appendChild(h('li', {dir: 'auto', text: (entry.title || 'Action') + ': ' + (entry.reason || 'not possible here')}));
    });
    droppedList.hidden = !dropped.length;
    show('preview');
    recount();
    say('');
    var first = itemsList.querySelector('input[type=text], select');
    if (first) first.focus();
  }

  var serial = 0;
  function field(labelText, control, kinds, hint) {
    var id = 'vc-f' + (++serial);
    control.id = id;
    var wrap = h('div', {className: 'vc-field', 'data-for': kinds}, [h('label', {'for': id, text: labelText}), control]);
    if (hint) {
      var note = h('small', {id: id + '-hint', text: hint});
      control.setAttribute('aria-describedby', id + '-hint');
      wrap.appendChild(note);
    }
    return wrap;
  }

  function select(options, value) {
    var node = h('select');
    options.forEach(function (pair) { node.appendChild(h('option', {value: pair[0], text: pair[1]})); });
    node.value = value;
    if (node.value !== value) node.value = options[0][0];
    return node;
  }

  function area(value, rows) {
    var node = h('textarea', {rows: String(rows || 3), dir: 'auto'});
    node.value = value || '';
    return node;
  }

  function input(value, extra) {
    // dir auto: Arabic or Hebrew speech reads right to left in its own field.
    var node = h('input', Object.assign({type: 'text', autocomplete: 'off', dir: 'auto'}, extra || {}));
    node.value = value || '';
    return node;
  }

  // One compact row per item: type and title in view, everything else behind
  // "Details". A script's command stays in view, in the caution colour.
  function row(item, index) {
    if (item.type === 'action') return actionRow(item, index);
    var number = index + 1;
    var type = select(TYPES, item.type);
    type.setAttribute('aria-label', 'Type of item ' + number);
    var keep = h('input', {type: 'checkbox', checked: true});
    keep.checked = true;
    keep.setAttribute('aria-label', 'Create item ' + number);
    keep.title = 'Create this item';
    var storyOptions = [['', 'No story']].concat(stories.map(function (story) { return [story.id, story.id + ' · ' + story.title]; }));
    var defaults = (route && route.defaults) || {};
    var steps = (item.steps || []).map(function (step) { return step.action + ' -> ' + step.expected; }).join('\n');
    var details = area(item.details, 3);
    var detailsLabel = h('label', {text: 'Details'});
    var controls = {
      type: type, keep: keep,
      title: input(item.title, {maxlength: '200', className: 'vc-title'}),
      details: details,
      priority: select(PRIORITY_OPTIONS, item.priority || ''),
      story: select(storyOptions, item.story || (item.type === 'task' || item.type === 'bug' ? defaults.story || '' : '')),
      acceptance: area((item.acceptance || []).join('\n'), 3),
      cards: input((item.cards || []).join(', '), {spellcheck: 'false'}),
      objective: area(item.objective, 2),
      preconditions: area((item.preconditions || []).join('\n'), 2),
      steps: area(steps, 3),
      pass_criteria: area((item.pass_criteria || []).join('\n'), 2),
      cmd: input(item.cmd, {spellcheck: 'false', className: 'vc-mono', maxlength: '2000', dir: 'ltr'}),
      cwd: input(item.cwd, {spellcheck: 'false', placeholder: '.', dir: 'ltr'}),
      side_effects: input(item.side_effects, {maxlength: '500'}),
    };
    controls.title.setAttribute('aria-label', 'Title of item ' + number);
    controls.title.placeholder = 'Title';
    var error = h('p', {className: 'vc-item-error', role: 'alert', hidden: true});
    var more = h('details', {className: 'vc-more'}, [h('summary', {text: 'Details'})]);
    var li = h('li', {className: 'vc-item'}, [
      h('div', {className: 'vc-item-head'}, [keep, type]),
      controls.title,
    ]);
    var caution = h('p', {className: 'vc-caution', 'data-for': 'script',
      text: 'Added to the Run page only; it does not run now. Read the command before you run it there.'});
    li.appendChild(caution);
    li.appendChild(field('Command', controls.cmd, 'script'));
    li.appendChild(error);
    li.appendChild(more);
    var detailsWrap = field('Details', details, 'task bug story note');
    detailsWrap.replaceChild(detailsLabel, detailsWrap.firstChild);
    detailsLabel.setAttribute('for', details.id);
    more.appendChild(detailsWrap);
    more.appendChild(field('Priority', controls.priority, 'task bug story test_scenario'));
    more.appendChild(field('Story', controls.story, 'task bug', stories.length ? '' : 'No open stories on the board.'));
    more.appendChild(field('Acceptance criteria', controls.acceptance, 'story', 'One per line.'));
    more.appendChild(field('Linked cards', controls.cards, 'note', 'Card ids, separated by commas.'));
    more.appendChild(field('Objective', controls.objective, 'test_scenario'));
    more.appendChild(field('Preconditions', controls.preconditions, 'test_scenario', 'One per line.'));
    more.appendChild(field('Steps', controls.steps, 'test_scenario', 'One per line: action -> expected result.'));
    more.appendChild(field('Pass criteria', controls.pass_criteria, 'test_scenario', 'One per line.'));
    more.appendChild(field('Folder', controls.cwd, 'script', 'Relative to the project. Blank means the project root.'));
    more.appendChild(field('Side effects', controls.side_effects, 'script'));
    li._controls = controls;
    li._error = error;
    li._detailsLabel = detailsLabel;
    li._item = item;
    function sync() {
      var kind = type.value;
      Array.prototype.forEach.call(li.querySelectorAll('[data-for]'), function (node) {
        node.hidden = node.getAttribute('data-for').split(' ').indexOf(kind) < 0;
      });
      detailsLabel.textContent = kind === 'bug' ? 'What happens, and what should' : kind === 'note' ? 'Note' : 'Outcome';
      li.classList.toggle('vc-script', kind === 'script');
      li.classList.toggle('vc-off', !keep.checked);
      if ((kind === 'task' || kind === 'bug') && !controls.story.value && defaults.story) controls.story.value = defaults.story;
      if (kind === 'note' && !controls.cards.value && defaults.card) controls.cards.value = defaults.card;
    }
    type.addEventListener('change', function () { sync(); recount(); });
    keep.addEventListener('change', function () { sync(); recount(); });
    sync();
    return li;
  }

  // A suggested change: what it is, on what, and each change as before -> after.
  // The column and the priority can be changed here; the rest is shown as is.
  function actionRow(item, index) {
    var number = index + 1;
    var keep = h('input', {type: 'checkbox', checked: true});
    keep.checked = true;
    keep.setAttribute('aria-label', 'Do change ' + number);
    keep.title = LAST_OPS[item.op] ? 'Open this after the other changes' : 'Make this change';
    var name = OPS[item.op] || 'Change';
    var target = h('p', {className: 'vc-target', dir: 'auto', text: item.summary || item.target || ''});
    var list = h('ul', {className: 'vc-changes'});
    var controls = {keep: keep, type: {value: 'action'}, title: {value: item.title || '', focus: function () { keep.focus(); }}};
    (item.changes || []).forEach(function (change) {
      var label = h('span', {className: 'vc-change-label', text: change.label + ': '});
      var line = h('li', {dir: 'auto'}, [label]);
      var editable = (item.op === 'card.move' && change.field === 'status') || (item.op === 'card.update' && change.field === 'priority');
      if (change.before) {
        line.appendChild(h('span', {className: 'vc-before', text: change.before}));
        line.appendChild(h('span', {className: 'vc-arrow', 'aria-label': 'to', text: ' → '}));
      }
      if (editable) {
        var choice = change.field === 'status' ? select(COLUMNS, item.status) : select(PRIORITY_OPTIONS.slice(1), item.priority);
        choice.setAttribute('aria-label', change.label + ' for change ' + number);
        choice.className = 'vc-after-select';
        controls[change.field] = choice;
        line.appendChild(choice);
      } else {
        line.appendChild(h('span', {className: 'vc-after', text: change.after}));
      }
      list.appendChild(line);
    });
    var error = h('p', {className: 'vc-item-error', role: 'alert', hidden: true});
    var li = h('li', {className: 'vc-item vc-action'}, [
      h('div', {className: 'vc-item-head'}, [keep, h('span', {className: 'vc-op', text: name})]),
      target, list,
      LAST_OPS[item.op] ? h('p', {className: 'vc-later', text: item.op === 'script.open'
        ? 'Opens the Run page with this script selected, after the other changes. It does not run.'
        : 'Opens after the other changes.'}) : null,
      error,
    ]);
    li._controls = controls;
    li._error = error;
    li._item = item;
    keep.addEventListener('change', function () { li.classList.toggle('vc-off', !keep.checked); recount(); });
    return li;
  }

  function lines(value) {
    return String(value || '').split('\n').map(function (line) { return line.trim(); }).filter(Boolean);
  }

  function collect(li) {
    var c = li._controls;
    if (li._item && li._item.type === 'action') {
      var item = li._item;
      // Only the fields the op uses; the server checks every id and value again.
      return {type: 'action', op: item.op, target: item.target, title: item.title || '',
        status: c.status ? c.status.value : item.status || '', priority: c.priority ? c.priority.value : item.priority || '',
        new_title: item.new_title || '', owner: item.owner || '', details: item.details || '', story: item.story || '',
        unlink_story: item.unlink_story === true, cards: item.cards || []};
    }
    return {
      type: c.type.value, title: c.title.value.trim(), details: c.details.value.trim(), priority: c.priority.value,
      story: c.story.value, acceptance: lines(c.acceptance.value),
      cards: c.cards.value.split(/[\s,]+/).map(function (id) { return id.trim().toUpperCase(); }).filter(Boolean),
      objective: c.objective.value.trim(), preconditions: lines(c.preconditions.value),
      steps: lines(c.steps.value).map(function (line) {
        var parts = line.split(/\s*(?:->|→)\s*/);
        return {action: parts[0] || '', expected: parts.slice(1).join(' -> ')};
      }),
      pass_criteria: lines(c.pass_criteria.value), cmd: c.cmd.value.trim(), cwd: c.cwd.value.trim(),
      side_effects: c.side_effects.value.trim(),
    };
  }

  function kept() {
    return Array.prototype.filter.call(itemsList.children, function (li) { return li._controls.keep.checked; });
  }

  function isAction(li) { return !!(li._item && li._item.type === 'action'); }

  function recount() {
    var rows = kept();
    var count = rows.length;
    // With a change in the list the one button reads "Do it".
    createButton.textContent = !count ? 'Nothing to create' : rows.some(isAction) ? 'Do it'
      : 'Create' + (itemsList.children.length > 1 ? ' ' + count : '');
    createButton.disabled = !count || state === 'creating';
  }

  async function createItems() {
    var rows = kept();
    if (!rows.length || state === 'creating') return;
    var items = rows.map(collect);
    var missing = rows.filter(function (li, index) {
      var problem = items[index].title || isAction(li) ? '' : 'Give this item a title.';
      li._error.textContent = problem;
      li._error.hidden = !problem;
      return !!problem;
    });
    if (missing.length) { missing[0]._controls.title.focus(); return; }
    show('creating');
    say(rows.some(isAction) ? 'Doing it…' : 'Creating…');
    var result;
    try {
      var response = await fetch(url('/api/capture/create'), {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({items: items, source: spoken ? 'voice' : 'typed'})});
      result = await response.json().catch(function () { return {}; });
      if (!response.ok || result.error) throw new Error(result.error || 'The console answered ' + response.status);
    } catch (error) {
      show('preview');
      recount();
      say('Nothing was created: ' + error.message + '.', 'error');
      return;
    }
    var done = [], failed = [];
    (result.results || []).forEach(function (entry) {
      var li = rows[entry.index];
      if (!li) return;
      if (entry.ok) { done.push({entry: entry, title: items[entry.index].title}); li.remove(); }
      else if (isAction(li)) { failed.push(li); li._error.textContent = entry.error || 'This change could not be made.'; li._error.hidden = false; }
      else { failed.push(li); li._error.textContent = entry.error || 'This item could not be created.'; li._error.hidden = false; }
    });
    if (done.length) announce(done);
    if (failed.length) {
      show('preview');
      recount();
      say(done.length + ' created; ' + failed.length + ' could not be. Fix ' + (failed.length === 1 ? 'it' : 'them') + ' or leave ' +
        (failed.length === 1 ? 'it' : 'them') + ' out.', 'error');
      previewNote.textContent = 'The items below were not created. Their reasons are shown under each one.';
      failed[0]._controls.title.focus();
      return;
    }
    text.value = '';
    spoken = false;
    itemsList.textContent = '';
    close();
    // Open (a page, card, note or script) goes last, once everything else is done.
    var opening = done.filter(function (made) { return made.entry.open && made.entry.href; })[0];
    if (opening) go(opening.entry.href, done.filter(function (made) { return made !== opening; }));
  }

  function changeText(entry) {
    return (entry.changes || []).map(function (change) {
      return change.label + ': ' + (change.before ? change.before + ' → ' : '') + change.after;
    }).join('; ');
  }

  // One line per result: the id as a link, then what was made or changed.
  function toastLines(done) {
    return done.map(function (made) {
      var entry = made.entry;
      return {id: entry.id, href: entry.href, text: entry.type === 'action'
        ? (OPS[entry.op] || 'Change') + ' · ' + changeText(entry) : TYPE_NAMES[entry.type] + ' · ' + made.title};
    });
  }

  function showToast(title, lines) {
    toastList.textContent = '';
    toast.querySelector('.vc-toast-title').textContent = title;
    lines.forEach(function (line) {
      var link = h('a', {href: url(line.href), text: line.id});
      toastList.appendChild(h('li', {dir: 'auto'}, [link, h('span', {text: ' ' + line.text})]));
    });
    toast.hidden = false;
  }

  function doneTitle(done) {
    var made = done.filter(function (item) { return item.entry.type !== 'action'; }).length;
    var changed = done.length - made;
    return [made ? 'Created ' + made + ' item' + (made === 1 ? '' : 's') : '',
      changed ? (made ? 'made ' : 'Made ') + changed + ' change' + (changed === 1 ? '' : 's') : ''].filter(Boolean).join(', ');
  }

  // Leaves for the page an action opens; what else was done is shown there.
  function go(href, rest) {
    if (rest.length) {
      try { window.sessionStorage.setItem(DONE_KEY, JSON.stringify({title: doneTitle(rest), lines: toastLines(rest)})); } catch (error) { /* shown here only */ }
    }
    var target = new URL(url(href), window.location.href);
    var same = target.pathname === window.location.pathname && target.search === window.location.search;
    window.location.assign(target.href);
    // Only the hash changed (the Run page, already open): load it again so it reads the hash.
    if (same && target.hash) window.location.reload();
  }

  // What was done before an action opened this page.
  function pendingToast() {
    var saved = null;
    try { saved = JSON.parse(window.sessionStorage.getItem(DONE_KEY) || 'null'); window.sessionStorage.removeItem(DONE_KEY); } catch (error) { saved = null; }
    if (!saved || typeof saved.title !== 'string' || !Array.isArray(saved.lines)) return;
    showToast(saved.title, saved.lines.filter(function (line) {
      return line && typeof line.id === 'string' && typeof line.href === 'string' && line.href.charAt(0) === '/' && line.href.charAt(1) !== '/';
    }).map(function (line) { return {id: line.id, href: line.href, text: String(line.text || '')}; }));
  }

  // Note: the words as they are, saved as one note (the open card linked), no assistant.
  async function saveNote() {
    var words = text.value.trim();
    if (!words) { say('Say or type something first.', 'warn'); text.focus(); return; }
    if (state !== 'idle' || testMode || savingNote) return;
    var item = localNote(words, '').items[0];
    savingNote = true;
    text.readOnly = true;
    syncGo();
    say('Saving the note…');
    var result, entry;
    try {
      var response = await fetch(url('/api/capture/create'), {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({items: [item], source: spoken ? 'voice' : 'typed'})});
      result = await response.json().catch(function () { return {}; });
      if (!response.ok || result.error) throw new Error(result.error || 'The console answered ' + response.status);
      entry = (result.results || [])[0] || {};
      if (!entry.ok) throw new Error(entry.error || 'The note could not be saved');
    } catch (error) {
      savingNote = false;
      text.readOnly = false;
      syncGo();
      say('The note was not saved: ' + error.message + '.', 'error');
      text.focus();
      return;
    }
    savingNote = false;
    text.readOnly = false;
    announce([{entry: entry, title: item.title}]);
    text.value = '';
    spoken = false;
    close();
  }

  function announce(done) {
    showToast(doneTitle(done), toastLines(done));
    // The page you are on shows what was just made, as its own refresh would.
    var pages = {task: 'tasks', bug: 'tasks', story: 'tasks', note: 'notes', test_scenario: 'qa', script: 'scripts'};
    var opPages = {'card.move': 'tasks', 'card.update': 'tasks', 'note.link': 'notes'};
    var here = done.some(function (made) {
      return (made.entry.type === 'action' ? opPages[made.entry.op] : pages[made.entry.type]) === PAGE;
    });
    var refresh = document.getElementById('console-refresh');
    if (here && refresh && !refresh.disabled) refresh.click();
    window.dispatchEvent(new CustomEvent('caddie:captured', {detail: done.map(function (made) { return made.entry; })}));
  }

  // --- the page around the button ----------------------------------------------------
  // The assistant dock owns the same corner: the button steps aside while it is
  // open. A Tasks notice in the corner lifts the button above it.
  function watchSurroundings() {
    var dock = document.getElementById('assistant-dock');
    function fromDock() { root.classList.toggle('vc-hidden', !!(dock && !dock.hidden)); }
    if (dock) new MutationObserver(fromDock).observe(dock, {attributes: true, attributeFilter: ['hidden']});
    fromDock();
    var notice = document.getElementById('board-notice');
    if (!notice) return;
    function lift() {
      root.style.removeProperty('--vc-lift');
      if (notice.hidden) return;
      var box = notice.getBoundingClientRect(), mine = fab.getBoundingClientRect();
      if (box.right > mine.left - 8 && box.bottom > mine.top - 8) {
        root.style.setProperty('--vc-lift', Math.ceil(window.innerHeight - box.top + 8 - (window.innerHeight - mine.bottom)) + 'px');
      }
    }
    new MutationObserver(lift).observe(notice, {attributes: true, attributeFilter: ['hidden'], childList: true, subtree: true, characterData: true});
    window.addEventListener('resize', lift);
    lift();
  }

  // --- keyboard ------------------------------------------------------------------------
  // Start over (Space twice): everything in the box goes, any listening,
  // transcription, polishing or sorting is dropped (late answers are ignored),
  // and a fresh listening session starts.
  function startOver() {
    nextAfterStop = false;
    stopEverything();
    if (call || source) cancelCall();
    job += 1;
    polishing = null;
    answerOffer(false);
    route = null;
    itemsList.textContent = '';
    text.value = '';
    spoken = false;
    sourceBefore = null;
    setSource('');
    if (!isOpen()) open();
    show('idle');
    lead = 'Started over.';
    startListening();
    lead = '';
  }

  // Space keeps its own job wherever it has one: typing, pressing a control,
  // another dialog, an input method composing.
  var SPACE_CONTROLS = 'input, textarea, select, button, summary, a[href], area[href], iframe, ' +
    'audio[controls], video[controls], [contenteditable]:not([contenteditable="false"]), ' +
    '[role=button], [role=link], [role=checkbox], [role=radio], [role=switch], [role=tab], [role=menuitem], ' +
    '[role=menuitemcheckbox], [role=menuitemradio], [role=option], [role=treeitem], [role=gridcell], [role=slider], ' +
    '[role=spinbutton], [role=textbox], [role=searchbox], [role=combobox], [role=listbox], [tabindex]:not([tabindex="-1"])';
  // Another dialog or overlay is open (and shown): Space belongs to it. The
  // Run page's report sheet and the assistant dock count too.
  var OVERLAYS = 'dialog[open], [role=dialog], [role=alertdialog], [aria-modal=true], #sheet, #assistant-dock';
  var spaceAt = 0;         // when the last Space voice answered was pressed
  var spaceHeld = false;   // that Space is still down: its repeats and keyup are ours

  function overlay() {
    try {
      return Array.prototype.some.call(document.querySelectorAll(OVERLAYS), function (node) {
        if (node === panel || node.hidden) return false;
        return node.checkVisibility ? node.checkVisibility() : node.getClientRects().length > 0;
      });
    } catch (error) { return false; }
  }

  function spaceControl(target) {
    if (!target || target === document.body || target === document.documentElement || !target.closest) return false;
    if (target.isContentEditable) return true;
    try { return !!target.closest(SPACE_CONTROLS); } catch (error) { return true; }
  }

  // Whether this Space is voice's: the corner button; anything in the panel
  // except its text box while it can be typed in (idle), and even there right
  // after a Space voice acted on (that Space moved focus there); or a page
  // spot that gives Space no job. Enter still presses the panel's buttons.
  function spaceIsOurs(target, again) {
    if (target === fab || (fab && fab.contains(target))) return true;
    if (panel && panel.contains(target)) return !(state === 'idle' && target === text && !text.readOnly) || again;
    return !spaceControl(target);
  }

  // After a Space start the focus is on the stop button, so what a screen
  // reader announces matches what the next Space does.
  function focusMic() {
    if (isOpen() && micButton && !micButton.hidden) micButton.focus();
  }

  function onSpace(event) {
    if (event.repeat) { if (spaceHeld) { event.preventDefault(); event.stopPropagation(); } return; }
    spaceHeld = false;
    if (!prefs().space || event.defaultPrevented || event.isComposing || event.keyCode === 229) return;
    if (!fab || micReason() || overlay()) return;
    if (state === 'preview' || state === 'creating') return;
    var now = Date.now();
    var again = !!spaceAt && now - spaceAt <= DOUBLE_MS;
    if (!spaceIsOurs(event.target, again)) return;
    if (again) {
      spaceAt = 0;
      act(event);
      debug('space twice: start over');
      startOver();
      focusMic();
      return;
    }
    spaceAt = now;
    act(event);
    // Transcribing, polishing (or its download offer) or sorting: one Space
    // only waits for a second one, which starts over. It presses no panel
    // button and the page does not scroll under the panel.
    if (isOpen() && state !== 'idle' && state !== 'recording') return;
    var starting = !isOpen() || state === 'idle';
    toggle();
    if (starting) focusMic();
  }

  function act(event) {
    event.preventDefault();
    event.stopPropagation();
    spaceHeld = true;
  }

  window.addEventListener('blur', function () { spaceHeld = false; });
  // A button under a Space voice used would also click on keyup.
  document.addEventListener('keyup', function (event) {
    if (event.code !== 'Space' && event.key !== ' ') return;
    if (!spaceHeld) return;
    spaceHeld = false;
    event.preventDefault();
    event.stopPropagation();
  }, true);

  document.addEventListener('keydown', function (event) {
    if (event.code === 'Space' && event.ctrlKey && event.shiftKey && !event.altKey && !event.metaKey) {
      if (event.repeat) { event.preventDefault(); return; }
      event.preventDefault();
      event.stopPropagation();
      toggle();
      return;
    }
    var plain = !event.ctrlKey && !event.shiftKey && !event.altKey && !event.metaKey;
    var space = event.key === ' ' || event.code === 'Space';
    if (plain && counting() && (event.key === 'Escape' || (space && !event.repeat && !event.isComposing && spaceIsOurs(event.target, false)))) {
      event.preventDefault();
      event.stopPropagation();
      if (space) spaceHeld = true;   // its keyup must not press the button under it
      holdAuto();
      return;
    }
    if (space && plain) {
      onSpace(event);
      return;
    }
    if (event.key !== 'Escape' || !isOpen()) return;
    // The shared confirmation dialog answers its own Esc.
    if (document.querySelector('.caddie-confirm[open]')) return;
    if (panel.contains(document.activeElement) || busy()) {
      event.preventDefault();
      event.stopPropagation();
      escape();
    }
  }, true);

  window.CaddieVoice = Object.freeze({
    prefs: prefs,
    setPrefs: setPrefs,
    shortcut: SHORTCUT,
    privacy: PRIVACY,
    live: function () { return !!Recognition(); },
    language: language,
    available: function () { return micReason(); },
    open: function (options) { testMode = !!(options && options.test); open(); show('idle'); if (testMode) say('Record a test: nothing is sent to the assistant.'); text.focus(); },
    test: function () { if (isOpen()) close(); toggle({test: true}); },
  });

  if (document.body) build(); else document.addEventListener('DOMContentLoaded', build);
})();
