(() => {
  const el = id => document.getElementById(id);
  const labels = {any:'Any client', claude:'Claude', codex:'Codex', other:'Other'};
  const escape = value => String(value).replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  let saved, selected = null, quick = null, busy = false, models = [];
  const effortLabels = {'':'Model default',low:'Low',medium:'Medium',high:'High',xhigh:'Extra high',max:'Max',ultra:'Ultra'};
  function status(message, error = false) { el('team-status').textContent = message; el('team-status').dataset.error = String(error); }
  async function request(action, body) {
    const response = await fetch('/api/v1/project/' + action, body ? {
      method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({...window.CONSOLE_IDENTITY, ...body})
    } : {cache:'no-store'});
    const result = await response.json();
    if (!response.ok || result.error) throw new Error(result.error || 'Could not load the team.');
    return result;
  }
  // TEAM.md follows the saved team by itself (on save and whenever the team is
  // read). Nothing is shown while that works; a failed write gets a quiet line and Retry.
  function instructionsProblem(info, sync) {
    if (sync && !sync.ok) return sync.error;
    if (info?.state === 'error') return info.reason === 'malformed_markers' ? info.error : 'Could not check TEAM.md. ' + info.error;
    return '';
  }
  function renderInstructions(info, sync) {
    const problem = instructionsProblem(info, sync);
    el('team-instructions').hidden = !problem;
    el('team-instructions-state').textContent = problem;
    el('team-instructions-state').dataset.state = problem ? 'error' : '';
  }
  // Empty when TEAM.md was written; otherwise the sentence the status line should carry.
  function syncProblem(sync) {
    if (!sync) return '';
    if (!sync.ok) return sync.error;
    return (sync.skipped || []).join(' ');
  }
  async function syncInstructions() {
    if (busy) return;
    busy = true; el('team-instructions-sync').disabled = true; status('Updating team instructions…');
    try {
      const result = await request('team.sync_instructions', {});
      saved.instructions = result.instructions; renderInstructions(result.instructions, result.instruction_sync);
      const sync = result.instruction_sync, problem = syncProblem(sync);
      if (!sync.ok) status('');
      else status('Team instructions updated.' + (problem ? ' ' + problem : ''), Boolean(problem));
    } catch (error) { renderInstructions(null, {ok:false, error:'Team instructions not updated. ' + error.message}); status(''); }
    finally { busy = false; el('team-instructions-sync').disabled = false; }
  }
  // Names only what was saved: "Claude · Opus · High effort". A role left on
  // every default reads as one quiet phrase instead of three default labels.
  function modelLabel(role) {
    const parts = [];
    if (role.agent !== 'any') parts.push(role.agent === 'other' ? role.custom_agent || 'Other' : labels[role.agent]);
    if (role.model) parts.push(models.find(item => item.id === role.model)?.label || role.model);
    else if (parts.length) parts.push('Default model');
    if (role.effort) parts.push((effortLabels[role.effort] || role.effort) + ' effort');
    return parts.length ? {text:parts.join(' · '), isDefault:false} : {text:'Any provider · defaults', isDefault:true};
  }
  function customDirty(field) {
    if (!quick) return false;
    const role = saved.roles.find(item => item.id === quick);
    if (field === 'provider') return el('provider-name-'+quick).value !== (role.custom_agent || '');
    const custom = role.model && !models.some(item => item.id === role.model);
    return el('custom-model-'+quick).value !== (custom ? role.model : '');
  }
  function quickDirty() { return customDirty('provider') || customDirty('model'); }
  function toggleQuick(id) {
    if (busy) return;
    if (quick === id) {
      quick = null; render(); el('edit-'+id).focus();
      const message = el('team-status').textContent;
      if (message.startsWith('Apply your custom text or choose Done to discard it') || ['Enter a provider name.','Enter a custom model ID.'].includes(message)) status('');
      return;
    }
    if (quickDirty()) { status('Apply your custom text or choose Done to discard it before editing another role.',true); return; }
    if (dirty()) { status('Save or cancel the role details before editing another role.',true); return; }
    selected = null; quick = id; render(); el('provider-'+id).focus();
  }
  function effortsFor(role) {
    const known = models.find(item => item.id === role.model);
    return known ? known.efforts : Object.keys(effortLabels).filter(key => key && (role.agent !== 'claude' || key !== 'ultra'));
  }
  // Qaid has no switch; a Sanad or Raqeeb whose partner is off cannot be switched off either.
  const coreGroups = [[['sanad_senior','sanad_junior'],'Keep at least one Sanad switched on to build changes.'],
                      [['raqeeb_senior','raqeeb_junior'],'Keep at least one Raqeeb switched on to verify changes.']];
  function lockReason(id) {
    const role = saved.roles.find(item => item.id === id);
    if (role.enabled === false) return '';
    const group = coreGroups.find(([ids]) => ids.includes(id));
    return group && group[0].every(other => other === id || saved.roles.find(item => item.id === other).enabled === false) ? group[1] : '';
  }
  function roleSwitch(id, name, off) {
    if (id === 'qaid') return '';
    const lock = lockReason(id);
    return `<button type="button" class="team-switch" role="switch" id="toggle-${id}" data-toggle-role="${id}" aria-checked="${!off}" aria-label="${escape(name)}"${lock ? ` aria-disabled="true" title="${escape(lock)}"` : ''}><span class="team-switch-track" aria-hidden="true"></span><span class="team-switch-label" aria-hidden="true">${off ? 'Off' : 'On'}</span></button>`;
  }
  function card(id) {
    const role = saved.roles.find(item => item.id === id), name = `${role.name}, ${role.level}`, off = role.enabled === false;
    const custom = role.model && !models.some(item => item.id === role.model);
    const options = models.filter(item => item.client === role.agent).map(item => `<option value="${escape(item.id)}" ${role.model === item.id ? 'selected' : ''}>${escape(item.label)}</option>`).join('');
    const efforts = effortsFor(role), config = modelLabel(role);
    return `<article class="team-person${selected === id || quick === id ? ' is-selected' : ''}${off ? ' is-off' : ''}" aria-label="${escape(name)}${off ? ', off' : ''}">
      <div class="team-person-head"><strong>${escape(role.name)}</strong><span class="team-person-meta"><span class="team-level">${id === 'qaid' ? 'Start here' : escape(role.level)}</span>${off ? '<span class="team-off">Off</span>' : ''}</span></div>
      <div class="team-duty">${escape(role.responsibility)}</div>
      <div class="team-person-foot"><span class="team-config${config.isDefault ? ' is-default' : ''}">${escape(config.text)}</span><div class="team-person-actions">${roleSwitch(id, name, off)}<button type="button" id="edit-${id}" data-quick-edit="${id}" aria-expanded="${quick === id}" aria-controls="preferences-${id}" aria-label="Edit preferences for ${escape(name)}">Edit</button></div></div>
      <div class="team-quick-controls" id="preferences-${id}" ${quick === id ? '' : 'hidden'}>
        <label class="team-provider">Provider<select id="provider-${id}" data-quick-role="${id}" data-field="provider" aria-label="Provider for ${escape(name)}">${[['any','Choose provider'],['codex','OpenAI / Codex'],['claude','Anthropic / Claude'],['other','Other / custom']].map(([value,label]) => `<option value="${value}" ${role.agent === value ? 'selected' : ''}>${label}</option>`).join('')}</select></label>
        <label>Model<select id="model-${id}" data-quick-role="${id}" data-field="model" aria-label="Model for ${escape(name)}" ${role.agent === 'any' ? 'disabled' : ''}><option value="" ${!role.model ? 'selected' : ''}>${escape(role.agent === 'any' ? 'Choose provider first' : labels[role.agent]+' default')}</option>${options}<option value="__custom__" ${custom ? 'selected' : ''}>Custom model…</option></select></label>
        <label>Effort<select id="effort-${id}" data-quick-role="${id}" data-field="effort" aria-label="Effort for ${escape(name)}" ${role.agent === 'any' || !efforts.length ? 'disabled' : ''}>${['',...efforts].map(value => `<option value="${value}" ${role.effort === value ? 'selected' : ''}>${effortLabels[value]}</option>`).join('')}</select></label>
        <div class="team-inline-custom" id="provider-custom-${id}" ${role.agent === 'other' ? '' : 'hidden'}><label>Provider name<input id="provider-name-${id}" maxlength="100" value="${escape(role.custom_agent || '')}" aria-label="Provider name for ${escape(name)}"></label><button type="button" data-provider-save="${id}">Apply provider</button></div>
        <div class="team-inline-custom" id="custom-${id}" ${custom ? '' : 'hidden'}><label>Custom model ID<input id="custom-model-${id}" maxlength="160" value="${custom ? escape(role.model) : ''}" aria-label="Custom model ID for ${escape(name)}"></label><button type="button" data-custom-save="${id}">Apply model</button></div>
        <div class="team-preference-actions"><p>Changes save automatically</p><button type="button" data-quick-done="${id}">Done</button></div>
        <button type="button" class="team-inline-edit" data-role="${id}" aria-expanded="${selected === id}" aria-controls="team-form" aria-label="Edit role details for ${escape(name)}">Edit role details</button>
      </div></article>`;
  }
  async function saveQuick(id, field, value) {
    if (busy) return;
    const focusId = document.activeElement?.id || (field === 'provider' ? 'provider-name' : field === 'model' ? 'custom-model' : field)+'-'+id;
    if (dirty()) { render(); el(focusId)?.focus(); status('Save or cancel the role details before changing provider, model or effort.',true); return; }
    if ((field !== 'provider' && customDirty('provider')) || (field !== 'model' && customDirty('model'))) {
      render(); el(focusId)?.focus(); status('Apply your custom text or choose Done to discard it before changing other preferences.',true); return;
    }
    const previous = saved.roles.find(role => role.id === id), next = {...previous};
    if (field === 'provider') {
      next.agent = value; next.custom_agent = value === 'other' ? el('provider-name-'+id).value.trim() : '';
      if (next.agent !== previous.agent || next.custom_agent !== previous.custom_agent) { next.model = ''; next.effort = ''; }
    } else if (field === 'model') {
      next.model = value; const known = models.find(item => item.id === value);
      if (known && known.client !== next.agent) { render(); status('Choose the matching provider first.',true); return; }
      if (!effortsFor(next).includes(next.effort)) next.effort = '';
    } else next.effort = value;
    if (next.model === previous.model && next.agent === previous.agent && next.custom_agent === previous.custom_agent && next.effort === previous.effort) { render(); return; }
    let succeeded = false;
    busy = true; el('team-roster').setAttribute('aria-busy','true');
    const enabled = [...el('project-team').querySelectorAll('button,input,textarea,select')].filter(input => !input.disabled);
    enabled.forEach(input => input.disabled = true); status('Saving '+previous.name+'…');
    try {
      saved = await request('team.save',{roles:saved.roles.map(role => role.id === id ? next : role),expected_revision:saved.revision});
      succeeded = true;
      if (selected === id) { el('team-agent').value = next.agent; el('team-custom').value = next.custom_agent; toggleCustom(); modelFields(next.model,next.effort); }
      const problem = syncProblem(saved.instruction_sync); renderInstructions(saved.instructions, saved.instruction_sync);
      status(previous.name+' · '+previous.level+' saved.'+(problem ? ' '+problem : ''), Boolean(problem)); el('team-retry').hidden = true;
    } catch (error) { status('Change not saved. '+error.message+' Reload team if another session changed it.',true); el('team-retry').hidden = false; }
    finally { busy = false; enabled.forEach(input => input.disabled = false); if (selected === id) effortFields(el('team-effort').value); el('team-roster').removeAttribute('aria-busy'); render(!succeeded); el(field+'-'+id)?.focus(); }
  }
  // Switches and the parallel limit save the whole team, revision-checked like any edit.
  async function saveTeam(roles, extra, done, focusId) {
    if (busy) return;
    if (dirty() || quickDirty()) {
      render(); el(focusId)?.focus();
      status(dirty() ? 'Save or cancel the role details before changing the team.' : 'Apply your custom text or choose Done to discard it before changing the team.', true); return;
    }
    let succeeded = false;
    busy = true; el('team-roster').setAttribute('aria-busy','true');
    const enabled = [...el('project-team').querySelectorAll('button,input,textarea,select')].filter(input => !input.disabled);
    enabled.forEach(input => input.disabled = true); status('Saving team…');
    try {
      saved = await request('team.save',{roles,expected_revision:saved.revision,...extra});
      succeeded = true;
      const problem = syncProblem(saved.instruction_sync); renderInstructions(saved.instructions, saved.instruction_sync);
      status(done+(problem ? ' '+problem : ''), Boolean(problem)); el('team-retry').hidden = true;
    } catch (error) { status('Change not saved. '+error.message+' Reload team if another session changed it.',true); el('team-retry').hidden = false; }
    finally { busy = false; enabled.forEach(input => input.disabled = false); el('team-roster').removeAttribute('aria-busy'); render(!succeeded); el(focusId)?.focus(); }
  }
  function render(preserveCustom = true) {
    const customDrafts = quick && preserveCustom && el('provider-name-'+quick) ? ['provider-name','custom-model'].map(prefix => ({prefix, value:el(prefix+'-'+quick).value, visible:!el((prefix === 'provider-name' ? 'provider-custom' : 'custom')+'-'+quick).hidden})) : [];
    el('team-roster').innerHTML = `<div class="team-lead">${card('qaid')}</div><div class="team-branches">
      <section class="team-lane" aria-label="Builders"><h3>Build</h3>${card('sanad_senior')}${card('sanad_junior')}</section>
      <section class="team-lane" aria-label="Verifiers"><h3>Verify</h3>${card('raqeeb_senior')}${card('raqeeb_junior')}</section></div>
      <div class="team-docs">${card('katib')}</div>`;
    for (const draft of customDrafts) {
      el(draft.prefix+'-'+quick).value = draft.value;
      if (draft.visible) el((draft.prefix === 'provider-name' ? 'provider-custom' : 'custom')+'-'+quick).hidden = false;
    }
    el('team-form').hidden = !selected;
    el('team-layout').classList.toggle('is-editing', Boolean(selected));
    el('team-max-parallel').value = String(saved.max_parallel ?? 2); el('team-limit').hidden = false;
  }
  function toggleCustom() {
    const other = el('team-agent').value === 'other';
    el('team-custom-label').hidden = !other;
    el('team-custom').disabled = !other; el('team-custom').required = other;
  }
  function selectedModel() { return el('team-model').value === '__custom__' ? el('team-model-custom').value.trim() : el('team-model').value; }
  function modelFields(value = '', effort = '') {
    const client = el('team-agent').value;
    const options = models.filter(item => client === 'any' || item.client === client);
    el('team-model').innerHTML = '<option value="">Client default</option>' + options.map(item => `<option value="${escape(item.id)}">${escape(item.label)}</option>`).join('') + '<option value="__custom__">Custom model…</option>';
    el('team-model').value = !value || options.some(item => item.id === value) ? value : '__custom__';
    el('team-model-custom').value = el('team-model').value === '__custom__' ? value : '';
    effortFields(effort);
  }
  function effortFields(value = '') {
    const custom = el('team-model').value === '__custom__';
    el('team-model-custom-label').hidden = !custom;
    el('team-model-custom').disabled = !custom; el('team-model-custom').required = custom;
    const known = models.find(item => item.id === selectedModel());
    const options = known ? known.efforts : Object.keys(effortLabels).filter(key => key && (el('team-agent').value !== 'claude' || key !== 'ultra'));
    el('team-effort').innerHTML = ['',...options].map(key => `<option value="${key}">${effortLabels[key]}</option>`).join('');
    el('team-effort').value = options.includes(value) ? value : '';
    el('team-effort').disabled = options.length === 0;
    el('team-model-hint').textContent = known?.id === 'haiku' ? 'Use the model’s default effort for Haiku.' : 'Saved as this role’s preferences. Availability depends on your client and account.';
  }
  function draft() { return {name:el('team-name').value.trim(), responsibility:el('team-responsibility').value.trim(), agent:el('team-agent').value, custom_agent:el('team-agent').value === 'other' ? el('team-custom').value.trim() : '', model:selectedModel(), effort:el('team-effort').value}; }

  function dirty() {
    if (!selected) return false;
    const role = saved.roles.find(item => item.id === selected);
    return Object.entries(draft()).some(([key,value]) => role[key] !== value);
  }
  function edit(id) {
    if (busy || id === selected) return;
    if (quickDirty()) { status('Apply your custom text or choose Done to discard it before editing role details.',true); return; }
    if (dirty()) { status('Save or cancel your edits before choosing another role.',true); return; }
    selected = id; const role = saved.roles.find(item => item.id === id);
    el('team-editor-title').textContent = 'Edit ' + role.name;
    el('team-editor-level').textContent = role.level;
    el('team-name').value = role.name; el('team-responsibility').value = role.responsibility;
    el('team-agent').value = role.agent; el('team-custom').value = role.custom_agent;
    toggleCustom(); modelFields(role.model || '',role.effort || ''); render(); status(''); el('team-retry').hidden = true; el('team-name').focus();
  }
  async function load() {
    if (busy) return; busy = true; el('team-retry').disabled = true; status('Loading team…');
    try { saved = await request('team'); models = saved.model_options || []; selected = null; quick = null; render(); renderInstructions(saved.instructions, saved.instruction_sync); status(''); el('team-retry').hidden = true; }
    catch (error) { status(error.message,true); el('team-retry').hidden = false; el('team-roster').toggleAttribute('data-failed', !saved); }
    finally { busy = false; el('team-retry').disabled = false; }
  }
  el('team-roster').addEventListener('click', event => { const button = event.target.closest('[data-role]'); if (button) edit(button.dataset.role); });
  el('team-roster').addEventListener('click', event => {
    const button = event.target.closest('[data-quick-edit],[data-quick-done]');
    if (button) toggleQuick(button.dataset.quickEdit || button.dataset.quickDone);
  });
  el('team-roster').addEventListener('keydown', event => {
    if (event.key === 'Escape' && quick && !busy) { event.preventDefault(); toggleQuick(quick); }
  });
  el('team-roster').addEventListener('change', event => {
    const input = event.target.closest('[data-quick-role]'); if (!input) return;
    const id = input.dataset.quickRole;
    if (busy) return;
    if (dirty() || quickDirty()) {
      render(); el(input.id)?.focus(); status(dirty() ? 'Save or cancel the role details before changing preferences.' : 'Apply your custom text or choose Done to discard it before changing preferences.',true); return;
    }
    if (input.dataset.field === 'provider' && input.value === 'other') { el('provider-custom-'+id).hidden = false; el('model-'+id).disabled = true; el('effort-'+id).disabled = true; el('provider-name-'+id).focus(); return; }
    if (input.dataset.field === 'model' && input.value === '__custom__') { el('custom-'+id).hidden = false; el('custom-model-'+id).focus(); return; }
    saveQuick(id,input.dataset.field,input.value);
  });
  el('team-roster').addEventListener('click', event => {
    const button = event.target.closest('[data-provider-save]'); if (!button) return;
    const id = button.dataset.providerSave, input = el('provider-name-'+id);
    if (!input.value.trim()) { status('Enter a provider name.',true); input.focus(); return; }
    saveQuick(id,'provider','other');
  });
  el('team-roster').addEventListener('click', event => {
    const button = event.target.closest('[data-custom-save]'); if (!button) return;
    const id = button.dataset.customSave, input = el('custom-model-'+id), value = input.value.trim();
    if (!value) { status('Enter a custom model ID.',true); input.focus(); return; }
    saveQuick(id,'model',value);
  });

  el('team-agent').addEventListener('change', () => { toggleCustom(); modelFields(); if (el('team-agent').value === 'other') el('team-custom').focus(); });
  el('team-model').addEventListener('change', () => {
    const value = el('team-model').value, known = models.find(item => item.id === value);
    if (known && el('team-agent').value === 'any') { el('team-agent').value = known.client; toggleCustom(); modelFields(value); }
    else effortFields();
    if (value === '__custom__') el('team-model-custom').focus();
  });
  el('team-model-custom').addEventListener('change', () => effortFields(el('team-effort').value));
  el('team-cancel').addEventListener('click', () => {
    if (busy) return; const id = selected; selected = null; render(); status(''); el('team-retry').hidden = true;
    el('team-roster').querySelector(`[data-role="${id}"]`).focus();
  });
  el('team-form').addEventListener('submit', async event => {
    event.preventDefault(); if (busy) return;
    const id = selected, roles = saved.roles.map(role => role.id === id ? {...role,...draft()} : role);
    busy = true; el('team-form').setAttribute('aria-busy','true');
    const enabled = [...el('team-form').elements].filter(input => !input.disabled);
    enabled.forEach(input => input.disabled = true);
    el('team-save').textContent = 'Saving…'; status('Saving role…'); el('team-retry').hidden = true;
    try {
      saved = await request('team.save',{roles,expected_revision:saved.revision}); selected = null; render();
      const problem = syncProblem(saved.instruction_sync); renderInstructions(saved.instructions, saved.instruction_sync); status('Role saved.'+(problem ? ' '+problem : ''), Boolean(problem));
      el('team-roster').querySelector(`[data-role="${id}"]`).focus();
    } catch (error) { status(error.message + ' Your edits are still here. Reload team to discard them and load the latest version.',true); el('team-retry').hidden = false; }
    finally { busy = false; enabled.forEach(input => input.disabled = false); el('team-form').removeAttribute('aria-busy'); el('team-save').textContent = 'Save role'; }
  });
  el('team-roster').addEventListener('click', event => {
    const button = event.target.closest('[data-toggle-role]'); if (!button || busy) return;
    const id = button.dataset.toggleRole, role = saved.roles.find(item => item.id === id);
    if (button.getAttribute('aria-disabled') === 'true') { status(lockReason(id)); return; }
    const on = role.enabled === false;
    saveTeam(saved.roles.map(item => item.id === id ? {...item, enabled:on} : item), {}, `${role.name} · ${role.level} switched ${on ? 'on' : 'off'}.`, 'toggle-'+id);
  });
  el('team-max-parallel').addEventListener('change', event => {
    const value = Number(event.target.value);
    if (value === saved.max_parallel) return;
    saveTeam(saved.roles, {max_parallel:value}, `Up to ${value} team ${value === 1 ? 'session' : 'sessions'} can run at once.`, 'team-max-parallel');
  });
  el('team-retry').addEventListener('click',load);
  el('team-instructions-sync').addEventListener('click',syncInstructions);
  window.addEventListener('beforeunload',event => { if (dirty() || quickDirty()) { event.preventDefault(); event.returnValue = ''; } });
  load();
})();
