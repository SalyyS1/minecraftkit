// Ground for test runs. The test engine does not know smooth terrain, so the voxels of the scene file become flat plates of parts.
// Only test runs mount them; the game itself never sees them. Heights are right to about a third of a stud, caves are coarse.
//   const { plates, facts } = groundFrom(voxels, { colors })      voxels: the bytes of OUT/voxels.bin (Terrain.SmoothGrid)
//   writeFileSync("ground.model.json", groundModel(plates))       r-engine: --mount Workspace/TestGround=ground.model.json
const ORDER = ("Air Water Grass Slate Concrete Brick Sand WoodPlanks Rock Glacier Snow Sandstone Mud Basalt Ground CrackedLava Asphalt Cobblestone Ice LeafyGrass Salt Limestone Pavement").split(" ");
const COLORS = {
  Grass: [104, 146, 62], Slate: [104, 103, 106], Concrete: [127, 120, 110], Brick: [138, 86, 62], Sand: [222, 192, 132], WoodPlanks: [139, 109, 79], Rock: [122, 118, 116],
  Glacier: [101, 176, 234], Snow: [235, 240, 248], Sandstone: [170, 120, 90], Mud: [78, 62, 48], Basalt: [50, 50, 57], Ground: [168, 132, 90], CrackedLava: [232, 100, 40],
  Asphalt: [85, 88, 90], Cobblestone: [132, 123, 110], Ice: [150, 205, 230], LeafyGrass: [122, 158, 66], Salt: [220, 215, 208], Limestone: [206, 190, 160], Pavement: [148, 148, 140], Water: [40, 110, 140],
};
const VOXEL = 4, CHUNK = 32, SWIM = 3; // a swimmer's feet hang about 3 studs under the surface

// Calls visit(x, y, z, material index, solid 0..1, water 0..1) for every voxel that is not air (format: rbx-dom pull request 444).
export function eachVoxel(bytes, visit) {
  if (!bytes || bytes.length < 3) return 0;
  if (bytes[0] !== 1 || bytes[1] !== 5) throw new Error("these are not terrain voxels of a known version");
  let at = 2, chunks = 0;
  const place = [0, 0, 0];
  while (at < bytes.length) {
    for (let axis = 0; axis < 3; axis++) place[axis] += (bytes[at + axis] << 24) | (bytes[at + 3 + axis] << 16) | (bytes[at + 6 + axis] << 8) | bytes[at + 9 + axis];
    at += 12;
    for (let i = 0; i < CHUNK ** 3; ) {
      const flag = bytes[at++], material = flag & 63;
      let solid = 255, water = 0, count = 1;
      if (flag & 64) solid = bytes[at++];
      if (flag & 128) {
        const more = bytes[at++];
        if (more) count = more + 1;
        else water = bytes[at++];
      }
      if (material) for (let k = i; k < i + count; k++) visit(place[0] * CHUNK + (k % CHUNK), place[1] * CHUNK + Math.floor(k / CHUNK / CHUNK), place[2] * CHUNK + (Math.floor(k / CHUNK) % CHUNK), material, (solid + 1) / 256, water ? (water + 1) / 256 : 0);
      i += count;
    }
    chunks++;
  }
  return chunks;
}

// One entry per column: the floors from top to bottom as [height in studs, material index, swims], in studs.
function columnsOf(bytes) {
  const columns = new Map();
  eachVoxel(bytes, (x, y, z, material, solid, water) => {
    const key = x * 65536 + z;
    let column = columns.get(key);
    if (!column) columns.set(key, (column = { x, z, cells: [] }));
    column.cells.push([y, material, material === 1 ? 0 : solid, material === 1 ? solid : water]);
  });
  for (const column of columns.values()) {
    column.cells.sort((a, b) => a[0] - b[0]);
    const floors = [];
    let surface = null; // of the water above the last floor
    // A cell that is full to `part` puts the surface at the middle of the cell plus part * 4 studs (measured in Roblox, 23 Dec 2026).
    const height = (y, part) => (y + 0.5 + part) * VOXEL;
    for (let i = 0; i < column.cells.length; i++) {
      const [y, material, solid, water] = column.cells[i], next = column.cells[i + 1];
      if (water > 0) surface = height(y, material === 1 ? water : 1);
      const open = !next || next[0] !== y + 1 || next[2] === 0;
      if (solid > 0 && open) floors.push([height(y, solid), material, false]);
      if (surface !== null && (!next || next[0] !== y + 1 || next[1] !== 1)) {
        const last = floors[floors.length - 1];
        if (last && last[0] < surface - SWIM) floors[floors.length - 1] = [surface - SWIM, 1, true];
        else if (!last) floors.push([surface - SWIM, 1, true]);
        surface = null;
      }
    }
    column.floors = floors.reverse();
  }
  return columns;
}

