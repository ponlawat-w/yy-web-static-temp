(() => {
  const LANGUAGES = ['th', 'en'];
  const DEFAULT_LANGUAGE = 'th';
  const { page, builtInKey } = document.currentScript.dataset;
  const parameters = new URLSearchParams(location.search);

  function getLanguage() {
    const requestedLanguage = parameters.get('lang');
    if (LANGUAGES.includes(requestedLanguage)) return requestedLanguage;
    return navigator.language.startsWith('en') ? 'en' : DEFAULT_LANGUAGE;
  }

  function getKey() {
    return page === 'read' || page === 'contents' ? parameters.get('id') ?? builtInKey
        : page === 'news' ? `${parameters.get('category') || 0}-${parameters.get('page') || 1}`
        : builtInKey;
  }

  async function fetchDocument(path) {
    const response = await fetch(path);
    if (!response.ok) throw new Error(`${path}: ${response.status}`);
    return new DOMParser().parseFromString(await response.text(), 'text/html');
  }

  function fetchPage(key, language) {
    const errorPath = `pages/error/default.${language}.html`;
    return /^[a-z0-9-]+$/.test(key)
        ? fetchDocument(`pages/${page}/${key}.${language}.html`).catch(() => fetchDocument(errorPath))
        : fetchDocument(errorPath);
  }

  function updateDocument(source) {
    document.title = source.title;
    document.documentElement.lang = source.documentElement.lang;
    document.body.className = source.body.className;
    document.body.innerHTML = source.body.innerHTML;
    document.body.querySelectorAll('script').forEach(script => {
      const replacement = document.createElement('script');
      replacement.textContent = script.textContent;
      script.src ? script.remove() : script.replaceWith(replacement);
    });
  }

  async function loadPage() {
    const language = getLanguage();
    const key = getKey();
    const isBuiltIn = language === DEFAULT_LANGUAGE && key === builtInKey;
    const documentReady = new Promise(resolve => document.addEventListener('DOMContentLoaded', resolve, { once: true }));

    if (!isBuiltIn)
      document.documentElement.style.visibility = 'hidden';

    try {
      const source = isBuiltIn ? null : await fetchPage(key, language);
      await documentReady;
      await window.jQuery?.ready;
      if (source)
        updateDocument(source);
    } finally {
      document.documentElement.style.visibility = '';
    }
    document.dispatchEvent(new Event('pageready'));
  }

  loadPage();
})();
