// Season switch, copy buttons, and 3D stages that load only when they come into view.
const root = document.documentElement;
const words = JSON.parse(document.getElementById('words').textContent);
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const keep = (key, value) => { try { localStorage[key] = value; } catch { /* private mode */ } };

for (const a of document.querySelectorAll('a[data-lang]')) a.addEventListener('click', () => keep('mckLang', a.dataset.lang));

for (const box of document.querySelectorAll('.cmd')) {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = words.copy;
  button.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(box.querySelector('code').innerText.trim());
      button.textContent = words.copied;
      setTimeout(() => { button.textContent = words.copy; }, 1500);
    } catch { getSelection().selectAllChildren(box.querySelector('code')); }
  });
  box.append(button);
}

const side = document.querySelector('.side details');
if (side && matchMedia('(max-width: 900px)').matches) side.open = false;

// One loop drives every viewer that is on screen.
const active = new Set();
let last = 0;
const loop = now => {
  const delta = Math.min(0.1, (now - last) / 1000);
  last = now;
  for (const viewer of active) viewer.tick(delta);
  if (active.size) requestAnimationFrame(loop);
};
function watch(box, viewer) {
  let visible = true;
  const update = () => {
    if (!visible || document.hidden) { active.delete(viewer); return; }
    if (!active.size) { last = performance.now(); requestAnimationFrame(loop); }
    active.add(viewer);
  };
  const seen = new IntersectionObserver(([e]) => { visible = e.isIntersecting; update(); });
  seen.observe(box);
  document.addEventListener('visibilitychange', update);
  update();
  return () => { document.removeEventListener('visibilitychange', update); seen.disconnect(); active.delete(viewer); };
}

for (const video of document.querySelectorAll('video[data-auto]')) {
  if (calm) break;
  new IntersectionObserver(([e]) => { if (e.isIntersecting) video.play().catch(() => {}); else video.pause(); }, { threshold: 0.4 }).observe(video);
}

for (const box of document.querySelectorAll('.viewer')) {
  const soon = new IntersectionObserver(([e]) => { if (e.isIntersecting) { soon.disconnect(); stage(box); } }, { rootMargin: '300px' });
  soon.observe(box);
}

function stage(box) {
  const items = JSON.parse(box.querySelector('script').textContent);
  const pane = box.querySelector('.stage'), bar = box.querySelector('.ctl'), tabs = [...box.querySelectorAll('[data-item]')];
  const message = document.createElement('p');
  message.className = 'msg';
  let viewer, stop, turn = 0;
  const show = async index => {
    const item = items[index], mine = ++turn;
    tabs.forEach((t, k) => t.setAttribute('aria-pressed', String(k === index)));
    if (viewer) { stop(); viewer.close(); viewer = null; }
    message.textContent = words.loading;
    pane.append(message);
    bar.replaceChildren();
    try {
      let next;
      if (box.dataset.kind === 'map') {
        const { MapViewer } = await import('./mapview.js');
        next = new MapViewer(pane, { ...item, spin: calm ? 0 : 0.5 });
      } else {
        const { Viewer } = await import('./viewer.js');
        next = new Viewer(pane, { autoplay: !calm, ...item });
        if (item.cinema) next.controls.enabled = false;
      }
      try { await next.load(item.file); } catch (error) { next.close(); throw error; }
      if (mine !== turn) { next.close(); return; }
      viewer = next;
      pane.querySelector('.poster')?.remove();
      message.remove();
      controls(bar, viewer, item);
      stop = watch(pane, viewer);
    } catch (error) {
      console.error(error);
      if (mine === turn) message.textContent = words.fail;
    }
  };
  tabs.forEach((t, k) => t.addEventListener('click', () => show(k)));
  show(0);
}

function controls(bar, viewer, item) {
  const add = (text, click, name) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = text;
    if (name) b.setAttribute('aria-label', name);
    b.addEventListener('click', click);
    bar.append(b);
    return b;
  };
  if (item.clips) {
    const buttons = Object.entries(item.clips).map(([clip, text]) => [clip, add(text, () => { viewer.setClip(clip); mark(); })]);
    const mark = () => buttons.forEach(([clip, b]) => b.setAttribute('aria-pressed', String(viewer.clip?.name === clip)));
    mark();
  }
  if (viewer.setClip) {
    const b = add(viewer.playing ? words.pause : words.play, () => { viewer.playing = !viewer.playing; b.textContent = viewer.playing ? words.pause : words.play; });
  }
  if (!item.cinema) {
    add('+', () => viewer.zoom(0.8), words.more);
    add('−', () => viewer.zoom(1.25), words.less);
  }
  if (item.download) {
    const a = document.createElement('a');
    a.href = item.download;
    a.download = '';
    a.textContent = item.download.split('/').pop();
    bar.append(a);
  }
}

// Home page: the island behind the headline follows the season.
const sky = document.getElementById('sky'), chips = [...document.querySelectorAll('.seasons button')];
const mark = () => chips.forEach(c => c.setAttribute('aria-pressed', String(c.dataset.season === root.dataset.season)));
let island, leave, order = 0;
async function land() {
  if (!sky) return;
  const mine = ++order, item = JSON.parse(document.getElementById('islands').textContent).find(i => i.season === root.dataset.season);
  sky.classList.remove('on');
  try {
    const { MapViewer } = await import('./mapview.js');
    if (island) { leave(); island.close(); island = null; }
    if (mine !== order) return;
    const next = new MapViewer(sky, { ...item, spin: calm ? 0 : 0.45, shift: innerWidth > 900 ? 0.22 : 0, fall: calm ? '' : item.fall });
    await next.load(item.file);
    if (mine !== order) { next.close(); return; }
    island = next;
    leave = watch(sky, next);
    sky.classList.add('on');
  } catch (error) { console.error(error); }
}
for (const chip of chips) chip.addEventListener('click', () => { root.dataset.season = chip.dataset.season; keep('mckSeason', chip.dataset.season); mark(); land(); });
mark();
land();
