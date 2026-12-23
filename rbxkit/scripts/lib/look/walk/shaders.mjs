// The programs of the graphics card for the walk page (WebGL2). The rules of light, air, sky, patterns and water are the same as in
// shade.mjs, light.mjs and paint.mjs; when one of them changes, the other has to follow (tests/look-walk.test.mjs compares the numbers).
const HEAD = `#version 300 es
precision highp float; precision highp int; precision highp sampler2DArray; precision highp sampler2DShadow; precision highp sampler3D; precision highp sampler2D; precision highp usampler2D;
`;

// ---------------------------------------------------------------------------------------------- light, sky, air
const LIGHT = `
uniform vec3 uEye, uSunDir, uDir, uSun, uBack, uAmbient, uOutdoor, uEnv, uMean, uColor, uDecay, uAir, uFog, uCloudColor;
uniform vec4 uDay;      // day, night, dusk, band
uniform vec4 uHaze;     // density, hazy, glare, has fog (0 or 1)
uniform vec4 uFogRange; // near, far, stars, time in seconds
uniform vec4 uDisc;     // size of the sun, size of the moon, shown, exposure
uniform vec4 uCloud;    // own clouds (0 or 1), cover, density, envSpecular
uniform sampler2D uNoise;
const vec4 DAY[9] = vec4[9](vec4(0.,.23,.45,.525), vec4(2.,.19,.405,.48), vec4(5.,.17,.38,.475), vec4(8.,.14,.39,.53), vec4(12.,.115,.38,.575), vec4(20.,.1,.33,.55), vec4(30.,.088,.28,.5), vec4(45.,.074,.21,.43), vec4(90.,.06,.16,.36));
const vec3 NIGHT_LOW = vec3(.006,.011,.02), NIGHT_HIGH = vec3(.0025,.005,.0105);
float wave(vec2 p) { return texture(uNoise, p * .00390625).r; } // 8 points a hill, the tile has 32 hills
float toSun(vec3 d) { float flat2 = length(d.xz) * length(uSunDir.xz); return flat2 > 1e-4 ? dot(d.xz, uSunDir.xz) / flat2 : 0.; }
vec3 shining(vec3 v) { return pow(clamp((pow(max(v, 0.), vec3(1. / 2.2)) - .64) / .36, 0., 1.), vec3(1.15)); }
vec3 hazeColor(float s) { // the same sum as in light.mjs
  float g = min(1.1, 1.227 * (1. - exp(-2.25 * uHaze.z))) * uDay.x; vec3 dust = mix(uAir, vec3(.184,.242,.347), min(1., g)) * uColor;
  return dust + g * mix(shining(uDecay), shining(uColor), .72 * sqrt(clamp((s + .35) / 1.3, 0., 1.))) * max(vec3(0.), .82 - dust);
}
vec3 skyAt(vec3 d) {
  float e = max(0., degrees(asin(clamp(d.y, -1., 1.)))); vec4 a = DAY[0], b = DAY[1];
  for (int i = 1; i < 9; i++) { a = DAY[i - 1]; b = DAY[i]; if (e <= b.x) break; }
  vec3 c = mix(a.yzw, b.yzw, clamp((e - a.x) / (b.x - a.x), 0., 1.)) * uDay.x + mix(NIGHT_LOW, NIGHT_HIGH, clamp(e / 50., 0., 1.)) * uDay.y;
  float s = toSun(d);
  if (uDay.z > 0.) c += vec3(.22,.07,.05) * uDay.z * exp(-e / 9.) * (.35 + .65 * max(0., s)) * .5;
  if (uDay.w > 0.) c = mix(c, hazeColor(s), 1. - exp(-uDay.w / max(.004, sin(radians(e)))));
  return c;
}
vec3 air(vec3 c, vec3 d, float far) {
  if (uHaze.x > 0.) return mix(c, skyAt(vec3(d.x, max(d.y, .004), d.z)), 1. - exp(-uHaze.x * far));
  if (uHaze.w > 0.) return mix(c, uFog, clamp((far - uFogRange.x) / (uFogRange.y - uFogRange.x), 0., 1.));
  return c;
}
float hash3(vec3 p) { p = fract(p * vec3(.1031,.1030,.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
vec4 cloudAt(vec3 d) {
  float k = 1. / (d.y + .16); vec2 q = vec2(d.x, d.z) * k + vec2(3.1 + uFogRange.w * .008, 7.7); bool own = uCloud.x > .5;
  float big = wave(q * vec2(.55, .8) * 8.), warp = wave((q * 1.7 + 11.) * 8.), a = wave(vec2(q.x * 1.9 + warp * .9, q.y * 2.6 + big * .7) * 8.), b = wave(vec2(q.x * 5.3 + a * 1.3, q.y * 6.7 - warp) * 8.), e = wave(vec2(q.x * 14. + b * 1.6, q.y * 17.) * 8.), m = big * .4 + a * .32 + b * .19 + e * .09;
  float lo = own ? .74 - uCloud.y * .42 : .575, c = clamp((m - lo) / (own ? .13 : .17), 0., 1.), side = wave(vec2((q.x + uSunDir.x * .16) * 1.9 + warp * .9, (q.y + uSunDir.z * .16) * 2.6 + big * .7) * 8.);
  c = pow(c, 1.25) * min(1., d.y * 6.) * (own ? .35 + uCloud.z * .65 : .8);
  float light = clamp(.78 + (a - side) * .9 + (b - .5) * .35 - c * .12, .45, 1.15); vec3 col = vec3((.5 + uDay.z * .18) * light * uDay.x + .012, (.55 - uDay.z * .08) * light * uDay.x + .014, (.58 - uDay.z * .06) * light * uDay.x + .02);
  return vec4(uCloud.x > .5 ? col * uCloudColor * 1.15 : col, c);
}
vec3 skyPoint(vec3 d) {
  vec3 c = skyAt(d);
  if (uHaze.w > 0. && uFogRange.y < 3000.) { float t = clamp(1.15 - max(0., d.y) * 1.4 * min(1., uFogRange.y / 1500. + .3), 0., 1.); c = mix(c, uFog, t); }
  float haze = uDay.w > 0. && d.y > 0. ? exp(-uDay.w / max(.004, d.y)) : 1.;
  if (d.y > .005) {
    if (uDay.y > .05 && uFogRange.z > 0.) { vec3 s = d * 120., i = floor(s), f = s - i - .5; float h = hash3(i + 200.), many = uFogRange.z / 3000. * .012; if (h < many) c += max(0., 1. - dot(f, f) * 9.) * uDay.y * min(1., d.y * 5.) * haze * (.15 + h / many * .6) * (.75 + .25 * sin(uFogRange.w * 2. + h * 9000.)); }
    float toward = dot(d, uSunDir);
    if (uDisc.z > .5 && uDay.x > 0. && uSunDir.y > -.1 && toward > .8) { float e = degrees(acos(min(1., toward))) - uDisc.x * .5, v = (e < 0. ? 9. : exp(-e / .7) * 5. + exp(-e / 5.) * .35) * uDay.x * haze; c += v * vec3(1., .97, .9); }
    if (uDisc.z > .5 && uDay.y > .2 && -toward > .98) { float e = degrees(acos(min(1., -toward))) - uDisc.y * .5; if (e < .3) { float s = .42 + wave(vec2(d.x * 13.6 + 40., (d.y * 1.7 + d.z) * 8.)) * .5; c = mix(c, vec3(s, s, s * 1.04), min(1., (.3 - e) / .3) * uDay.y * haze); } }
    vec4 cloud = cloudAt(d); c = mix(c, cloud.rgb, cloud.a * haze);
  }
  return c;
}
`;

