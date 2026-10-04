// Caddie confirmation dialog: one shared, promise-based replacement for the
// browser's native confirm, prompt and alert popups.
//
//   const ok = await CaddieConfirm.ask({
//     title: 'Run "Tests"?',            // required; the dialog's accessible name
//     message: 'Runs the suite.',       // string or array of strings, one paragraph each
//     tag: 'Production',                // optional small label above the title
//     tagLabel: 'Environment',          // optional spoken prefix for the tag
//     detail: 'make test',              // optional monospace block that wraps and scrolls
//     confirmLabel: 'Run',              // default "Confirm"
//     cancelLabel: 'Cancel',            // default "Cancel"
//     tone: 'default' | 'caution' | 'danger',
//     focus: 'confirm' | 'cancel',      // default: cancel for caution/danger, else confirm
//     returnFocus: element | () => element,   // optional; default is the focused element when ask() was called
//   });
//
//   const name = await CaddieConfirm.prompt({
//     title: 'Name this run', label: 'Run name', value: '2026-10-04 round', placeholder: '',
//     validate: value => value ? '' : 'Give the run a name.',   // a message refuses; falsy accepts
//     confirmLabel: 'Create run', cancelLabel: 'Cancel', message, tone, returnFocus,
//   });                                // string (trimmed) or null
//
//   await CaddieConfirm.notify({title: 'Could not save T-0001', message: 'Why.', buttonLabel: 'OK'});
//
// CaddieConfirm.ask resolves true only for the primary button; Cancel, Escape and a click on
// the backdrop resolve false. CaddieConfirm.prompt resolves the validated, trimmed text from
// the primary button or Enter in the field, and null otherwise. CaddieConfirm.notify has one
// button and always resolves undefined. Every string is written with
// textContent, so project derived text is never parsed as markup. One dialog is
// open at a time; further calls wait and open when the previous one has been
// answered. The promises never reject, and nothing is accepted without a
// deliberate press: a browser without <dialog> declines.
//
// Guards against a gesture that began before the dialog: for 300ms after it
// opens the primary button, Enter in the field and a backdrop click do nothing;
// auto-repeat of Enter/Space never activates anything while it is open, nor on
// the trigger focus returns to until the key is released; and for 300ms after
// it closes, clicks outside any dialog are swallowed.
(function () {
  'use strict';
  var TONES = {'default': 1, caution: 1, danger: 1};
  var queue = Promise.resolve();
  var serial = 0;
  var GUARD_MS = 300;
  var HELD_MS = 10000;
  var ACTIVATABLE = 'button,a[href],summary,[role="button"],input[type="button"],input[type="submit"],input[type="checkbox"],input[type="radio"]';

  function isActivationKey(event) { return event.key === 'Enter' || event.key === ' '; }

  // After a dialog closes, the tail of the same gesture must not reach what was
  // underneath it: the second click of a double-click, or a key still held down
  // that auto-repeats into the trigger focus returns to.
  var heldShield = null;
  function shieldGesture() {
    var until = Date.now() + GUARD_MS;
    var types = ['pointerdown', 'mousedown', 'mouseup', 'pointerup', 'click', 'dblclick'];
    function swallow(event) {
      if (Date.now() > until) { stop(); return; }
      if (event.target && event.target.closest && event.target.closest('.caddie-confirm')) return;
      event.preventDefault();
      event.stopImmediatePropagation();
    }
    function stop() { types.forEach(function (type) { window.removeEventListener(type, swallow, true); }); }
    types.forEach(function (type) { window.addEventListener(type, swallow, true); });
    setTimeout(stop, GUARD_MS + 20);

    if (heldShield) return;
    var timer;
    function keydown(event) {
      if (!event.repeat || !isActivationKey(event)) return;
      if (event.target && event.target.closest && event.target.closest(ACTIVATABLE)) {
        event.preventDefault();
        event.stopImmediatePropagation();
      }
    }
    function keyup(event) { if (isActivationKey(event)) end(); }
    function end() {
      clearTimeout(timer);
      window.removeEventListener('keydown', keydown, true);
      window.removeEventListener('keyup', keyup, true);
      heldShield = null;
    }
    heldShield = end;
    window.addEventListener('keydown', keydown, true);
    window.addEventListener('keyup', keyup, true);
    timer = setTimeout(end, HELD_MS);
  }

  function text(value) { return value == null ? '' : String(value); }

  function node(tag, className, content) {
    var element = document.createElement(tag);
    if (className) element.className = className;
    if (content != null) element.textContent = text(content);
    return element;
  }

  function visible(element) {
    return !!element && element.isConnected && !element.disabled && !element.hidden &&
      !!(element.offsetWidth || element.offsetHeight || element.getClientRects().length);
  }

  // Puts focus back where the question came from. The trigger can be disabled
  // while its own handler is still waiting for the answer (the page's Refresh
  // control is), so a disabled trigger is retried for a moment after the
  // handler has finished and re-enabled it.
  function restoreFocus(opener, preferred, attempt) {
    var target = null;
    try { target = typeof preferred === 'function' ? preferred() : preferred; } catch (error) { target = null; }
    if (!(target && target.isConnected)) target = opener;
    if (!target || !target.isConnected || typeof target.focus !== 'function') return;
    if (visible(target)) {
      try { target.focus({preventScroll: true}); } catch (error) { target.focus(); }
    } else if (target.disabled && (attempt || 0) < 10) {
      setTimeout(function () { restoreFocus(opener, preferred, (attempt || 0) + 1); }, 40);
    } else if (opener && opener !== target && visible(opener)) {
      opener.focus();
    }
  }

  // kind: 'ask' (true/false), 'prompt' (string/null) or 'notify' (one button).
  function show(kind, options, opener) {
    var cancelValue = kind === 'ask' ? false : kind === 'prompt' ? null : undefined;
    return new Promise(function (resolve) {
      if (typeof HTMLDialogElement !== 'function' || !document.body) { resolve(cancelValue); return; }
      var id = 'caddie-confirm-' + (++serial);
      var tone = TONES[options.tone] ? options.tone : (kind === 'notify' ? 'caution' : 'default');
      var messages = (Array.isArray(options.message) ? options.message : [options.message])
        .map(text).filter(function (line) { return line !== ''; });

      var root = node('dialog', 'caddie-confirm');
      root.dataset.tone = tone;
      root.setAttribute('role', tone === 'default' ? 'dialog' : 'alertdialog');
      var panel = root.appendChild(node('div', 'cc-panel'));
      var body = panel.appendChild(node('div', 'cc-body'));

      var describedBy = [];
      if (options.tag) {
        var tag = body.appendChild(node('p', 'cc-tag'));
        tag.id = id + '-tag';
        if (options.tagLabel) tag.appendChild(node('span', 'cc-vh', options.tagLabel + ': '));
        tag.appendChild(document.createTextNode(text(options.tag)));
        describedBy.push(tag.id);
      }
      var title = body.appendChild(node('h2', 'cc-title', options.title));
      title.id = id + '-title';
      root.setAttribute('aria-labelledby', title.id);
      messages.forEach(function (line, index) {
        var paragraph = body.appendChild(node('p', 'cc-message', line));
        paragraph.id = id + '-message' + (index ? '-' + index : '');
        describedBy.push(paragraph.id);
      });
      var detail = null;
      if (options.detail != null && text(options.detail) !== '') {
        detail = body.appendChild(node('pre', 'cc-detail', options.detail));
        detail.id = id + '-detail';
        detail.setAttribute('role', 'group');
        detail.setAttribute('aria-label', 'Command');
        if (!messages.length && !options.tag) describedBy.push(detail.id);
      }
      var input = null, problem = null;
      if (kind === 'prompt') {
        var field = body.appendChild(node('div', 'cc-field'));
        var label = field.appendChild(node('label', 'cc-label', options.label || options.title));
        input = field.appendChild(node('input', 'cc-input'));
        input.id = id + '-input';
        label.htmlFor = input.id;
        input.type = 'text';
        input.value = text(options.value);
        input.placeholder = text(options.placeholder);
        input.autocomplete = 'off';
        input.spellcheck = false;
        problem = field.appendChild(node('p', 'cc-error'));
        problem.id = id + '-error';
        problem.setAttribute('role', 'alert');
        problem.hidden = true;
        input.addEventListener('input', function () {
          problem.hidden = true;
          input.removeAttribute('aria-invalid');
          input.removeAttribute('aria-describedby');
        });
      }
      if (describedBy.length) root.setAttribute('aria-describedby', describedBy.join(' '));

      var actions = panel.appendChild(node('div', 'cc-actions'));
      var cancel = null;
      if (kind !== 'notify') {
        cancel = actions.appendChild(node('button', 'cc-btn cc-cancel', options.cancelLabel || 'Cancel'));
        cancel.type = 'button';
      }
      var primary = actions.appendChild(node('button', 'cc-btn cc-confirm',
        (kind === 'notify' ? options.buttonLabel : options.confirmLabel) || (kind === 'notify' ? 'OK' : 'Confirm')));
      primary.type = 'button';

      var finished = false;
      var openedAt = Infinity;
      function guarded() { return Date.now() - openedAt < GUARD_MS; }

      function finish(result) {
        if (finished) return;
        finished = true;
        root.removeEventListener('keydown', onKey, true);
        try { if (root.open) root.close(); } catch (error) { /* already closed */ }
        root.remove();
        shieldGesture();
        restoreFocus(opener, options.returnFocus);
        resolve(result);
      }

      function submit() {
        if (guarded()) return;
        var value = input.value.trim();
        var refusal = '';
        try { refusal = options.validate ? options.validate(value) : ''; } catch (error) { refusal = 'That value is not accepted.'; }
        if (typeof refusal === 'string' && refusal) {
          problem.textContent = refusal;
          problem.hidden = false;
          input.setAttribute('aria-invalid', 'true');
          input.setAttribute('aria-describedby', problem.id);
          input.focus();
          return;
        }
        finish(value);
      }

      function onKey(event) {
        // A key still held down from the press that opened the dialog repeats
        // into it; auto-repeat must never activate a button or submit.
        if (event.repeat && isActivationKey(event)) { event.preventDefault(); return; }
        if (input && event.key === 'Enter' && event.target === input && !event.isComposing) {
          event.preventDefault();
          submit();
          return;
        }
        if (event.key !== 'Tab') return;
        var stops = [input, detail, cancel, primary].filter(function (item) { return item && item.tabIndex >= 0 && visible(item); });
        var first = stops[0], last = stops[stops.length - 1];
        var active = document.activeElement;
        if (!root.contains(active)) { event.preventDefault(); first.focus(); }
        else if (event.shiftKey && active === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && active === last) { event.preventDefault(); first.focus(); }
      }

      function focusFirst() {
        if (input) { input.focus(); input.select(); return; }
        var wantsConfirm = kind === 'notify' || (options.focus ? options.focus === 'confirm' : tone === 'default');
        (wantsConfirm ? primary : cancel).focus();
      }

      var pressedOnBackdrop = false;
      root.addEventListener('keydown', onKey, true);
      // Escape: the browser's own close would skip our cleanup order.
      root.addEventListener('cancel', function (event) { event.preventDefault(); finish(cancelValue); });
      root.addEventListener('close', function () { finish(cancelValue); });
      root.addEventListener('pointerdown', function (event) { pressedOnBackdrop = event.target === root; });
      root.addEventListener('click', function (event) {
        // The backdrop is the dialog box itself; the panel fills everything else.
        // A press that started inside the panel and ended outside is not a
        // dismissal, and neither is the second click of the double-click that
        // opened the dialog.
        if (event.target === root && pressedOnBackdrop) {
          if (!guarded()) finish(cancelValue);
          else focusFirst();   // the ignored click took focus off the dialog's controls
        }
        pressedOnBackdrop = false;
      });
      if (cancel) cancel.addEventListener('click', function () { finish(cancelValue); });
      primary.addEventListener('click', function () {
        // A click this soon after opening is a gesture that began before the
        // dialog (a held key, a double-click), not a decision.
        if (guarded()) return;
        if (kind === 'prompt') submit();
        else finish(kind === 'ask' ? true : undefined);
      });

      document.body.appendChild(root);
      try { root.showModal(); } catch (error) { finish(cancelValue); return; }
      openedAt = Date.now();
      // Keyboard users can only scroll a long command if it can take focus, so
      // it becomes a tab stop only when it actually overflows.
      if (detail && detail.scrollHeight > detail.clientHeight) detail.tabIndex = 0;
      focusFirst();
    });
  }

  function enqueue(kind, options) {
    var settings = options && typeof options === 'object' ? options : {title: options};
    var opener = document.activeElement;
    var run = queue.then(function () { return show(kind, settings, opener); });
    queue = run.catch(function () { return false; });
    return run.catch(function () { return kind === 'ask' ? false : kind === 'prompt' ? null : undefined; });
  }

  window.CaddieConfirm = Object.freeze({
    ask: function (options) { return enqueue('ask', options); },
    prompt: function (options) { return enqueue('prompt', options); },
    notify: function (options) { return enqueue('notify', options); }
  });
})();
