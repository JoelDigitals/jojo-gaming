const burger = document.querySelector('.burger');
const menu = document.getElementById('menu');
const setMenu = (open) => {
  burger.setAttribute('aria-expanded', open);
  menu.classList.toggle('open', open);
};
burger.addEventListener('click', () => setMenu(burger.getAttribute('aria-expanded') !== 'true'));
document.addEventListener('keydown', (event) => { if (event.key === 'Escape') setMenu(false); });

// Videos und Formulare erst nach einem Klick laden (Datenschutz)
document.querySelectorAll('.embed').forEach((box) => {
  box.querySelector('button').addEventListener('click', () => {
    const frame = document.createElement('iframe');
    frame.src = box.dataset.src;
    frame.title = box.dataset.title;
    frame.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    frame.referrerPolicy = 'strict-origin-when-cross-origin';
    box.replaceChildren(frame);
    box.classList.add('loaded');
    frame.focus();
  });
});

// Cookie-Banner: Die Statistik (JDS Insights) lädt erst nach Zustimmung
const cookies = document.querySelector('.cookies');
const CHOICE = 'cookie-auswahl';
const readChoice = () => { try { return localStorage.getItem(CHOICE); } catch { return null; } };
const saveChoice = (value) => { try { localStorage.setItem(CHOICE, value); } catch { /* Speicher gesperrt: beim nächsten Besuch erneut fragen */ } };
let insightsLoaded = false;
const loadInsights = () => {
  if (insightsLoaded) return;
  insightsLoaded = true;
  const script = document.createElement('script');
  script.src = cookies.dataset.insights;
  script.dataset.site = cookies.dataset.site;
  document.head.append(script);
};
cookies.querySelectorAll('[data-choice]').forEach((button) => {
  button.addEventListener('click', () => {
    saveChoice(button.dataset.choice);
    cookies.hidden = true;
    if (button.dataset.choice === 'ja') loadInsights();
    else if (insightsLoaded) location.reload(); // beendet die laufende Statistik
  });
});
const cookieOpen = document.querySelector('.cookie-open');
cookieOpen.hidden = false;
cookieOpen.addEventListener('click', () => { cookies.hidden = false; cookies.focus(); });
if (readChoice() === 'ja') loadInsights();
else if (readChoice() !== 'nein') cookies.hidden = false;