// ---------------------------------------------------------------------------------------------- shadows, open sky, lamps, the sum of all light
const SHADE = `
uniform sampler2DShadow uSunMap0, uSunMap1, uSunMap2, uLampMap;
uniform mat4 uSunView[3];
uniform vec4 uSunSize; // studs a point of the three maps, softness
uniform sampler3D uOpen; uniform vec3 uOpenLo, uOpenSize; uniform float uOpenCell;
uniform usampler2D uLampCells; uniform sampler2D uLamps; uniform vec3 uCellLo, uCellCount; uniform float uCellSize;
uniform float uShadows, uFrame;
float jitter(vec2 p) { return fract(52.9829189 * fract(.06711056 * p.x + .00583715 * p.y)); }
float soft(sampler2DShadow map, vec3 p, float step2) {
  float s = 0.; for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) s += texture(map, vec3(p.xy + vec2(x, y) * step2, p.z)); return s / 9.;
}
float sunAt(vec3 p, vec3 n, float facing) {
  if (uShadows < .5) return 1.;
  float bias = 1.1 + 1.8 * (1. - facing);
  for (int c = 0; c < 3; c++) {
    float size = uSunSize[c]; vec4 q = uSunView[c] * vec4(p + n * size * bias, 1.); vec3 v = q.xyz * .5 + .5;
    if (min(v.x, v.y) < .01 || max(v.x, v.y) > .99 || v.z > 1.) continue;
    float s = 1.2 * uSunSize.w; vec2 at = v.xy; float r = c == 0 ? soft(uSunMap0, v, s / float(textureSize(uSunMap0, 0).x)) : c == 1 ? soft(uSunMap1, v, s / float(textureSize(uSunMap1, 0).x)) : soft(uSunMap2, v, s / float(textureSize(uSunMap2, 0).x));
    return r;
  }
  return 1.;
}
float openAt(vec3 p, vec3 n) { // share of the sky a place sees, from a coarse net of places over the whole world
  vec3 q = (p + n * uOpenCell * .85 - uOpenLo) / uOpenSize; vec4 v = texture(uOpen, clamp(q, .002, .998));
  if (v.b < .02) return .55;
  float mean = v.r / v.b, up = v.g / v.b, open = clamp((.55 * mean + .38 * n.y * up) / (.55 + .38 * n.y), 0., 1.);
  float edge = clamp(min(min(min(q.x, q.z), min(1. - q.x, 1. - q.z)) * 12., 1.), 0., 1.); return mix(1., open, edge);
}
float lampShade(int tile, vec3 v) { // six pictures a lamp, side by side on one large map
  vec3 a = abs(v); int k = a.x >= a.y && a.x >= a.z ? 0 : a.y >= a.z ? 1 : 2; float m = a[k]; bool neg = v[k] < 0.; int face = k * 2 + (neg ? 1 : 0);
  vec2 q = (k == 0 ? v.yz : k == 1 ? v.xz : v.xy) / max(m, .01);
  int wide = textureSize(uLampMap, 0).x / ${"TILE"}, at = tile * 6 + face; vec2 corner = vec2(at % wide, at / wide);
  vec2 uv = (corner + clamp(q * .5 + .5, .012, .988)) / float(wide); float depth = m - .14 - m * .02;
  return texture(uLampMap, vec3(uv, 1. - .05 / max(.05, depth)));
}
struct Surface { vec3 normal, body, color, own; float rough, metal, shine; };
vec3 mirrored(vec3 d, float rough) {
  vec3 c = skyAt(vec3(d.x, max(d.y, .02), d.z));
  if (d.y < .05) c = mix(c, uMean * .42, min(1., (.05 - d.y) * 2.2));
  return mix(c, uMean, min(1., rough * 1.5));
}
vec3 lit(Surface s, vec3 p, vec3 ray, float sky, float corner) {
  float open = sky * corner, dull = 1. - s.metal, mixed = open < 1. ? open * (2. - open) : 1.;
  vec3 low = uAmbient + (uOutdoor - uAmbient) * mixed, light = low * corner * (.55 + .45 * sky) + uEnv * open * (.86 + .14 * s.normal.y), shine = vec3(0.);
  float facing = dot(s.body, uDir), bent = dot(s.normal, uDir), a2 = max(.002, pow(s.rough, 4.)), nv = max(.05, -dot(s.normal, ray));
  if (facing > 0. && bent > 0.) {
    float l = sunAt(p, s.body, facing), e = bent * l * min(1., facing * 8.); vec3 h = normalize(uDir - ray); float nh = max(0., dot(s.normal, h)), q = nh * nh * (a2 - 1.) + 1.;
    light += uSun * e; shine += uSun * min(8., a2 / (q * q) * .25 / (.3 + nv)) * e;
  } else if (facing < 0.) light -= uBack * facing * open;
  vec3 cell = floor((p - uCellLo) / uCellSize);
  if (all(greaterThanEqual(cell, vec3(0.))) && all(lessThan(cell, uCellCount))) {
    int n = int(cell.x + uCellCount.x * (cell.z + uCellCount.z * cell.y)) * 4, wide = textureSize(uLampCells, 0).x;
    for (int t = 0; t < 4; t++) {
      uvec4 four = texelFetch(uLampCells, ivec2((n + t) % wide, (n + t) / wide), 0);
      for (int i = 0; i < 4; i++) {
        int id = int(four[i]) - 1; if (id < 0) { t = 4; break; }
        vec4 A = texelFetch(uLamps, ivec2(0, id), 0), B = texelFetch(uLamps, ivec2(1, id), 0), D = texelFetch(uLamps, ivec2(2, id), 0);
        vec3 v = A.xyz - p; float d2 = dot(v, v); if (d2 >= A.w * A.w) continue;
        float d = sqrt(d2) + 1e-6; v /= d; float side = dot(s.body, v), nl = dot(s.normal, v); if (nl <= 0. || side <= 0.) continue;
        float k = d / A.w, cut = k < .7 ? 1. : 1. - (k - .7) / .3; cut = cut * cut * (3. - 2. * cut);
        if (B.w > .5) { float c = (-dot(v, D.xyz) - D.w) / (1. - D.w); if (c <= 0.) continue; cut *= B.w < 1.5 ? c * c : c * sqrt(c); }
        float tile = texelFetch(uLamps, ivec2(3, id), 0).x; if (tile >= 0.) cut *= lampShade(int(tile), p + s.body * .06 - A.xyz);
        if (cut <= 0.) continue;
        float e = nl * cut * min(1., side * 8.); vec3 h = normalize(v - ray); float nh = max(0., dot(s.normal, h)), w = nh * nh * (a2 - 1.) + 1.;
        light += B.rgb * e; shine += B.rgb * min(6., a2 / (w * w) * .25 / (.3 + nv)) * e;
      }
    }
  }
  float fres = .04 + .96 * pow(1. - nv, 5.) * (1. - s.rough) * (1. - s.rough); vec3 m = mirrored(reflect(ray, s.normal), s.rough) * uCloud.w * open;
  return (s.color * light * dull + (fres * dull + s.color * s.metal) * (m + shine)) * (1. - s.shine) + s.shine * m + s.own;
}
`;

