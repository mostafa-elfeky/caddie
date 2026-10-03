/* Shared by the project list and the project switcher. Browsing never adds a project. */
(function () {
  let dialog, current, target, nameTarget, trigger, sequence = 0;
  let locationInput, list, status, up, select, shortcuts;
  function message(text, error) {
    status.textContent = text;
    status.classList.toggle('error', Boolean(error));
  }
  function create() {
    dialog = document.createElement('dialog');
    dialog.className = 'folder-browser';
    dialog.setAttribute('aria-labelledby', 'folder-browser-title');
    dialog.innerHTML = '<h2 id="folder-browser-title">Choose project folder</h2>' +
      '<nav class="folder-shortcuts" aria-label="Folder shortcuts"></nav>' +
      '<form class="folder-location"><label for="folder-browser-location">Current folder</label>' +
      '<div class="folder-location-row"><button type="button" class="folder-up">Up</button>' +
      '<input id="folder-browser-location" autocomplete="off" spellcheck="false"><button type="submit">Go</button></div></form>' +
      '<p class="folder-message" role="status" aria-live="polite"></p>' +
      '<ul class="folder-list" aria-label="Folders"></ul>' +
      '<div class="folder-actions"><button type="button" class="folder-cancel">Cancel</button>' +
      '<button type="button" class="folder-select" disabled>Use this folder</button></div>';
    document.body.append(dialog);
    locationInput = dialog.querySelector('input'); list = dialog.querySelector('.folder-list');
    status = dialog.querySelector('.folder-message'); up = dialog.querySelector('.folder-up');
    select = dialog.querySelector('.folder-select'); shortcuts = dialog.querySelector('.folder-shortcuts');
    const home = document.createElement('button'); home.type = 'button'; home.textContent = 'Home';
    home.addEventListener('click', () => load('')); shortcuts.append(home);
    dialog.querySelector('form').addEventListener('submit', event => { event.preventDefault(); load(locationInput.value); });
    up.addEventListener('click', () => { if (current && current.parent) load(current.parent); });
    dialog.querySelector('.folder-cancel').addEventListener('click', () => dialog.close());
    dialog.addEventListener('close', () => { sequence++; if (trigger) trigger.focus(); });
    select.addEventListener('click', () => {
      if (!current || select.disabled) return;
      target.value = current.path;
      target.dispatchEvent(new Event('input', {bubbles: true}));
      if (nameTarget && !nameTarget.value.trim()) {
        nameTarget.value = current.name;
        nameTarget.dispatchEvent(new Event('input', {bubbles: true}));
      }
      dialog.close();
    });
  }
  async function load(path) {
    const request = ++sequence;
    current = null; select.disabled = true; up.disabled = true; list.replaceChildren();
    message('Loading folders…');
    try {
      const response = await fetch('/api/folders?' + new URLSearchParams({path: path || ''}));
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Could not open this folder. Try another path.');
      if (request !== sequence || !dialog.open) return;
      current = data; locationInput.value = data.path; up.disabled = !data.parent; select.disabled = false;
      shortcuts.replaceChildren();
      data.shortcuts.forEach(shortcut => {
        const button = document.createElement('button'); button.type = 'button'; button.textContent = shortcut.name;
        button.addEventListener('click', () => load(shortcut.path)); shortcuts.append(button);
      });
      data.folders.forEach(folder => {
        const row = document.createElement('li'), button = document.createElement('button'), label = document.createElement('span');
        button.type = 'button'; label.textContent = folder.name;
        button.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h7l2 3h9v11H3z"/></svg>';
        button.append(label); button.setAttribute('aria-label', 'Open folder ' + folder.name);
        button.addEventListener('click', () => load(folder.path)); row.append(button); list.append(row);
      });
      message(data.folders.length ? 'Open a folder, then choose Use this folder.' : 'No subfolders. You can use this folder.');
    } catch (error) {
      if (request === sequence) message(error.message, true);
    }
  }
  document.addEventListener('click', event => {
    const button = event.target.closest('[data-browse-folder]');
    if (!button) return;
    target = document.getElementById(button.dataset.browseFolder);
    if (!target) return;
    nameTarget = document.getElementById(button.dataset.projectName);
    trigger = button;
    if (!dialog) create();
    locationInput.value = target.value;
    dialog.showModal();
    load(target.value);
  });
})();
