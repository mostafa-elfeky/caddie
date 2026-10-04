// Caddie confirmation dialog: one shared, promise-based replacement for the
// browser's native confirmation popup.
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
// Resolves true only for the primary button. Cancel, Escape and a click on the
// backdrop resolve false. Every string is written with textContent, so project
// derived text is never parsed as markup. One dialog is open at a time; a
// further ask() waits and opens when the previous one has been answered. The
// promise never rejects and never resolves true without a click on the primary
// button, so a browser without <dialog> declines rather than proceeding.
(function () {
  'use strict';
  var TONES = {'default': 1, caution: 1, danger: 1};
  var queue = Promise.resolve();
  var serial = 0;

  var GUARD_MS = 300;

  // After a dialog closes, the tail of the same gesture (the second click of a
  // double-click) must not land on whatever was underneath it.
  function shieldClicks() {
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

  function show(options, opener) {
    return new Promise(function (resolve) {
      if (typeof HTMLDialogElement !== 'function' || !document.body) { resolve(false); return; }
      var id = 'caddie-confirm-' + (++serial);
      var tone = TONES[options.tone] ? options.tone : 'default';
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
      if (describedBy.length) root.setAttribute('aria-describedby', describedBy.join(' '));

      var actions = panel.appendChild(node('div', 'cc-actions'));
      var cancel = actions.appendChild(node('button', 'cc-btn cc-cancel', options.cancelLabel || 'Cancel'));
      var primary = actions.appendChild(node('button', 'cc-btn cc-confirm', options.confirmLabel || 'Confirm'));
      cancel.type = 'button';
      primary.type = 'button';

      var finished = false;
      function finish(result) {
        if (finished) return;
        finished = true;
        root.removeEventListener('keydown', onKey, true);
        try { if (root.open) root.close(); } catch (error) { /* already closed */ }
        root.remove();
        shieldClicks();
        restoreFocus(opener, options.returnFocus);
        resolve(result);
      }

      function onKey(event) {
        // A key still held down from the press that opened the dialog repeats
        // into it; auto-repeat must never activate a button.
        if (event.repeat && (event.key === 'Enter' || event.key === ' ')) { event.preventDefault(); return; }
        if (event.key !== 'Tab') return;
        var stops = [detail, cancel, primary].filter(function (item) { return item && item.tabIndex >= 0 && visible(item); });
        var first = stops[0], last = stops[stops.length - 1];
        var active = document.activeElement;
        if (!root.contains(active)) { event.preventDefault(); first.focus(); }
        else if (event.shiftKey && active === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && active === last) { event.preventDefault(); first.focus(); }
      }

      var pressedOnBackdrop = false;
      root.addEventListener('keydown', onKey, true);
      // Escape: the browser's own close would skip our cleanup order.
      root.addEventListener('cancel', function (event) { event.preventDefault(); finish(false); });
      root.addEventListener('close', function () { finish(false); });
      root.addEventListener('pointerdown', function (event) { pressedOnBackdrop = event.target === root; });
      root.addEventListener('click', function (event) {
        // The backdrop is the dialog box itself; the panel fills everything else.
        // A press that started inside the panel and ended outside is not a dismissal.
        if (event.target === root && pressedOnBackdrop) finish(false);
        pressedOnBackdrop = false;
      });
      cancel.addEventListener('click', function () { finish(false); });
      var openedAt = Infinity;
      primary.addEventListener('click', function () {
        // A click this soon after opening is a gesture that began before the
        // dialog (a held key, a double-click), not a decision.
        if (Date.now() - openedAt < GUARD_MS) return;
        finish(true);
      });

      document.body.appendChild(root);
      try { root.showModal(); } catch (error) { finish(false); return; }
      openedAt = Date.now();
      // Keyboard users can only scroll a long command if it can take focus, so
      // it becomes a tab stop only when it actually overflows.
      if (detail && detail.scrollHeight > detail.clientHeight) detail.tabIndex = 0;
      var wantsConfirm = options.focus ? options.focus === 'confirm' : tone === 'default';
      (wantsConfirm ? primary : cancel).focus();
    });
  }

  function ask(options) {
    var settings = options && typeof options === 'object' ? options : {title: options};
    var opener = document.activeElement;
    var run = queue.then(function () { return show(settings, opener); });
    queue = run.catch(function () { return false; });
    return run.catch(function () { return false; });
  }

  window.CaddieConfirm = Object.freeze({ask: ask});
})();