const PATTERN = `
uniform sampler2DArray uPattern, uShape; uniform float uTexture;
uniform vec4 uFlat[48]; // mean colour factor and roughness of every material, for the time until its pattern is painted
`;

// ---------------------------------------------------------------------------------------------- parts
const PART_IN = `
layout(location=0) in vec4 aCorner; layout(location=1) in vec3 iPlace; layout(location=2) in vec4 iTurn; layout(location=3) in vec3 iHalf; layout(location=4) in vec4 iColor; layout(location=5) in uvec4 iInfo;
vec3 turned(vec4 q, vec3 v) { return v + 2. * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
`;
const partVertex = `${HEAD}${PART_IN}
uniform mat4 uView;
out vec3 vWorld, vLocal; flat out vec3 vHalf; flat out vec4 vTurn, vColor; flat out ivec4 vInfo; flat out int vFace;
void main() {
  vLocal = aCorner.xyz * iHalf; vHalf = iHalf; vTurn = iTurn; vFace = int(aCorner.w + .5); vWorld = iPlace + turned(iTurn, vLocal);
  vColor = vec4(mix(iColor.rgb / 12.92, pow((iColor.rgb + .055) / 1.055, vec3(2.4)), step(.04045, iColor.rgb)), iColor.a); vInfo = ivec4(iInfo);
  if (vFace >= 16) { int t = vFace - 16; vColor.rgb *= pow(vec3(t >> 12, (t >> 6) & 63, t & 63) / 63., vec3(2.2)); }
  gl_Position = uView * vec4(vWorld, 1.);
}`;
const partFragment = `${HEAD}${LIGHT}${SHADE}${PATTERN}
in vec3 vWorld, vLocal; flat in vec3 vHalf; flat in vec4 vTurn, vColor; flat in ivec4 vInfo; flat in int vFace;
uniform int uKind; uniform float uClear; uniform vec4 uCut;
out vec4 color;
vec3 turned(vec4 q, vec3 v) { return v + 2. * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
void main() {
  if (uCut.w > .5 && vWorld.y < uCut.y) discard; // the mirror picture shows only what is over the water
  vec3 l = vLocal, h = vHalf, n = vec3(0.), U = vec3(0.), W = vec3(0.); int f = vFace, m = vInfo.x, flags = vInfo.y; vec2 uv = vec2(0.);
  if (vFace == 7) {
    if (uKind == 3) { n = normalize(vec3(0., l.yz) + vec3(0., 1e-9, 0.)); U = vec3(1., 0., 0.); W = vec3(0., -n.z, n.y); uv = vec2(l.x + h.x, atan(l.z, l.y) * h.y); }
    else {
      if (uKind == 4) n = l / (h * h); else { const float k = .42; float q = length(l.xz), ra = q / h.x - (1. - k), va = abs(l.y) / h.y - (1. - k), side = max(0., ra), up = max(0., va); n = vec3(l.x / (q + 1e-9) * side, sign(l.y) * up, l.z / (q + 1e-9) * side); if (side == 0. && up == 0.) n.y = sign(l.y); }
      n = normalize(n); vec3 a = abs(n); f = a.y >= a.x && a.y >= a.z ? (n.y > 0. ? 2 : 3) : a.x >= a.z ? (n.x > 0. ? 0 : 1) : n.z > 0. ? 4 : 5;
    }
  }
  if (vFace >= 8) { // a shape from a file: flat facets, their direction read from the picture itself
    n = normalize(cross(dFdx(vLocal), dFdy(vLocal))); if (dot(turned(vTurn, n), vWorld - uEye) > 0.) n = -n;
    vec3 a = abs(n); f = a.y >= a.x && a.y >= a.z ? (n.y > 0. ? 2 : 3) : a.x >= a.z ? (n.x > 0. ? 0 : 1) : n.z > 0. ? 4 : 5;
  }
  if (uKind == 1 && vFace == 2) { float s = 1. / length(h.yz); n = vec3(0., h.z, -h.y) * s; U = vec3(1., 0., 0.); W = vec3(0., -h.y, -h.z) * s; uv = vec2(l.x + h.x, (h.y - l.y) * h.y * s + (h.z - l.z) * h.z * s); }
  else if (uKind == 2 && vFace == 2) { float s = 1. / length(h.yz); n = vec3(0., h.z, h.y) * s; U = vec3(1., 0., 0.); W = vec3(0., -h.y, h.z) * s; uv = vec2(l.x + h.x, (h.y - l.y) * h.y * s + (h.z + l.z) * h.z * s); }
  else if (vFace == 6) { float s = 1. / length(h.xy); n = vec3(-h.y, h.x, 0.) * s; U = vec3(0., 0., 1.); W = vec3(-h.x, -h.y, 0.) * s; uv = vec2(l.z + h.z, (h.y - l.y) * h.y * s + (h.x - l.x) * h.x * s); }
  else if (!(vFace == 7 && uKind == 3)) {
    bool own = vFace < 7; vec3 o = vec3(0.);
    if (f == 0) { o.x = 1.; U.z = -1.; W.y = -1.; uv = vec2(h.z - l.z, h.y - l.y); } else if (f == 1) { o.x = -1.; U.z = 1.; W.y = -1.; uv = vec2(l.z + h.z, h.y - l.y); }
    else if (f == 2) { o.y = 1.; U.x = 1.; W.z = 1.; uv = l.xz + h.xz; } else if (f == 3) { o.y = -1.; U.x = 1.; W.z = -1.; uv = vec2(l.x + h.x, h.z - l.z); }
    else if (f == 4) { o.z = 1.; U.x = 1.; W.y = -1.; uv = vec2(l.x + h.x, h.y - l.y); } else { o.z = -1.; U.x = -1.; W.y = -1.; uv = vec2(h.x - l.x, h.y - l.y); }
    if (own) n = o;
    if (uKind == 3) { U = vec3(0., 0., 1.); W = vec3(0., -1., 0.); uv = vec2(l.z + h.z, h.y - l.y); }
  }
  vec3 dx = dFdx(l), dy = dFdy(l); vec2 gx = vec2(dot(dx, U), dot(dx, W)), gy = vec2(dot(dy, U), dot(dy, W)); vec3 ray = normalize(vWorld - uEye);
  Surface s; s.color = vColor.rgb; s.body = turned(vTurn, n); s.own = vec3(0.); s.metal = 0.; s.shine = float(vInfo.w) / 255.; vec2 bend = vec2(0.); float alpha = vColor.a;
  vec4 mean = uFlat[m]; bool painted = uTexture > .5 && mean.w >= 1. && uKind != 5;
  if (painted) { float layer = floor(mean.w) - 1.; vec4 c = textureGrad(uPattern, vec3(uv * .125, layer), gx * .125, gy * .125), g = textureGrad(uShape, vec3(uv * .125, layer), gx * .125, gy * .125); s.color *= c.rgb * 1.9921875; s.rough = c.a; s.metal = g.b; bend = (g.rg * 255. - 128.) * .007874; }
  else { s.color *= mean.rgb; s.rough = fract(mean.w) * 1.00001; s.metal = (flags & 64) != 0 ? 1. : 0.; }
  if ((flags & 32) != 0 && f < 4) {
    int how = (vInfo.z >> (f * 2)) & 3; float foot = length(vec2(length(gx), length(gy))) * .7;
    if (how != 0 && foot < .5) { vec2 p = fract(uv) - .5; float d = (how == 1 ? length(p) : max(abs(p.x), abs(p.y))) - .3, near = 1. - min(1., foot * 3.), rim = max(0., 1. - abs(d) / .06) * near; bend += p * 2.2 * rim * (how == 1 ? .9 : -.9); s.color *= 1. + (d < 0. ? (how == 1 ? .07 : -.1) : 0.) * near; }
  }
  n = normalize(n * sqrt(max(.05, 1. - dot(bend, bend))) + U * bend.x + W * bend.y); s.normal = turned(vTurn, n);
  if ((flags & 4) != 0) { s.own = pow(vColor.rgb, vec3(2.2)) * 50.; color = vec4(air(s.own, ray, distance(vWorld, uEye)), 1.); return; }
  if ((flags & 16) != 0) { float rim = 1. - abs(dot(s.body, ray)); alpha = .12 + rim * rim * .75; s.own = vColor.rgb * 1.6 * alpha; }
  float far = distance(vWorld, uEye); vec3 c = lit(s, vWorld, ray, openAt(vWorld, s.body), 1.);
  if (uClear > .5) { float nv = abs(dot(s.normal, ray)); alpha = min(1., alpha + (.04 + .5 * pow(1. - nv, 4.)) * (1. - s.rough)); }
  color = vec4(air(c, ray, far), uClear > .5 ? alpha : 1.);
}`;

