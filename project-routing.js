// Keep navigation and requests attached to this page's project, including new tabs.
(() => {
  const prefix = window.CADDIE_PROJECT_PREFIX;
  if (!prefix) return;
  function scoped(value) {
    const text = String(value);
    if (text.startsWith('/') && !text.startsWith('//') && !text.startsWith('/p/')) return prefix + text;
    return text;
  }
  window.caddieURL = scoped;
  for (const method of ['pushState', 'replaceState']) {
    const original = history[method].bind(history);
    history[method] = (state, unused, url) => original(state, unused, url == null ? url : scoped(url));
  }
  const originalFetch = window.fetch.bind(window);
  window.fetch = (input, options) => originalFetch(
    typeof input === 'string' ? scoped(input) : input, options);
  const OriginalEventSource = window.EventSource;
  window.EventSource = class extends OriginalEventSource {
    constructor(url, options) { super(scoped(url), options); }
  };
  const attributes = ['href', 'src', 'action'];
  function scopeElement(element) {
    if (!(element instanceof Element)) return;
    for (const attr of attributes) {
      const value = element.getAttribute(attr);
      if (value && scoped(value) !== value) element.setAttribute(attr, scoped(value));
    }
    element.querySelectorAll('[href],[src],[action]').forEach(scopeAttributes);
  }
  function scopeAttributes(element) {
    for (const attr of attributes) {
      const value = element.getAttribute(attr);
      if (value && scoped(value) !== value) element.setAttribute(attr, scoped(value));
    }
  }
  new MutationObserver(records => {
    for (const record of records) {
      if (record.type === 'attributes') scopeAttributes(record.target);
      else record.addedNodes.forEach(scopeElement);
    }
  }).observe(document.documentElement, {subtree:true, childList:true, attributes:true, attributeFilter:attributes});
  document.addEventListener('click', event => {
    const link = event.target.closest('a[href]');
    if (link) scopeAttributes(link);
  }, true);
})();
