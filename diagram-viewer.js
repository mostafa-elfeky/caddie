(function () {
  'use strict';

  const MIN_SCALE = .1, MAX_SCALE = 4, PAN_STEP = 42, DRAG_THRESHOLD = 6;
  let dialog, viewport, content, titleNode, levelNode, opener = null;
  let natural = {width: 1, height: 1}, scale = 1, x = 0, y = 0;
  let drag = null, suppressClick = false;
  const pointers = new Map();

  function clamp(value, low, high) { return Math.max(low, Math.min(high, value)); }
  function clampPosition() {
    const width = natural.width * scale, height = natural.height * scale;
    const keep = 64, vw = viewport.clientWidth, vh = viewport.clientHeight;
    x = width <= vw ? (vw - width) / 2 : clamp(x, keep - width, vw - keep);
    y = height <= vh ? (vh - height) / 2 : clamp(y, keep - height, vh - keep);
  }
  function paint() {
    clampPosition();
    content.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
    levelNode.textContent = `${Math.round(scale * 100)}%`;
  }
  function setScale(next, point) {
    next = clamp(next, MIN_SCALE, MAX_SCALE);
    const focus = point || {x: viewport.clientWidth / 2, y: viewport.clientHeight / 2};
    const localX = (focus.x - x) / scale, localY = (focus.y - y) / scale;
    x = focus.x - localX * next; y = focus.y - localY * next; scale = next;
    paint();
  }
  function fit() {
    scale = clamp(Math.min(viewport.clientWidth / natural.width,
      viewport.clientHeight / natural.height), MIN_SCALE, MAX_SCALE);
    x = (viewport.clientWidth - natural.width * scale) / 2;
    y = (viewport.clientHeight - natural.height * scale) / 2;
    paint();
  }
  function reset() { scale = 1; x = 0; y = 0; paint(); }
  function dimensions(element) {
    if (element instanceof SVGElement && element.viewBox && element.viewBox.baseVal.width) {
      return {width: element.viewBox.baseVal.width, height: element.viewBox.baseVal.height};
    }
    if (element instanceof HTMLImageElement && element.naturalWidth) {
      return {width: element.naturalWidth, height: element.naturalHeight};
    }
    const box = element.getBoundingClientRect();
    return {width: Math.max(1, box.width), height: Math.max(1, box.height)};
  }
  function escapePattern(value) { return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
  function idRewriter(ids) {
    const ordered = [...ids.keys()].sort((a, b) => b.length - a.length);
    if (!ordered.length) return value => value;
    const pattern = new RegExp(`#(${ordered.map(escapePattern).join('|')})(?![-\\w])`, 'g');
    return value => value.replace(pattern, (match, id) => `#${ids.get(id)}`);
  }
  function readonlyClone(element) {
    const clone = element.cloneNode(true);
    clone.setAttribute('inert', '');
    const suffix = `viewer-${Date.now()}-`, ids = new Map();
    const identified = [clone, ...clone.querySelectorAll('[id]')];
    identified.forEach((node, index) => {
      const old = node.id, replacement = suffix + old;
      if (old) ids.set(old, replacement);
      node.id = old ? replacement : `${suffix}root-${index}`;
    });
    const rewrite = idRewriter(ids);
    [clone, ...clone.querySelectorAll('*')].forEach(node => {
      for (const attribute of [...node.attributes]) {
        const value = rewrite(attribute.value);
        if (value !== attribute.value) node.setAttribute(attribute.name, value);
      }
    });
    clone.querySelectorAll('style').forEach(node => { node.textContent = rewrite(node.textContent); });
    clone.querySelectorAll('a, button, [tabindex]').forEach(node => {
      node.removeAttribute('href'); node.removeAttribute('target'); node.removeAttribute('tabindex');
    });
    return clone;
  }
  function scopeClasses(value) { return String(value || '').split(/\s+/).filter(Boolean); }
  function cloneWrapper(clone, scopeClass) {
    const wrapper = document.createElement('div');
    wrapper.className = 'diagram-viewer-clone';
    wrapper.classList.add(...scopeClasses(scopeClass));
    wrapper.append(clone);
    return wrapper;
  }
  function open(element, title, control, options) {
    ensure();
    opener = control;
    natural = dimensions(element);
    const clone = readonlyClone(element);
    content.style.width = `${natural.width}px`;
    content.style.height = `${natural.height}px`;
    content.replaceChildren(cloneWrapper(clone, options.scopeClass));
    titleNode.textContent = title;
    dialog.showModal();
    document.body.classList.add('diagram-viewer-showing');
    requestAnimationFrame(() => { fit(); viewport.focus(); });
  }
  function close() { if (dialog && dialog.open) dialog.close(); }
  function ensure() {
    if (dialog) return dialog;
    dialog = document.createElement('dialog');
    dialog.className = 'diagram-viewer';
    dialog.setAttribute('aria-labelledby', 'diagram-viewer-title');
    dialog.innerHTML = `<div class="diagram-viewer-shell">
      <header class="diagram-viewer-head">
        <h2 class="diagram-viewer-title" id="diagram-viewer-title"></h2>
        <div class="diagram-viewer-tools" aria-label="Diagram view controls">
          <button type="button" data-viewer="out" aria-label="Zoom out">−</button>
          <span class="diagram-viewer-level" aria-live="polite">100%</span>
          <button type="button" data-viewer="in" aria-label="Zoom in">+</button>
          <button type="button" data-viewer="fit">Fit</button>
          <button type="button" data-viewer="reset">100%</button>
          <button type="button" class="diagram-viewer-close" data-viewer="close">Close</button>
        </div>
      </header>
      <div class="diagram-viewer-viewport" tabindex="0" aria-label="Pan and zoom diagram">
        <div class="diagram-viewer-content"></div>
      </div>
    </div>`;
    document.body.append(dialog);
    viewport = dialog.querySelector('.diagram-viewer-viewport');
    content = dialog.querySelector('.diagram-viewer-content');
    titleNode = dialog.querySelector('.diagram-viewer-title');
    levelNode = dialog.querySelector('.diagram-viewer-level');
    dialog.addEventListener('close', () => {
      document.body.classList.remove('diagram-viewer-showing');
      content.replaceChildren();
      const returnTo = opener; opener = null; returnTo?.focus();
    });
    dialog.addEventListener('cancel', event => { event.preventDefault(); close(); });
    dialog.addEventListener('click', event => {
      const action = event.target.closest('[data-viewer]')?.dataset.viewer;
      if (action === 'in') setScale(scale * 1.2);
      else if (action === 'out') setScale(scale / 1.2);
      else if (action === 'fit') fit();
      else if (action === 'reset') reset();
      else if (action === 'close') close();
    });
    dialog.addEventListener('keydown', event => {
      if (event.key === 'Escape') { event.preventDefault(); close(); return; }
      if (event.key === '+' || event.key === '=') { event.preventDefault(); setScale(scale * 1.2); }
      else if (event.key === '-') { event.preventDefault(); setScale(scale / 1.2); }
      else if (event.key === '0') { event.preventDefault(); fit(); }
      else if (event.key.startsWith('Arrow')) {
        event.preventDefault();
        if (event.key === 'ArrowLeft') x += PAN_STEP;
        if (event.key === 'ArrowRight') x -= PAN_STEP;
        if (event.key === 'ArrowUp') y += PAN_STEP;
        if (event.key === 'ArrowDown') y -= PAN_STEP;
        paint();
      }
    });
    viewport.addEventListener('wheel', event => {
      event.preventDefault();
      const box = viewport.getBoundingClientRect();
      setScale(scale * (event.deltaY < 0 ? 1.12 : 1 / 1.12),
        {x: event.clientX - box.left, y: event.clientY - box.top});
    }, {passive: false});
    viewport.addEventListener('pointerdown', event => {
      pointers.set(event.pointerId, {x: event.clientX, y: event.clientY});
      viewport.setPointerCapture(event.pointerId);
      if (pointers.size === 1) drag = {x: event.clientX, y: event.clientY, ox: x, oy: y, moved: false};
      if (pointers.size === 2) {
        const points = [...pointers.values()];
        drag = {distance: Math.hypot(points[1].x - points[0].x, points[1].y - points[0].y), scale};
      }
    });
    viewport.addEventListener('pointermove', event => {
      if (!pointers.has(event.pointerId)) return;
      pointers.set(event.pointerId, {x: event.clientX, y: event.clientY});
      if (pointers.size === 2) {
        const points = [...pointers.values()], box = viewport.getBoundingClientRect();
        const distance = Math.hypot(points[1].x - points[0].x, points[1].y - points[0].y);
        const centre = {x: (points[0].x + points[1].x) / 2 - box.left,
          y: (points[0].y + points[1].y) / 2 - box.top};
        if (drag && drag.distance) setScale(drag.scale * distance / drag.distance, centre);
        suppressClick = true; viewport.classList.add('is-dragging'); return;
      }
      if (!drag || drag.distance) return;
      const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
      if (Math.hypot(dx, dy) > DRAG_THRESHOLD) drag.moved = true;
      if (drag.moved) { x = drag.ox + dx; y = drag.oy + dy; suppressClick = true; viewport.classList.add('is-dragging'); paint(); }
    });
    function endPointer(event) {
      pointers.delete(event.pointerId);
      viewport.classList.remove('is-dragging');
      if (!pointers.size) drag = null;
    }
    viewport.addEventListener('pointerup', endPointer);
    viewport.addEventListener('pointercancel', endPointer);
    viewport.addEventListener('click', event => {
      if (!suppressClick) return;
      event.preventDefault(); event.stopImmediatePropagation(); suppressClick = false;
    }, true);
    window.addEventListener('resize', () => { if (dialog.open) paint(); });
    return dialog;
  }
  function attach(element, title, options = {}) {
    if (!element || !element.parentElement) return null;
    const host = element.parentElement;
    host.classList.add('diagram-viewer-source');
    let control = [...host.children].find(child => child.classList?.contains('diagram-viewer-open'));
    if (!control) {
      control = document.createElement('button');
      control.type = 'button'; control.className = 'diagram-viewer-open';
      host.append(control);
    }
    const label = `Open ${title} in diagram viewer`;
    control.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M8 3H3v5M16 3h5v5M8 21H3v-5M16 21h5v-5" /></svg>';
    control.setAttribute('aria-label', label);
    control.title = label;
    control.onclick = () => open(element, title, control, options);
    return control;
  }
  window.DiagramViewer = Object.freeze({attach});
}());