// Only depth, for the maps of sun, open sky and lamps.
const depthPartVertex = `${HEAD}${PART_IN}
uniform mat4 uView; void main() { gl_Position = uView * vec4(iPlace + turned(iTurn, aCorner.xyz * iHalf), 1.); }`;
const depthLandVertex = `${HEAD}
layout(location=0) in vec3 aPlace; uniform mat4 uView; void main() { gl_Position = uView * vec4(aPlace, 1.); }`;
const depthFragment = `${HEAD} void main() {}`;
// The lamp maps keep 1 - .05 / distance along the axis, which gl_Position already gives with near = .05.

// ---------------------------------------------------------------------------------------------- terrain
const landVertex = `${HEAD}
layout(location=0) in vec3 aPlace; layout(location=1) in vec3 aNormal; layout(location=2) in uvec4 aGround; layout(location=3) in vec3 aShare;
uniform mat4 uView; out vec3 vWorld, vNormal, vShare; flat out ivec3 vGround;
void main() { vWorld = aPlace; vNormal = aNormal; vShare = aShare; vGround = ivec3(aGround.xyz); gl_Position = uView * vec4(aPlace, 1.); }`;
const landFragment = `${HEAD}${LIGHT}${SHADE}${PATTERN}
in vec3 vWorld, vNormal, vShare; flat in ivec3 vGround; uniform vec4 uGround[24]; uniform vec4 uCut; // linear colour, number of the material + .5 when it breaks into edges
out vec4 color;
void main() {
  if (uCut.w > .5 && vWorld.y < uCut.y) discard;
  vec3 p = vWorld, px = dFdx(p), py = dFdy(p), face = normalize(cross(px, py)), n = normalize(vNormal), w = vShare, ray = normalize(p - uEye); if (dot(face, n) < 0.) face = -face;
  float broken = 0.; for (int i = 0; i < 3; i++) if (fract(uGround[vGround[i]].w) > .25) broken += w[i];
  n = normalize(mix(n, face, broken * .8));
  Surface s; s.body = n; s.own = vec3(0.); s.metal = 0.; s.shine = 0.;
  vec3 a = abs(n) * vec3(1., 1.25, 1.); bool top = a.y >= a.x && a.y >= a.z, sideX = !top && a.x >= a.z; vec2 uv = top ? p.xz : sideX ? vec2(p.z, -p.y) : vec2(p.x, -p.y), gx = top ? px.xz : sideX ? vec2(px.z, -px.y) : vec2(px.x, -px.y), gy = top ? py.xz : sideX ? vec2(py.z, -py.y) : vec2(py.x, -py.y);
  if (vGround.x != vGround.y || vGround.x != vGround.z) {
    float push = (wave(vec2(p.x * .19, p.z * .19 + p.y * .13) * 8.) - .5) * .7 + (wave(vec2(p.x * .9 + 7., p.z * .9 + p.y) * 8.) - .5) * .5;
    if (vGround.y == vGround.x) { w.x += w.y; w.y = 0.; } if (vGround.z == vGround.x) { w.x += w.z; w.z = 0.; } if (vGround.z == vGround.y && w.y > 0.) { w.y += w.z; w.z = 0.; }
    for (int i = 0; i < 3; i++) if (w[i] > 0.) w[i] = max(0., w[i] + ((vGround[i] & 1) == 1 ? push : -push) * .5 * (w[i] < 1. ? 1. : 0.));
    w = w * w * w; w /= w.x + w.y + w.z + 1e-6;
  } else w = vec3(1., 0., 0.);
  vec3 c = vec3(0.); float rough = 0.; vec2 bend = vec2(0.);
  for (int i = 0; i < 3; i++) if (w[i] > .004) {
    vec4 g = uGround[vGround[i]], mean = uFlat[int(g.w)];
    if (uTexture > .5 && mean.w >= 1.) { float layer = floor(mean.w) - 1.; vec4 t = textureGrad(uPattern, vec3(uv * .125, layer), gx * .125, gy * .125), h = textureGrad(uShape, vec3(uv * .125, layer), gx * .125, gy * .125); c += g.rgb * t.rgb * 1.9921875 * w[i]; rough += t.a * w[i]; bend += (h.rg * 255. - 128.) * .007874 * w[i]; }
    else { c += g.rgb * mean.rgb * w[i]; rough += fract(mean.w) * w[i]; }
  }
  s.color = c * (.86 + wave(p.xz * .031 * 8.) * .28); s.rough = rough;
  if (top) n += vec3(bend.x, 0., bend.y); else if (sideX) n += vec3(0., -bend.y, bend.x); else n += vec3(bend.x, -bend.y, 0.);
  s.normal = normalize(n);
  color = vec4(air(lit(s, p, ray, openAt(p, s.body), 1.), ray, distance(p, uEye)), 1.);
}`;

