// Editor für Verträge und Homepage. Links und Bilder gibt es nur auf der Homepage.
const editor = document.querySelector('[data-editor]');
if (editor) {
  const area = editor.querySelector('[contenteditable]');
  const field = document.querySelector('textarea[name=body_html]');
  const style = editor.querySelector('select');
  const initial = field.value;
  const web = editor.dataset.editor === 'web';
  const LINK = /^(https?:\/\/|mailto:|\/(?!\/)|#)[^\s\\]*$/i;
  const run = (command, value) => {
    area.focus();
    document.execCommand(command, false, value);
    refresh();
  };

  // Eingefügtes nur mit erlaubter Formatierung übernehmen (Word, Google Docs, Webseiten).
  const TAGS = { B: 'strong', STRONG: 'strong', I: 'em', EM: 'em', U: 'u', S: 's', STRIKE: 's', DEL: 's',
    P: 'p', DIV: 'p', H1: 'h1', H2: 'h2', H3: 'h3', H4: 'h3', H5: 'h3', H6: 'h3', UL: 'ul', OL: 'ol',
    LI: 'li', BLOCKQUOTE: 'blockquote', BR: 'br', HR: 'hr' };
  const SKIP = ['SCRIPT', 'STYLE', 'TITLE', 'META', 'LINK', 'TEMPLATE', 'IFRAME', 'NOSCRIPT'];
  function clean(source, target) {
    source.childNodes.forEach((node) => {
      if (node.nodeType === Node.TEXT_NODE) {
        target.append(node.textContent.replace(/\s+/g, ' '));
      } else if (node.nodeType === Node.ELEMENT_NODE && !SKIP.includes(node.tagName)) {
        const weight = node.style.fontWeight;
        let name = TAGS[node.tagName];
        if (name === 'strong' && weight === 'normal') name = undefined; // Hülle von Google Docs
        let inner = target;
        const wrap = (tag) => { const el = document.createElement(tag); inner.append(el); inner = el; };
        if (name) wrap(name);
        if (web && node.tagName === 'A' && LINK.test(node.getAttribute('href') || '')) {
          wrap('a');
          inner.setAttribute('href', node.getAttribute('href'));
        }
        if (web && node.tagName === 'IMG' && /^\/(medien|static)\//.test(node.getAttribute('src') || '')) {
          const image = document.createElement('img');
          image.src = node.getAttribute('src');
          image.alt = node.alt;
          inner.append(image);
        }
        if (node.tagName === 'SPAN') {
          if (weight === 'bold' || Number(weight) >= 600) wrap('strong');
          if (node.style.fontStyle === 'italic') wrap('em');
          if (node.style.textDecoration.includes('underline')) wrap('u');
        }
        clean(node, inner);
      }
    });
  }
  function cleanHtml(html) {
    const result = document.createElement('div');
    clean(new DOMParser().parseFromString(html, 'text/html').body, result);
    return result.innerHTML;
  }

  function refresh() {
    field.value = area.innerHTML;
    editor.querySelectorAll('[data-state]').forEach((button) => {
      button.setAttribute('aria-pressed', document.queryCommandState(button.dataset.command));
    });
    const block = document.queryCommandValue('formatBlock').toLowerCase();
    style.value = ['h1', 'h2', 'h3', 'blockquote'].includes(block) ? block : 'p';
  }

  area.innerHTML = cleanHtml(initial) || '<p><br></p>';
  document.execCommand('defaultParagraphSeparator', false, 'p');
  document.execCommand('styleWithCSS', false, false);
  editor.querySelectorAll('[data-command]').forEach((button) => {
    button.addEventListener('mousedown', (event) => event.preventDefault());
    button.addEventListener('click', () => run(button.dataset.command));
  });
  if (web) {
    editor.querySelector('[data-link]').addEventListener('mousedown', (event) => event.preventDefault());
    editor.querySelector('[data-link]').addEventListener('click', () => {
      if (document.getSelection().isCollapsed) { window.alert('Markiere zuerst den Text, der ein Link werden soll.'); return; }
      let url = (window.prompt('Adresse des Links:', 'https://') || '').trim();
      if (!url || url === 'https://') return;
      if (/^[\w-]+(\.[\w-]+)+/.test(url)) url = `https://${url}`;
      if (LINK.test(url)) run('createLink', url);
      else window.alert('Diese Adresse passt nicht. Sie sollte mit https:// oder / beginnen.');
    });
    const file = editor.querySelector('input[type=file]');
    let place;
    editor.querySelector('[data-image]').addEventListener('click', () => {
      const selection = document.getSelection();
      place = area.contains(selection.anchorNode) ? selection.getRangeAt(0).cloneRange() : null;
      file.click();
    });
    file.addEventListener('change', async () => {
      if (!file.files.length) return;
      const body = new FormData();
      body.append('image', file.files[0]);
      file.value = '';
      let result;
      try {
        const token = field.form.querySelector('[name=csrfmiddlewaretoken]').value;
        const response = await fetch(editor.dataset.upload, { method: 'POST', body, headers: { 'X-CSRFToken': token } });
        result = await response.json();
      } catch {
        result = { error: 'Das Bild konnte nicht hochgeladen werden. Bitte versuche es noch einmal.' };
      }
      if (result.error) { window.alert(result.error); return; }
      const alt = window.prompt('Was ist auf dem Bild zu sehen? (für Blinde und Google)', '') || '';
      area.focus();
      if (place) { document.getSelection().removeAllRanges(); document.getSelection().addRange(place); }
      const image = document.createElement('img');
      image.src = result.url;
      image.alt = alt;
      run('insertHTML', image.outerHTML);
    });
  }
  style.addEventListener('change', () => run('formatBlock', `<${style.value}>`));
  area.addEventListener('input', refresh);
  document.addEventListener('selectionchange', () => {
    if (area.contains(document.getSelection().anchorNode)) refresh();
  });
  area.addEventListener('paste', (event) => {
    const html = event.clipboardData.getData('text/html');
    if (!html) return; // reiner Text: Browser-Standard
    event.preventDefault();
    run('insertHTML', cleanHtml(html));
  });
  area.addEventListener('drop', (event) => event.preventDefault());

  const before = area.innerHTML;
  let submitting = false;
  field.form.addEventListener('submit', () => { field.value = area.innerHTML; submitting = true; });
  window.addEventListener('beforeunload', (event) => {
    if (!submitting && area.innerHTML !== before) event.preventDefault();
  });
}

document.querySelectorAll('[data-copy]').forEach((button) => {
  button.addEventListener('click', async () => {
    const input = document.getElementById(button.dataset.copy);
    try {
      await navigator.clipboard.writeText(input.value);
      button.textContent = 'Kopiert';
    } catch {
      input.select();
    }
  });
});
document.querySelectorAll('form[data-confirm]').forEach((form) => {
  form.addEventListener('submit', (event) => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
});
