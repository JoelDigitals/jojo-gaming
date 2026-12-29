const burger = document.querySelector('.burger');
const menu = document.getElementById('menu');
const setMenu = (open) => {
  burger.setAttribute('aria-expanded', open);
  menu.classList.toggle('open', open);
};
burger.addEventListener('click', () => setMenu(burger.getAttribute('aria-expanded') !== 'true'));
document.addEventListener('keydown', (event) => { if (event.key === 'Escape') setMenu(false); });

// Videos laden erst nach einem Klick oder mit Einwilligung im Cookie-Banner (Datenschutz)
const loadVideo = (box, play) => {
  if (box.classList.contains('loaded')) return;
  const frame = document.createElement('iframe');
  if (!play) frame.loading = 'lazy';
  frame.src = play ? box.dataset.src : box.dataset.src.replace('autoplay=1', 'autoplay=0');
  frame.title = box.dataset.title;
  frame.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
  frame.referrerPolicy = 'strict-origin-when-cross-origin';
  box.replaceChildren(frame);
  box.classList.add('loaded');
  if (play) frame.focus();
};
const videos = document.querySelectorAll('.embed');
videos.forEach((box) => box.querySelector('button').addEventListener('click', () => loadVideo(box, true)));

// Cookie-Banner: Statistik (JDS Insights) und YouTube starten erst nach Einwilligung
const cookies = document.querySelector('.cookies');
const options = document.getElementById('cookie-wahl');
const more = cookies.querySelector('.cookie-more');
const cookieOpen = document.querySelector('.cookie-open');
const CHOICE = 'cookie-auswahl';
const ASK_AGAIN = 365 * 24 * 60 * 60 * 1000; // nach einem Jahr erneut fragen

const readChoice = () => {
  try {
    const saved = JSON.parse(localStorage.getItem(CHOICE));
    return saved && Date.now() - saved.zeit < ASK_AGAIN ? saved : null;
  } catch { return null; } // Speicher gesperrt oder altes Format
};
const saveChoice = (value) => {
  try { localStorage.setItem(CHOICE, JSON.stringify({ ...value, zeit: Date.now() })); } catch { /* beim nächsten Besuch erneut fragen */ }
};
const applyChoice = ({ statistik, medien }) => {
  if (statistik && !document.getElementById('insights')) {
    const script = document.createElement('script');
    script.id = 'insights';
    script.src = cookies.dataset.insights;
    script.dataset.site = cookies.dataset.site;
    document.head.append(script);
  }
  if (medien) videos.forEach((box) => loadVideo(box, false));
};
const showOptions = (open) => {
  options.hidden = !open;
  cookies.querySelector('[data-choice=auswahl]').hidden = !open;
  more.setAttribute('aria-expanded', open);
  more.textContent = open ? 'Einstellungen schließen' : 'Einstellungen anpassen';
};

let choice = readChoice();
cookies.querySelectorAll('[data-choice]').forEach((button) => button.addEventListener('click', () => {
  const all = button.dataset.choice === 'alle';
  const own = button.dataset.choice === 'auswahl';
  const before = choice;
  choice = { statistik: all || (own && options.elements.statistik.checked), medien: all || (own && options.elements.medien.checked) };
  saveChoice(choice);
  cookies.hidden = true;
  // Nach einem Widerruf neu laden, damit Statistik und Videos wirklich beendet sind
  if (before && ((before.statistik && !choice.statistik) || (before.medien && !choice.medien))) location.reload();
  else applyChoice(choice);
}));
more.addEventListener('click', () => showOptions(options.hidden));
cookieOpen.hidden = false;
cookieOpen.addEventListener('click', () => {
  options.elements.statistik.checked = Boolean(choice?.statistik);
  options.elements.medien.checked = Boolean(choice?.medien);
  showOptions(true);
  cookies.hidden = false;
  cookies.focus();
});
// Escape schließt nur, wenn schon eine Auswahl getroffen wurde
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && choice && !cookies.hidden) { cookies.hidden = true; cookieOpen.focus(); }
});
if (choice) applyChoice(choice);
else cookies.hidden = false;