// Blades of grass: three corners each, made here from one place, so that wind can move them.
const grassVertex = `${HEAD}${LIGHT}
layout(location=0) in vec4 aBlade; layout(location=1) in vec4 aLook; // place + size, turn + lean + tone + chance
uniform mat4 uView; uniform vec4 uGrass; uniform vec3 uGrassColor, uFeet; out vec3 vWorld, vTone; out float vHigh;
void main() {
  vec3 p = aBlade.xyz; float d = distance(p.xz, uEye.xz), k = gl_VertexID == 2 ? 1. : 0., share = 1. / (1. + pow(d / uGrass.y, 2.)), far = clamp((uGrass.x - d) / (uGrass.x * .3), 0., 1.);
  float high = uGrass.z * aBlade.w * step(aLook.w, share) * far * smoothstep(0., .18, share - aLook.w + .12), wide = (.055 + d * .0032) * (.8 + aLook.x * .5);
  vec2 to = normalize(uEye.xz - p.xz + 1e-4); float turn = (aLook.x - .5) * 1.5, cs = cos(turn), sn = sin(turn); vec2 side = vec2(-to.y * cs - to.x * sn, to.x * cs - to.y * sn);
  float gust = wave(p.xz * .3 + uFogRange.w * vec2(6., 3.6)) - .5, t = uFogRange.w * 2.2 + p.x * .7 + p.z * .5; vec2 lean = vec2((aLook.y - .5) * .7 + .12, (fract(aLook.y * 7.3) - .5) * .7) * high + (gust * 1.5 + sin(t) * .08) * high * vec2(.8, .5);
  vec2 away = p.xz - uFeet.xz; float near = length(away); if (near < 2.2 && abs(p.y - uFeet.y) < 2.5) { lean += away / (near + .1) * (2.2 - near) * .55 * high; high *= .55 + near * .2; }
  p.xz += side * wide * (gl_VertexID == 0 ? -1. : gl_VertexID == 1 ? 1. : 0.) * step(.001, high) + lean * k; p.y += high * k - .05;
  float dark = fract(aLook.z * 13.7); vHigh = k; vTone = uGrassColor * .62 * (.8 + aLook.z * .45) * (1. + (fract(aLook.z * 5.1) - .45) * .3 * vec3(.8, .25, -.4)) * (.9 + dark * .3); vWorld = p; gl_Position = uView * vec4(p, 1.);
}`;
const grassFragment = `${HEAD}${LIGHT}${SHADE}
in vec3 vWorld, vTone; in float vHigh; out vec4 color;
void main() { vec3 ray = normalize(vWorld - uEye); Surface s; s.normal = s.body = vec3(0., 1., 0.); s.color = vTone * (.5 + vHigh * .75); s.own = vec3(0.); s.rough = .9; s.metal = 0.; s.shine = 0.; color = vec4(air(lit(s, vWorld, ray, openAt(vWorld, s.body), 1.), ray, distance(vWorld, uEye)), 1.); }`;

