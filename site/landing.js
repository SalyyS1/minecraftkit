// The front page. A sentence is typed and an island grows from it, then the reader scrolls through how it was made,
// steps onto it at night, and ends in films from the real game.
import { SCENES, Stage3D, Film, hasCard, mix, ease, clamp, rgb, blend } from './landing-island.js';

const find = (q, from = document) => from.querySelector(q), all = (q, from = document) => [...from.querySelectorAll(q)];
const tour = find('.tour'), stage = find('.stage3d'), steps = all('.step', tour), words = all('.word', tour);
const button = find('.motion'), menu = find('.top'), labels = steps.slice(1).map(s => s.firstElementChild);
const seasons = JSON.parse(find('#seasons').textContent), names = Object.keys(seasons), film = new URLSearchParams(location.search).has('film');
for (const s of Object.values(seasons)) { s.paperRgb = rgb(s.paper); s.wordRgb = rgb(s.color); }

// Motion is on unless the reader switched it off here.
let calm = false;
try { calm = localStorage.mckitMotion === 'off'; } catch { /* private mode */ }

const now = { season: names[0], p: 0, grow: 0, sway: 0, bob: 0, time: 0, paper: seasons[names[0]].paperRgb };
let paper = now.paper, color = seasons[names[0]].wordRgb, island, wanted = null, held = 0, auto = true, mouse = 0, turn = 0, slow = 0, last = 0, asked = 0;

// How far the reader is: 0 at the first scene, 1 at the second and so on. Each scene holds still for a while.
function place() {
  const mid = innerHeight / 2, at = steps.map(s => { const r = s.getBoundingClientRect(); return r.top + r.height / 2; });
  if (at[0] >= mid) return 0;
  for (let i = 0; i < at.length - 1; i++) if (at[i + 1] >= mid) return i + ease(clamp(((mid - at[i]) / (at[i + 1] - at[i]) - 0.2) / 0.6));
  return at.length - 1;
}

// A label fades before it slides under the menu, unless the screen is so low that it rests there.
function fade() {
  const edge = menu.offsetHeight, tops = labels.map(l => l.getBoundingClientRect());
  labels.forEach((l, i) => { l.style.opacity = innerHeight - 34 - tops[i].height < edge + 70 ? 1 : clamp((tops[i].top - edge) / 70); });
}

function paint(p) {
  const i = Math.min(SCENES.length - 2, Math.floor(p)), t = p - i, a = SCENES[i], b = SCENES[i + 1];
  now.paper = blend(a.paper || paper, b.paper, t);
  tour.style.setProperty('--paper', `rgb(${now.paper})`);
  tour.style.setProperty('--word', `rgb(${blend(a.word || color, b.word, t)})`);
  document.body.classList.toggle('dark', p > 0.5 && p < 1.5 || p > 3.5 && p < 4.5);
  words.forEach((w, n) => { w.style.transform = `translate(-50%, calc(-50% + ${(n - p) * 100}svh))`; });
  find('.finder').style.opacity = Math.max(0, 1 - Math.abs(p - 3) * 3);
  find('.hud').style.opacity = Math.max(0, 1 - Math.abs(p - 4) * 4);
}

// The hero says one sentence after another, and each one gets its island.
const said = find('.opening .typed'), chips = all('.opening [data-season]');
function type() {
  const text = seasons[now.season].say, n = calm ? text.length : Math.ceil(text.length * clamp(now.grow / 0.8));
  if (said.dataset.n !== `${now.season}${n}`) { said.textContent = text.slice(0, n); said.dataset.n = `${now.season}${n}`; }
}
function choose(season) {
  now.season = season;
  const word = words[0].firstElementChild, s = seasons[season];
  word.textContent = s.name;
  words[0].style.setProperty('--n', s.wide);
  if (!calm) word.animate([{ transform: 'translateY(70%)', opacity: 0 }, { transform: 'none', opacity: 1 }], { duration: 700, easing: 'cubic-bezier(.16,1,.3,1)' });
}
const mark = season => chips.forEach(c => c.setAttribute('aria-pressed', c.dataset.season === season));
async function want(season) {
  mark(season);
  if (wanted === season || (!wanted && season === now.season)) return;
  wanted = season;
  try { await island?.load(season); } catch { if (wanted === season) { wanted = null; mark(now.season); } }
}
chips.forEach(c => c.addEventListener('click', () => { auto = false; want(c.dataset.season); }));
const loaded = season => island.islands ? island.islands[season]?.group : island.strips[season]?.g.length > 20;

