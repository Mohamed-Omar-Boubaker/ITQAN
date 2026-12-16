const menu = document.querySelector('.menu-toggle');
const nav = document.querySelector('.main-nav');
menu?.addEventListener('click', () => {
  const open = menu.getAttribute('aria-expanded') !== 'true';
  menu.setAttribute('aria-expanded', String(open));
  nav?.classList.toggle('open', open);
});
nav?.querySelectorAll('a').forEach((link) => link.addEventListener('click', () => {
  menu?.setAttribute('aria-expanded', 'false');
  nav.classList.remove('open');
}));
document.querySelector('#year').textContent = String(new Date().getFullYear());

async function copyText(text) {
  if (navigator.clipboard?.writeText && window.isSecureContext) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const field = document.createElement('textarea');
  field.value = text;
  field.setAttribute('readonly', '');
  field.style.position = 'fixed';
  field.style.opacity = '0';
  document.body.append(field);
  field.select();
  const copied = document.execCommand('copy');
  field.remove();
  if (!copied) throw new Error('Clipboard copy was blocked');
}

document.addEventListener('click', async (event) => {
  if (!(event.target instanceof Element)) return;
  const button = event.target.closest('[data-copy-target]');
  if (!button) return;
  const target = document.querySelector(button.dataset.copyTarget);
  if (!target) return;

  const originalLabel = button.dataset.originalLabel || button.getAttribute('aria-label') || 'Copy instructions';
  button.dataset.originalLabel = originalLabel;
  try {
    await copyText(target.textContent.trim());
    button.dataset.copied = 'true';
    button.setAttribute('aria-label', 'Copied to clipboard');
    button.title = 'Copied to clipboard';
  } catch {
    button.setAttribute('aria-label', 'Copy failed; select the text manually');
    button.title = 'Copy failed; select the text manually';
    return;
  }

  window.clearTimeout(Number(button.dataset.resetTimer));
  button.dataset.resetTimer = String(window.setTimeout(() => {
    delete button.dataset.copied;
    button.setAttribute('aria-label', originalLabel);
    button.title = originalLabel;
  }, 1600));
});