// ---------------------------------------------------------------------------------------------- signs, floating words, particles
const signVertex = `${HEAD}
layout(location=0) in vec3 aPlace; layout(location=1) in vec2 aUv; layout(location=2) in vec3 aNormal; layout(location=3) in vec4 aLook; uniform mat4 uView; out vec3 vWorld, vNormal; out vec2 vUv; flat out vec4 vLook;
void main() { vWorld = aPlace; vUv = aUv; vNormal = aNormal; vLook = aLook; gl_Position = uView * vec4(aPlace, 1.); gl_Position.z -= .0004 * gl_Position.w; }`;
const signFragment = `${HEAD}${LIGHT}${SHADE}
in vec3 vWorld, vNormal; in vec2 vUv; flat in vec4 vLook; uniform sampler2D uAtlas; uniform vec4 uCut; out vec4 color;
void main() { if (uCut.w > .5 && vWorld.y < uCut.y) discard; vec4 t = texture(uAtlas, vUv); if (t.a < .01) discard; t.rgb /= t.a; vec3 ray = normalize(vWorld - uEye); Surface s; s.normal = s.body = normalize(vNormal); s.color = t.rgb * (1. - vLook.x); s.own = t.rgb * vLook.x; s.rough = .55; s.metal = 0.; s.shine = 0.; color = vec4(air(lit(s, vWorld, ray, openAt(vWorld, s.body), 1.), ray, distance(vWorld, uEye)), t.a * vLook.y); }`;
const spriteVertex = `${HEAD}${LIGHT}
layout(location=0) in vec4 aPlace; layout(location=1) in vec4 aColor; layout(location=2) in vec4 aLook; // place + size; colour + opacity; kind, glow, turn, lit
uniform mat4 uView; uniform vec3 uRight, uUp; out vec2 vUv; out vec4 vColor; flat out vec4 vLook; out float vDeep; out vec3 vWorld;
void main() { vec2 c = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2. - 1.; float s = sin(aLook.z), k = cos(aLook.z); vec2 q = vec2(c.x * k + c.y * s, c.y * k - c.x * s) * aPlace.w * .5; vWorld = aPlace.xyz + uRight * q.x + uUp * q.y; vUv = c; vLook = aLook; vec3 light = uOutdoor + uEnv + uSun * .5; vColor = vec4(aColor.rgb * mix(vec3(1.2), light, aLook.w * (1. - aLook.y)), aColor.a); gl_Position = uView * vec4(vWorld, 1.); vDeep = gl_Position.w; }`;
const SPRITE = `
float spriteAlpha(int kind, vec2 p, float turn) {
  float r = length(p);
  if (kind == 2) return max(0., 1. - r) * (max(0., 1. - abs(p.x * p.y) * 26.) * .9 + max(0., 1. - r * 3.2));
  if (kind == 1) return pow(max(0., 1. - r), 1.2) * (.45 + wave(vec2(p.x * .21 + turn * .4, p.y * .21) * 8.));
  if (kind == 3) return min(1., max(0., 1. - sqrt(pow(p.x * (1.3 + p.y * .7), 2.) + p.y * p.y * .8)) * 1.8);
  if (kind == 4) return max(0., 1. - abs(r - .8) / .16);
  if (kind == 5) return max(0., 1. - sqrt(pow(p.x * 5., 2.) + p.y * p.y)) * 1.4;
  return pow(max(0., 1. - r), 1.6);
}`;
const spriteFragment = `${HEAD}${LIGHT}${SPRITE}
in vec2 vUv; in vec4 vColor; flat in vec4 vLook; in float vDeep; in vec3 vWorld; uniform sampler2D uDepth; uniform vec2 uNearFar; out vec4 color;
void main() { float z = texelFetch(uDepth, ivec2(gl_FragCoord.xy), 0).r, behind = uNearFar.x * uNearFar.y / (uNearFar.y - z * (uNearFar.y - uNearFar.x)), a = clamp(spriteAlpha(int(vLook.x + .5), vUv, vLook.z), 0., 1.) * vColor.a * clamp((behind - vDeep) / .8, 0., 1.); if (a < .003) discard; vec3 c = air(vColor.rgb, normalize(vWorld - uEye), distance(vWorld, uEye)); color = vec4(c * a, a * (1. - vLook.y)); }`;
const ribbonVertex = `${HEAD}
layout(location=0) in vec3 aPlace; layout(location=1) in vec4 aColor; layout(location=2) in vec2 aSide; uniform mat4 uView; out vec4 vColor; out vec2 vSide; out vec3 vWorld; void main() { vColor = aColor; vSide = aSide; vWorld = aPlace; gl_Position = uView * vec4(aPlace, 1.); }`;
const ribbonFragment = `${HEAD}${LIGHT}
in vec4 vColor; in vec2 vSide; in vec3 vWorld; out vec4 color; void main() { float a = vColor.a * max(0., 1. - vSide.x * vSide.x); color = vec4(air(vColor.rgb * (.8 + vSide.y), normalize(vWorld - uEye), distance(vWorld, uEye)) * a, a * (1. - vSide.y)); }`;