function live(dt) {
  const change = wanted && wanted !== now.season && loaded(wanted);
  if (change) {
    now.grow = calm ? 0 : Math.max(0, now.grow - dt / 0.8);
    if (!now.grow) { choose(wanted); wanted = null; held = 0; }
  } else if (now.grow < 1) now.grow = calm ? 1 : Math.min(1, now.grow + dt / (now.p > 0.05 ? 0.7 : 3.4));
  else if (now.p < 0.05) {
    held += dt;
    const next = names[(names.indexOf(now.season) + 1) % names.length];
    if (auto && !calm && !wanted) { if (held > 1.5 && !loaded(next)) island.load(next).catch(() => {}); if (held > 6.5 && loaded(next)) want(next); }
  }
  type();
}

const again = () => { asked ||= requestAnimationFrame(loop); };
let seen = true;
const awake = () => seen && !document.hidden;
function loop(time) {
  asked = 0;
  if (!awake()) { last = 0; return; }
  again();
  const gap = last ? (time - last) / 1000 : 0, dt = Math.min(0.05, gap), target = place();
  last = time;
  fade();
  now.p = calm ? Math.round(target) : Math.abs(target - now.p) < 0.0005 ? target : mix(now.p, target, 1 - Math.exp(-dt * 7));
  if (!calm) {
    now.time += dt;
    turn = mix(turn, mouse, 1 - Math.exp(-dt * 3));
    now.sway = clamp(Math.sin(now.time * 0.45) * 0.6 + turn * 0.6, -1, 1) * mix(1, 0.28, clamp(now.p * 8)) * ease(now.grow);
    now.bob = Math.sin(now.time * 0.9) * 1.2;
  }
  const goal = seasons[wanted && loaded(wanted) ? wanted : now.season], soft = calm ? 1 : 1 - Math.exp(-dt * 4);
  paper = paper.map((v, k) => mix(v, goal.paperRgb[k], soft));
  color = color.map((v, k) => mix(v, goal.wordRgb[k], soft));
  paint(now.p);
  if (!island) return;
  live(dt);
  island.draw(now, calm ? 0 : dt);
  // Twenty slow frames, counted against the fast ones, mean this device cannot keep up.
  if (island instanceof Stage3D) {
    slow = Math.max(0, slow + (gap > 0.09 && gap < 2 ? 1 : -1));
    if (slow > 20) showFilm();
  }
}
const wake = () => { if (awake() && !film) again(); };
new IntersectionObserver(([e]) => { seen = e.isIntersecting; wake(); }).observe(tour);
document.addEventListener('visibilitychange', wake);
addEventListener('pointermove', e => { if (e.pointerType === 'mouse') mouse = e.clientX / innerWidth * 2 - 1; }, { passive: true });
now.p = place();
paint(now.p);
wake();

// Films from the game. Each one rises over the last as columns of blocks.
const reel = find('.reel'), panels = all('.panel', reel), columns = innerWidth < 760 ? 7 : 16, dragon = find('.dragon', reel);
const late = Array.from({ length: columns }, (_, i) => Math.abs(Math.sin((i + 3) * 78.233) * 43758.5453) % 1);
reel.style.height = `${panels.length * 125}svh`;
reel.classList.add('on');
let top = 0;
function roll() {
  const box = reel.getBoundingClientRect(), q = -box.top / (innerHeight * 1.25);
  document.body.classList.toggle('past', box.bottom < 60);
  document.body.classList.toggle('reeling', box.top < 60 && box.bottom >= 60);
  top = 0;
  panels.forEach((panel, i) => {
    const r = i ? clamp((q - i + 0.62) / 0.55) : 1, shown = calm ? +(r > 0.5) : r;
    if (shown > 0.5) top = i;
    panel.style.visibility = shown ? 'visible' : 'hidden';
    panel.style.clipPath = shown >= 1 || !shown ? 'none' : `polygon(0 100%,${late.map((l, c) => {
      const y = 100 - Math.ceil(clamp(shown * 1.6 - l * 0.6) * 12) / 12 * 100;
      return `${c / columns * 100}% ${y}%,${(c + 1) / columns * 100}% ${y}%`;
    }).join(',')},100% 100%)`;
  });
  play();
}
let near = false;
function play() {
  panels.forEach((panel, i) => {
    const video = find('video', panel);
    if (!video) return;
    if (near && i <= top + 1) video.preload = 'auto';
    if (near && i === top && !calm) video.play().catch(() => {}); else video.pause();
  });
}
new IntersectionObserver(([e]) => { near = e.isIntersecting; roll(); fly(); }, { rootMargin: '30% 0px' }).observe(reel);
addEventListener('scroll', roll, { passive: true });
addEventListener('resize', roll);
roll();

