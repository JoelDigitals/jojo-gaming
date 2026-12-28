// Unterschriftsfeld: zeichnet auf ein Canvas und legt das PNG im versteckten Feld ab.
document.querySelectorAll('.pad').forEach((pad) => {
  const canvas = pad.querySelector('canvas');
  const input = pad.querySelector('input[type=hidden]');
  const ctx = canvas.getContext('2d');
  let drawing = false;

  function setup() {
    const width = canvas.clientWidth;
    if (!width) return;
    const scale = Math.min(window.devicePixelRatio || 1, 2);
    const newWidth = Math.round(width * scale);
    if (canvas.width === newWidth && canvas.dataset.ready) return;
    canvas.width = newWidth;
    canvas.height = Math.round(canvas.clientHeight * scale);
    canvas.dataset.ready = '1';
    ctx.scale(scale, scale);
    ctx.lineWidth = 2.4;
    ctx.lineCap = ctx.lineJoin = 'round';
    ctx.strokeStyle = ctx.fillStyle = '#101a5c';
    if (input.value) {
      const image = new Image();
      image.onload = () => {
        const fit = Math.min(canvas.clientWidth / image.width, canvas.clientHeight / image.height);
        ctx.drawImage(image, 0, 0, image.width * fit, image.height * fit);
      };
      image.src = input.value;
    }
  }

  // Größe erst setzen, wenn das Feld sichtbar ist (z. B. bei Minderjährigen).
  new ResizeObserver(setup).observe(canvas);

  canvas.addEventListener('pointerdown', (event) => {
    setup();
    drawing = true;
    canvas.setPointerCapture(event.pointerId);
    ctx.beginPath();
    ctx.arc(event.offsetX, event.offsetY, 1.2, 0, Math.PI * 2);
    ctx.fill();
    ctx.beginPath();
    ctx.moveTo(event.offsetX, event.offsetY);
  });
  canvas.addEventListener('pointermove', (event) => {
    if (!drawing) return;
    ctx.lineTo(event.offsetX, event.offsetY);
    ctx.stroke();
  });
  const stop = () => {
    if (!drawing) return;
    drawing = false;
    input.value = canvas.toDataURL('image/png');
  };
  canvas.addEventListener('pointerup', stop);
  canvas.addEventListener('pointercancel', stop);

  pad.querySelector('[data-clear]').addEventListener('click', () => {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    input.value = '';
  });
});

const birthDate = document.querySelector('[name=birth_date]');
const guardian = document.querySelector('.guardian');
if (birthDate && guardian) {
  const update = () => {
    const [y, m, d] = birthDate.value.split('-').map(Number);
    const [ty, tm, td] = guardian.dataset.today.split('-').map(Number);
    const age = ty - y - (tm < m || (tm === m && td < d) ? 1 : 0);
    guardian.hidden = !(y >= 1900 && age < 18);
  };
  birthDate.addEventListener('input', update);
  update();
}

// Nach einer fehlerhaften Eingabe direkt zum ersten markierten Feld springen.
const firstError = document.querySelector('form .errorlist');
if (firstError) (firstError.closest('.field') || firstError).scrollIntoView({ block: 'center' });