// ---------------------------------------------------------------------------------------------- sky and water
const screenVertex = `${HEAD} out vec2 vUv; void main() { vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); vUv = p; gl_Position = vec4(p * 2. - 1., 1., 1.); }`;
const skyFragment = `${HEAD}${LIGHT}
in vec2 vUv; uniform vec3 uRight, uUp, uFront; uniform vec2 uLens; out vec4 color;
void main() { vec2 p = (vUv * 2. - 1.) * uLens; vec3 d = normalize(uFront + uRight * p.x + uUp * p.y); color = vec4(skyPoint(d), 1.); }`;
const waterVertex = `${HEAD} layout(location=0) in vec3 aPlace; uniform mat4 uView; out vec3 vWorld; void main() { vWorld = aPlace; gl_Position = uView * vec4(aPlace, 1.); }`;
const waterFragment = `${HEAD}${LIGHT}${SHADE}
in vec3 vWorld; uniform sampler2D uScene, uDepth, uMirror; uniform vec4 uSea, uSeaLook; // colour + transparency; reflect, wave, speed, mirror picture (0 or 1)
uniform vec2 uNearFar, uSize; uniform mat4 uMirrorView; uniform vec3 uFront; out vec4 color;
float deepAt(vec2 uv) { float z = texture(uDepth, uv).r; return uNearFar.x * uNearFar.y / (uNearFar.y - z * (uNearFar.y - uNearFar.x)); }
void main() {
  vec3 p = vWorld, ray = normalize(p - uEye); float d = distance(p, uEye), flatD = d * dot(ray, uFront), foot = d / uSize.y, calm = 1. / (1. + foot * 5.), t = uFogRange.w * uSeaLook.z * .05, power = .35 + min(1., uSeaLook.y) * 2.6;
  vec2 q = p.xz; const float E = .02;
  float a = wave(vec2(q.x * .021 + t * .11, q.y * .03 - t * .08) * 8.), b = wave(vec2(q.x * .06 - t * .2, q.y * .047 + t * .12) * 8.), c = wave(vec2(q.x * .021 + E + t * .11, q.y * .03 - t * .08) * 8.), e = wave(vec2(q.x * .06 - t * .2, q.y * .047 + E + t * .12) * 8.);
  vec2 g = vec2(q.x * .21 + t * .3, q.y * .17 + t * .1); float fa = wave(g * 8.), fb = wave((g + vec2(E, 0.)) * 8.), fc = wave((g + vec2(0., E)) * 8.);
  vec3 n = normalize(vec3(((a - c) * 1.5 + (fa - fb) * .8 * calm) * power * (.35 + calm), 1., ((b - e) * 1.5 + (fa - fc) * .8 * calm) * power * (.35 + calm)));
  vec2 uv = gl_FragCoord.xy / uSize; float deep0 = deepAt(uv), push = min(1., max(0., deep0 - flatD) * .35) * (uSize.y / max(4., d)) * .55; vec2 moved = clamp(uv + vec2(n.x, -n.z) * push / uSize, .001, .999); float deep = deepAt(moved); vec3 under;
  if (deep > flatD) under = texture(uScene, moved).rgb; else { deep = deep0; under = texture(uScene, uv).rgb; }
  float way = max(0., deep - flatD) * (d / flatD), thick = (1.02 - uSea.w) * .16; vec3 through = exp(-way * thick * vec3(1.9, .95, .8));
  float s = uDir.y > 0. ? sunAt(p, vec3(0., 1., 0.), uDir.y) : 1., glow = .42 * uDir.y * (.35 + .65 * s); vec3 deepColor = uSea.rgb * (uOutdoor + uEnv + uSun * glow), r = under * through + deepColor * (1. - through);
  float nv = max(.02, -dot(n, ray)), fres = min(1., (.03 + .97 * pow(1. - nv, 4.2)) * (.45 + uSeaLook.x * .6)); vec3 m;
  if (uSeaLook.w > .5) { vec4 k = uMirrorView * vec4(p + vec3(n.x, 0., n.z) * 5., 1.); m = min(vec3(3.), texture(uMirror, clamp(k.xy / k.w * .5 + .5, .002, .998)).rgb); } else { vec3 f = reflect(ray, n); f.y = abs(f.y); m = skyAt(f); vec4 cl = cloudAt(normalize(f + vec3(0., .01, 0.))); m = mix(m, cl.rgb, cl.a * .8 * uDay.x); }
  r = mix(r, m, fres);
  if (s > 0. && uDir.y > 0.) { vec3 h = normalize(uDir - ray); float nh = max(0., dot(n, h)); r += uSun * (pow(nh, 260.) * 1.4 + pow(nh, 60.) * .12) * s * (.3 + uSeaLook.x); }
  float below = way * -ray.y, breath = .1 * sin(uFogRange.w * .8 + q.x * .05 + q.y * .04), seam = below < 1.1 ? max(0., 1. - below / (.35 + fa * .9 + breath)) * .42 : 0.;
  if (seam > 0.) r = mix(r, vec3((uOutdoor.g + uEnv.g * .8 + uSun.g * uDir.y * s) * .85) * vec3(1., 1.02, 1.03), seam);
  color = vec4(air(r, ray, d), 1.);
}`;