// The dragon crosses its panel, flapping.
const FLAPS = 24, wings = [];
let flying = 0;
async function fly() {
  if (!near || !dragon || flying) return;
  flying = 1;
  await Promise.all(Array.from({ length: FLAPS }, async (_, i) => {
    const picture = new Image();
    picture.src = `${dragon.dataset.film}/${String(i).padStart(2, '0')}.avif`;
    await picture.decode();
    wings[i] = picture;
  })).catch(() => {});
  if (wings.filter(Boolean).length < FLAPS) return;
  const pen = dragon.getContext('2d'), panel = dragon.closest('.panel');
  let start = 0;
  const step = time => {
    requestAnimationFrame(step);
    if (!near || document.hidden || panel.style.visibility === 'hidden') return;
    start ||= time;
    const w = dragon.width = dragon.clientWidth, h = dragon.height = dragon.clientHeight, t = calm ? 3.6 : (time - start) / 1000, size = Math.max(w * 0.72, h * 0.9), lap = t / 8 % 1;
    const x = calm ? w / 2 : mix(w + size * 0.6, -size * 0.6, lap), y = h * 0.42 + Math.sin(lap * 9) * h * 0.09;
    pen.translate(x, y);
    pen.rotate(Math.cos(lap * 9) * 0.1);
    const picture = wings[Math.floor(t / 1.8 * FLAPS) % FLAPS];
    pen.drawImage(picture, -size / 2, -size / 2 * picture.height / picture.width, size, size * picture.height / picture.width);
  };
  requestAnimationFrame(step);
}

// The last question answers itself with things people asked for.
const end = find('.end'), idea = find('.end .typed'), ideas = JSON.parse(idea.dataset.ideas);
let asking = 0, turnOf = 0, letters = 0, rest = 0;
function ask() {
  const { text, paper: back } = ideas[turnOf % ideas.length];
  end.style.setProperty('--end', back);
  if (calm) idea.textContent = text;
  else if (letters < text.length) idea.textContent = text.slice(0, ++letters);
  else if (++rest > 55) { letters = rest = 0; turnOf++; }
}
new IntersectionObserver(([e]) => { clearInterval(asking); if (e.isIntersecting) { ask(); asking = setInterval(ask, 45); } }).observe(end);

const tell = () => { button.textContent = calm ? button.dataset.on : button.dataset.off; document.body.classList.toggle('calm', calm); };
button.addEventListener('click', () => {
  calm = !calm;
  try { localStorage.mckitMotion = calm ? 'off' : 'on'; } catch { /* private mode */ }
  tell();
  roll();
});
tell();

async function show(next) {
  await next.load(now.season);
  stage.replaceChildren(next.canvas);
  island?.close();
  island = next;
  if (wanted) island.load(wanted).catch(() => { wanted = null; });
  tour.classList.add('ready');
}
let filming;
function showFilm() {
  return filming ??= show(new Film(stage)).catch(error => {
    console.warn('no moving island on this device, showing a photograph', error);
    if (!island) { tour.classList.add('flat'); said.textContent = seasons[now.season].say; }
  });
}

mark(now.season);
try {
  if (!film && !hasCard()) throw new Error('no graphics card');
  const [three, { loadMap }] = await Promise.all([import('three'), import('./mapview.js')]);
  const next = new Stage3D(stage, three, loadMap, film);
  next.canvas.addEventListener('webglcontextlost', showFilm);
  await show(next);
} catch {
  await showFilm();
}

// film_landing.py asks for one picture at a time.
if (film) window.landingFrame = async (season, p, grow, sway, width, height) => {
  await island.load(season);
  island.renderer.setPixelRatio(1);
  island.fall.visible = false;
  now.season = season;
  paper = seasons[season].paperRgb;
  paint(p);
  island.draw({ season, p, grow, sway, bob: 0, time: 0, paper: now.paper }, 0, [width, height]);
  return island.canvas.toDataURL('image/webp', 0.95);
};
