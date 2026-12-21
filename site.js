// Language switch, copy buttons, and 3D stages that load when they come into view.
const root = document.documentElement;
const T = {
  vi: { copy: 'Chép', copied: 'Đã chép', play: 'Phát', pause: 'Dừng', replay: 'Xem lại', load: 'Đang tải model…', fail: 'Không mở được 3D trên trình duyệt này.', near: 'Phóng to', far: 'Thu nhỏ' },
  en: { copy: 'Copy', copied: 'Copied', play: 'Play', pause: 'Pause', replay: 'Replay', load: 'Loading model…', fail: 'This browser cannot show 3D.', near: 'Zoom in', far: 'Zoom out' },
};
const lang = () => root.dataset.lang;
const labels = [];
const label = (el, key, attr) => { labels.push(() => { if (attr) el.setAttribute(attr, T[lang()][key()]); else el.textContent = T[lang()][key()]; }); labels.at(-1)(); return () => labels.forEach(f => f()); };
const relabel = () => labels.forEach(f => f());

const switcher = document.getElementById('lang');
const setLang = value => {
  root.dataset.lang = root.lang = value;
  switcher.textContent = value === 'vi' ? 'EN' : 'VI';
  switcher.setAttribute('aria-label', value === 'vi' ? 'Switch to English' : 'Chuyển sang tiếng Việt');
  relabel();
};
switcher.addEventListener('click', () => {
  setLang(lang() === 'vi' ? 'en' : 'vi');
  try { localStorage.setItem('minecraftkit-docs-lang', lang()); } catch { /* private mode */ }
});
setLang(lang());

for (const box of document.querySelectorAll('.cmd')) {
  const button = document.createElement('button');
  let done = false;
  button.type = 'button';
  label(button, () => done ? 'copied' : 'copy');
  button.addEventListener('click', async () => {
    try { await navigator.clipboard.writeText(box.querySelector('code').innerText.trim()); done = true; relabel(); setTimeout(() => { done = false; relabel(); }, 1500); } catch { getSelection().selectAllChildren(box.querySelector('code')); }
  });
  box.append(button);
}

const active = new Set();
let last = 0;
const loop = now => {
  const delta = Math.min(0.1, (now - last) / 1000);
  last = now;
  for (const viewer of active) viewer.tick(delta);
  if (active.size) requestAnimationFrame(loop);
};
const start = viewer => { if (!active.size) { last = performance.now(); requestAnimationFrame(loop); } active.add(viewer); };
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

function controls(stage, viewer) {
  const bar = document.querySelector(`[data-controls="${stage.id}"]`);
  if (!bar) return;
  const names = JSON.parse(bar.dataset.clips || '{}'), buttons = [];
  const add = (text, click, attr) => {
    const b = document.createElement('button');
    b.type = 'button';
    if (attr) { b.textContent = text; b.className = 'z'; label(b, attr, 'aria-label'); } else if (typeof text === 'function') label(b, text);
    b.addEventListener('click', click);
    bar.append(b);
    return b;
  };
  for (const [clip, words] of Object.entries(names)) {
    const b = add('', () => { viewer.setClip(clip); mark(); });
    labels.push(() => { b.textContent = words[lang() === 'vi' ? 0 : 1]; });
    buttons.push([clip, b]);
  }
  const mark = () => { buttons.forEach(([clip, b]) => b.setAttribute('aria-pressed', String(viewer.clip && viewer.clip.name === clip))); relabel(); };
  if (viewer.opt.cinema) {
    add(() => 'replay', () => { viewer.time = 0; viewer.playing = true; relabel(); });
  }
  add(() => viewer.playing ? 'pause' : 'play', () => { viewer.playing = !viewer.playing; relabel(); });
  if (!viewer.opt.cinema) {
    add('+', () => viewer.zoom(0.8), () => 'near');
    add('−', () => viewer.zoom(1.25), () => 'far');
  }
  mark();
}

async function mount(stage) {
  const message = document.createElement('p');
  message.className = 'msg';
  let state = 'load';
  label(message, () => state);
  stage.append(message);
  try {
    const { Viewer } = await import('./viewer.js');
    const d = stage.dataset;
    const viewer = new Viewer(stage, {
      clip: d.clip, frame: d.frame, cinema: 'cinema' in d, sky: d.sky, ground: d.ground, autoplay: !calm,
      view: (d.view || '35,14').split(',').map(Number), zoom: Number(d.zoom || 1),
    });
    if (viewer.opt.cinema) viewer.controls.enabled = false;
    await viewer.load(d.model);
    if (calm) { viewer.playing = false; viewer.time = Number(d.still || 0); }
    stage.querySelector('.poster')?.remove();
    message.remove();
    controls(stage, viewer);
    new IntersectionObserver(([e]) => { if (e.isIntersecting) start(viewer); else active.delete(viewer); }).observe(stage);
  } catch (error) {
    console.error(error);
    stage.querySelector('canvas')?.remove();
    state = 'fail';
    relabel();
  }
}
const near = new IntersectionObserver(entries => {
  for (const e of entries) if (e.isIntersecting) { near.unobserve(e.target); mount(e.target); }
}, { rootMargin: '400px' });
document.querySelectorAll('.stage[data-model]').forEach(stage => near.observe(stage));

// Mark the docs section being read.
const side = [...document.querySelectorAll('.side a')];
if (side.length) {
  const spots = side.map(a => document.querySelector(a.hash));
  const mark = () => {
    let now = spots.findLastIndex(s => s.getBoundingClientRect().top < 180);
    if (innerHeight + scrollY > document.body.scrollHeight - 40) now = spots.length - 1;
    side.forEach((a, i) => {
      if ((i === Math.max(0, now)) === a.hasAttribute('aria-current')) return;
      a.toggleAttribute('aria-current');
      if (i === now && a.parentElement.scrollWidth > a.parentElement.clientWidth) a.parentElement.scrollLeft = a.offsetLeft - 40;
    });
  };
  addEventListener('scroll', mark, { passive: true });
  mark();
}