// ---------------------------------------------------------------------------------------------- the coarse net of open sky, bloom, the last step
const openFragment = `${HEAD} // one direction for one layer of the net: is the way to the sky free?
in vec2 vUv; uniform sampler2DShadow uMap; uniform mat4 uTurn; uniform vec3 uLo, uSize; uniform float uLayer, uWeight, uUpward, uCell; uniform sampler3D uSolid; out vec4 color;
void main() { vec3 q = vec3(vUv.x, uLayer, vUv.y), p = uLo + q * uSize; if (texture(uSolid, q).r > .5) { color = vec4(0.); return; } vec3 v = (uTurn * vec4(p, 1.)).xyz * .5 + .5; float s = 0.; float e = 1.2 / float(textureSize(uMap, 0).x); for (int i = 0; i < 4; i++) s += texture(uMap, vec3(v.xy + vec2(i & 1, i >> 1) * e - e * .5, v.z - .0008)); s *= .25 * uWeight; color = vec4(s, s * uUpward, uWeight, 1.); }`;
const copyFragment = `${HEAD} in vec2 vUv; uniform sampler3D uFrom; uniform float uLayer; uniform vec2 uScale; out vec4 color; void main() { vec4 v = texelFetch(uFrom, ivec3(ivec2(gl_FragCoord.xy), int(uLayer)), 0); color = v.b < .001 ? vec4(0.) : vec4(clamp(v.r / uScale.x, 0., 1.), clamp(v.g / uScale.y, 0., 1.), 1., 1.); }`;
const brightFragment = `${HEAD} in vec2 vUv; uniform sampler2D uFrom; uniform vec4 uGlow; uniform vec2 uStep; out vec4 color; // threshold, exposure
void main() { vec3 s = vec3(0.); for (int i = 0; i < 4; i++) { vec3 c = min(vec3(60.), texture(uFrom, vUv + (vec2(i & 1, i >> 1) - .5) * uStep).rgb); float m = max(c.r, max(c.g, c.b)) * uGlow.y, e = m > uGlow.x ? min(1., (m - uGlow.x) / m) * min(1., 5. / m) * uGlow.y : 0.; if (e > 0.) { float q = m / uGlow.y; s += pow(max(c, vec3(0.)) / q, vec3(.4545)) * q * e; } } color = vec4(s * .25, 1.); }`;
const blurFragment = `${HEAD} in vec2 vUv; uniform sampler2D uFrom; uniform vec2 uStep; uniform float uKeep; out vec4 color;
void main() { vec3 s = texture(uFrom, vUv).rgb * .1964; s += (texture(uFrom, vUv + uStep * 1.4118).rgb + texture(uFrom, vUv - uStep * 1.4118).rgb) * .2969; s += (texture(uFrom, vUv + uStep * 3.2941).rgb + texture(uFrom, vUv - uStep * 3.2941).rgb) * .0945; s += (texture(uFrom, vUv + uStep * 5.1765).rgb + texture(uFrom, vUv - uStep * 5.1765).rgb) * .0104; color = vec4(s * uKeep, 1.); }`;
const cornerFragment = `${HEAD} // shade in near corners, from the depth picture alone, at half size
in vec2 vUv; uniform sampler2D uDepth; uniform vec2 uNearFar, uLens, uSize; out vec4 color;
float deep(vec2 uv) { float z = texture(uDepth, uv).r; return uNearFar.x * uNearFar.y / (uNearFar.y - z * (uNearFar.y - uNearFar.x)); }
vec3 at(vec2 uv) { float z = deep(uv); return vec3((uv * 2. - 1.) * uLens * z, z); }
void main() {
  vec3 p = at(vUv); if (p.z > 140.) { color = vec4(1.); return; } vec2 px = 1. / uSize;
  vec3 r = at(vUv + vec2(px.x, 0.)) - p, l = p - at(vUv - vec2(px.x, 0.)), u = at(vUv + vec2(0., px.y)) - p, d = p - at(vUv - vec2(0., px.y)); vec3 n = normalize(cross(abs(r.z) < abs(l.z) ? r : l, abs(u.z) < abs(d.z) ? u : d)); if (n.z > 0.) n = -n;
  float dark = 0., start = fract(52.9829189 * fract(dot(floor(gl_FragCoord.xy), vec2(.06711056, .00583715)))) * 6.283, size = min(.12, 1.2 / (p.z * uLens.y));
  for (int i = 0; i < 9; i++) { float a = start + float(i) * 2.39996, k = size * sqrt((float(i) + .6) / 9.); vec3 v = at(vUv + vec2(cos(a) * uLens.y / uLens.x, sin(a)) * k) - p; float d2 = dot(v, v); dark += max(0., dot(v, n) - .03 - p.z * .002) / (d2 + .12) * max(0., 1. - d2 / 11.5); }
  color = vec4(vec3(max(.22, 1. - dark / 9. * 1.15)), 1.);
}`;
const cornerLayFragment = `${HEAD} in vec2 vUv; uniform sampler2D uFrom, uDepth; uniform vec2 uStep, uNearFar; uniform vec4 uHaze; out vec4 color; // smooths over 4 x 4 points, stops at edges, fades with the haze
float deep(vec2 uv) { float z = texture(uDepth, uv).r; return uNearFar.x * uNearFar.y / (uNearFar.y - z * (uNearFar.y - uNearFar.x)); }
void main() { float z = deep(vUv), s = 0., w = 0.; for (int y = -2; y < 2; y++) for (int x = -2; x < 2; x++) { vec2 q = vUv + (vec2(x, y) + .5) * uStep; float k = max(.001, 1. - abs(deep(q) - z) / z * 14.); s += texture(uFrom, q).r * k; w += k; } float a = mix(1., s / w, clamp(1.3 - z / 110., 0., 1.) * exp(-uHaze.x * z) * .72); color = vec4(vec3(a), 1.); }`;
const finishFragment = `${HEAD} in vec2 vUv; uniform sampler2D uFrom, uBloomA, uBloomB, uBloomC; uniform vec4 uLook; uniform vec4 uTone[3]; uniform vec4 uTint[3]; uniform int uTones; uniform vec4 uRays; uniform vec2 uSunAt; uniform sampler2D uDepth; out vec4 color; // exposure, bloom, retro, fade
vec3 shown(vec3 v) { return mix(v * 12.92, 1.055 * pow(max(v, vec3(1e-5)), vec3(1. / 2.4)) - .055, step(.0031308, v)); }
void main() {
  vec3 c = texture(uFrom, vUv).rgb * uLook.x + (texture(uBloomA, vUv).rgb * .42 + texture(uBloomB, vUv).rgb * .32 + texture(uBloomC, vUv).rgb * .2) * uLook.y;
  if (uRays.x > .004) { vec2 to = uSunAt - vUv; float fall = max(0., 1. - length(to * vec2(uRays.z, 1.)) / uRays.y); if (fall > 0.) { float s = 0.; for (int i = 0; i < 16; i++) { vec2 q = vUv + to * (float(i) + .5) / 16.; s += q.x < 0. || q.y < 0. || q.x > 1. || q.y > 1. ? .6 : step(.99999, texture(uDepth, q).r); } c += pow(s / 16., 1.5) * fall * fall * uRays.x * .9 * vec3(1., .94, .8); } }
  c = uLook.z > .5 ? min(vec3(1.), c / (c + vec3(.75, .72, .72)) * 1.35) : clamp((c * (2.51 * c + .03)) / (c * (2.43 * c + .59) + .14), 0., 1.);
  c = shown(c);
  for (int i = 0; i < uTones; i++) { float g = dot(c, vec3(.2126, .7152, .0722)); c = ((g + (c - g) * (1. + uTone[i].z) - .5) * (1. + uTone[i].y) + .5 + uTone[i].x) * uTint[i].rgb; }
  color = vec4(c * uLook.w + (fract(52.9829189 * fract(dot(floor(gl_FragCoord.xy), vec2(.06711056, .00583715)))) - .5) / 255., 1.);
}`;

export const LAMP_TILE = 96;
const programs = {
  part: [partVertex, partFragment], partDepth: [depthPartVertex, depthFragment], landDepth: [depthLandVertex, depthFragment], land: [landVertex, landFragment], grass: [grassVertex, grassFragment], sign: [signVertex, signFragment], sprite: [spriteVertex, spriteFragment],
  ribbon: [ribbonVertex, ribbonFragment], sky: [screenVertex, skyFragment], water: [waterVertex, waterFragment], open: [screenVertex, openFragment], copy: [screenVertex, copyFragment], bright: [screenVertex, brightFragment], blur: [screenVertex, blurFragment],
  corner: [screenVertex, cornerFragment], cornerLay: [screenVertex, cornerLayFragment], finish: [screenVertex, finishFragment],
};
export const SHADERS = Object.fromEntries(Object.entries(programs).map(([name, [v, f]]) => [name, [v, f].map((text) => text.replaceAll("TILE", String(LAMP_TILE)))]));
