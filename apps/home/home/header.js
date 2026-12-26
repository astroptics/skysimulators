// Choose the language before layout. Meteor reads the same preference.
(() => {
  const key = 'meteor-planetarium-language';
  const root = document.documentElement;
  const title = document.querySelector('title');
  const description = document.querySelector('meta[name=description]');
  const english = { title: document.title, description: description.content };

  function savedLanguage() {
    try {
      const value = localStorage.getItem(key);
      if (value === 'en' || value === 'zh-CN') return value;
    } catch { /* Storage can be disabled. */ }
  }

  function switchLanguage(language) {
    const englishPage = language === 'en';
    root.lang = language;
    document.title = englishPage ? english.title : title.dataset.zh;
    description.content = englishPage ? english.description : description.dataset.zh;

    for (const button of document.querySelectorAll('button[data-en]')) {
      button.title = englishPage ? button.dataset.en : button.dataset.zh;
      button.setAttribute('aria-label', button.title);
    }
    // Announce the destination in its own language.
    document.getElementById('language').lang = englishPage ? 'zh-CN' : 'en';
  }

  function setupFocus() {
    // WebKit can match :focus-visible on both dialog autofocus and focus
    // restoration after a tap. Keep native focus and track how we got there.
    document.addEventListener('pointerdown', () => { root.dataset.input = 'pointer'; }, true);
    document.addEventListener('keydown', event => {
      // Escape dismisses the dialog without starting keyboard navigation.
      if (['Tab', 'Enter', ' ', 'Home', 'End', 'PageUp', 'PageDown'].includes(event.key)
          || event.key.startsWith('Arrow')) {
        delete root.dataset.input;
      }
    }, true);
  }

  function setupAbout() {
    const dialog = document.getElementById('about');
    const open = document.getElementById('open-about');
    const body = dialog.querySelector('.about-body');
    open.addEventListener('click', () => {
      open.focus({ preventScroll: true });
      dialog.showModal();
      body.scrollTop = 0;
    });
    document.getElementById('close-about').addEventListener('click', () => dialog.close());

    // Only dismiss a tap that both starts and finishes on the backdrop.
    let outside = false;
    dialog.addEventListener('pointerdown', event => { outside = event.target === dialog; });
    dialog.addEventListener('click', event => {
      if (outside && event.target === dialog) dialog.close();
    });
  }

  root.lang = savedLanguage() ?? (/^zh(?:-|$)/i.test(navigator.language) ? 'zh-CN' : 'en');
  document.addEventListener('DOMContentLoaded', () => {
    switchLanguage(root.lang);
    setupFocus();
    setupAbout();
    document.getElementById('language').addEventListener('click', () => {
      switchLanguage(root.lang === 'en' ? 'zh-CN' : 'en');
      try { localStorage.setItem(key, root.lang); } catch { /* This visit only. */ }
    });
    document.querySelector('.tools').hidden = false;
  });
  // On back navigation the simulator may have changed the preference.
  window.addEventListener('pageshow', event => {
    if (event.persisted) switchLanguage(savedLanguage() ?? root.lang);
  });
})();
