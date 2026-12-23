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
      if (mine !== turn) return;
      message.textContent = words.fail;
      if (Object.keys(item.motion || {}).length) recorded(pane, bar, message, item);
    }
  };
  tabs.forEach((t, k) => t.addEventListener('click', () => show(k)));
  show(0);
}

const adder = bar => (text, click, name) => {
  const b = document.createElement('button');
  b.type = 'button';
  b.textContent = text;
  if (name) b.setAttribute('aria-label', name);
  b.addEventListener('click', click);
  bar.append(b);
  return b;
};

function save(blob, name) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
}

function source(bar, item) {
  if (!item.download) return;
  const a = document.createElement('a');
  a.href = item.download;
  a.download = '';
  a.textContent = item.download.split('/').pop();
  bar.append(a);
}

// Without 3D the clips play as recorded pictures, and can still be saved as GIF.
function recorded(pane, bar, message, item) {
  const add = adder(bar), picture = new Image(), names = Object.keys(item.motion);
  let clip;
  picture.className = 'poster';
  message.textContent = words.flat;
  pane.querySelectorAll('.poster').forEach(p => p.remove());
  pane.prepend(picture);
  pane.parentElement.querySelector('.hint')?.remove();
  const buttons = names.map(name => [name, add(item.clips[name], () => show(name))]);
  const show = name => {
    clip = name;
    picture.src = item.motion[name];
    picture.alt = item.clips[name];
    buttons.forEach(([n, b]) => b.setAttribute('aria-pressed', String(n === name)));
  };
  show(names.includes(item.clip) ? item.clip : names[0]);
  if ('ImageDecoder' in window) {
    const b = add('GIF', async () => {
      b.disabled = true;
      try {
        const decoder = new ImageDecoder({ data: await (await fetch(item.motion[clip])).arrayBuffer(), type: 'image/webp' });
        await decoder.tracks.ready;
        const count = decoder.tracks.selectedTrack.frameCount, sheet = document.createElement('canvas'), pen = sheet.getContext('2d', { willReadFrequently: true }), frames = [];
        for (let i = 0; i < count; i++) {
          const { image } = await decoder.decode({ frameIndex: i });
          if (!i) { sheet.width = image.displayWidth; sheet.height = image.displayHeight; }
          pen.drawImage(image, 0, 0);
          image.close();
          frames.push(pen.getImageData(0, 0, sheet.width, sheet.height));
        }
        const { gif } = await import('./gif.js');
        save(await gif(frames, 7, part => { b.textContent = `GIF ${Math.round(part * 100)}%`; }), `${item.file.split('/').pop().replace('.bbmodel', '')}-${clip}.gif`);
      } catch (error) { console.error(error); }
      b.disabled = false;
      b.textContent = 'GIF';
    }, words.gif);
  }
  source(bar, item);
}

function controls(bar, viewer, item) {
  const add = adder(bar);
  if (item.clips) {
    const buttons = Object.entries(item.clips).map(([clip, text]) => [clip, add(text, () => { viewer.setClip(clip); mark(); })]);
    const mark = () => buttons.forEach(([clip, b]) => b.setAttribute('aria-pressed', String(viewer.clip?.name === clip)));
    mark();
  }
  if (viewer.setSecond && item.second) {
    const b = add(words.second, () => { viewer.setSecond(!viewer.second); b.setAttribute('aria-pressed', String(!!viewer.second)); });
    b.setAttribute('aria-pressed', 'false');
  }
  if (viewer.setClip) {
    const b = add(viewer.playing ? words.pause : words.play, () => { viewer.playing = !viewer.playing; b.textContent = viewer.playing ? words.pause : words.play; });
  }
  if (!item.cinema) {
    add('+', () => viewer.zoom(0.8), words.more);
    add('−', () => viewer.zoom(1.25), words.less);
  }
  if (viewer.film) {
    const label = 'GIF', b = add(label, async () => {
      b.disabled = true;
      try {
        const { gif } = await import('./gif.js'), tell = (from, share) => part => { b.textContent = `${label} ${Math.round((from + part * share) * 100)}%`; };
        const frames = await viewer.film({ progress: tell(0, 0.5) });
        save(await gif(frames, 5, tell(0.5, 0.5)), `${item.file.split('/').pop().replace('.bbmodel', '')}-${viewer.clip?.name || 'turn'}.gif`);
      } catch (error) { console.error(error); }
      b.disabled = false;
      b.textContent = label;
    }, words.gif);
  }
  source(bar, item);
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