// The best plane through points [x, z, h]: h = a + gx * (x - mx) + gz * (z - mz), and its worst error.
function plane(points) {
  let mx = 0, mz = 0, mh = 0;
  for (const [x, z, h] of points) (mx += x), (mz += z), (mh += h);
  (mx /= points.length), (mz /= points.length), (mh /= points.length);
  let xx = 0, zz = 0, xh = 0, zh = 0;
  for (const [x, z, h] of points) (xx += (x - mx) ** 2), (zz += (z - mz) ** 2), (xh += (x - mx) * (h - mh)), (zh += (z - mz) * (h - mh));
  const gx = xx ? xh / xx : 0, gz = zz ? zh / zz : 0;
  let worst = 0;
  for (const [x, z, h] of points) worst = Math.max(worst, Math.abs(mh + gx * (x - mx) + gz * (z - mz) - h));
  return { mx, mz, mh, gx, gz, worst };
}

// cells: Map "x,z" (as number key) -> [height, material, swims]; every square between four neighbours becomes part of a plate.
function platesOf(cells, slack, biggest) {
  const plates = [], get = (x, z) => cells.get(x * 65536 + z);
  const square = (x, z) => get(x, z) && get(x + 1, z) && get(x, z + 1) && get(x + 1, z + 1);
  const done = new Set();
  const build = (x, z, size) => {
    const points = [], count = new Map();
    let whole = true;
    for (let i = 0; i <= size && whole; i++)
      for (let k = 0; k <= size; k++) {
        const cell = get(x + i, z + k);
        if (!cell || (i < size && k < size && (done.has((x + i) * 65536 + z + k) || !square(x + i, z + k)))) { whole = false; break; }
        points.push([(x + i + 0.5) * VOXEL, (z + k + 0.5) * VOXEL, cell[0]]);
        count.set(cell[1], (count.get(cell[1]) ?? 0) + 1);
      }
    if (whole) {
      const fit = plane(points);
      if (fit.worst <= slack || size === 1) {
        for (let i = 0; i < size; i++) for (let k = 0; k < size; k++) done.add((x + i) * 65536 + z + k);
        const material = [...count].sort((a, b) => b[1] - a[1])[0][0];
        plates.push({ x: (x + size / 2 + 0.5) * VOXEL, z: (z + size / 2 + 0.5) * VOXEL, h: fit.mh + fit.gx * ((x + size / 2 + 0.5) * VOXEL - fit.mx) + fit.gz * ((z + size / 2 + 0.5) * VOXEL - fit.mz), gx: fit.gx, gz: fit.gz, size: size * VOXEL, material });
        return;
      }
    }
    if (size > 1) for (const [i, k] of [[0, 0], [size / 2, 0], [0, size / 2], [size / 2, size / 2]]) build(x + i, z + k, size / 2);
  };
  const starts = new Set();
  for (const key of cells.keys()) {
    const z = ((key % 65536) + 98304) % 65536 - 32768, x = Math.round((key - z) / 65536);
    starts.add(`${Math.floor(x / biggest) * biggest},${Math.floor(z / biggest) * biggest}`);
  }
  for (const start of starts) build(...start.split(",").map(Number), biggest);
  return plates;
}

export function groundFrom(bytes, { slack = 0.3, biggest = 16 } = {}) {
  const columns = columnsOf(bytes), layers = [];
  for (const column of columns.values()) column.floors.forEach((floor, i) => (layers[i] ??= new Map()).set(column.x * 65536 + column.z, floor));
  const plates = layers.slice(0, 4).flatMap((cells, i) => platesOf(cells, i ? slack * 3 : slack, i ? 4 : biggest).map((plate) => ({ ...plate, layer: i })));
  return { plates, facts: { columns: columns.size, layers: layers.length, plates: plates.length } };
}

const short = (value) => Math.round(value * 1000) / 1000;

// A Rojo model file: one folder of anchored plates. colors: { Grass: [r, g, b] } as in the project file.
export function groundModel(plates, colors = {}) {
  const children = plates.map(({ x, z, h, gx, gz, size, material }) => {
    const name = ORDER[material] ?? "Grass", thick = 2;
    const n = Math.hypot(gx, 1, gz), up = [-gx / n, 1 / n, -gz / n];
    const r = Math.hypot(1, gx), right = [1 / r, gx / r, 0];
    const back = [right[1] * up[2] - right[2] * up[1], right[2] * up[0] - right[0] * up[2], right[0] * up[1] - right[1] * up[0]];
    const at = [x - (up[0] * thick) / 2, h - (up[1] * thick) / 2, z - (up[2] * thick) / 2];
    const rgb = colors[name] ?? COLORS[name] ?? [120, 120, 120];
    return {
      name: name === "Water" ? "TestWater" : "TestGround", className: "Part",
      properties: {
        Anchored: true, TopSurface: "Smooth", BottomSurface: "Smooth", Material: name === "Water" ? "Glass" : name === "WoodPlanks" ? "WoodPlanks" : name, Color: rgb.map((v) => short(v / 255)),
        Transparency: name === "Water" ? 0.4 : 0, CastShadow: false,
        Size: [short(size * r + 0.15), thick, short(size * Math.hypot(1, gz) + 0.15)],
        CFrame: at.concat([0, 1, 2].flatMap((row) => [right[row], up[row], back[row]])).map(short),
      },
    };
  });
  return JSON.stringify({ className: "Folder", children });
}
