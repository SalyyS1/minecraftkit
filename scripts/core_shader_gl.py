"""Offline OpenGL helper for core_shader_kit.py: compile a pack's shaders and draw one glyph without the game.

Uses the system's EGL and OpenGL (Mesa's software renderer is enough) through ctypes, no window, no extra package.
The vanilla include files are replaced by the kit's own interface stubs, so no client jar is needed.
Sets for 26.3 and later can be drawn too, which shows whether a translated effect still looks the same; ShaderC (shader_port.py) is their compiler.
A driver that accepts a shader here can still differ from a player's driver; the real client stays the final test.
"""

from __future__ import annotations

import ctypes as C
import ctypes.util
import json
import math
import re
import struct
import sys
from pathlib import Path

import core_shader_kit as kit

# Define sets of the game's pipelines (1.21.11) per core file.
VARIANTS = {
    "terrain": [(), ("ALPHA_CUTOUT 0.5",), ("ALPHA_CUTOUT 0.01",)],
    "entity": [(), ("ALPHA_CUTOUT 0.1",), ("ALPHA_CUTOUT 0.1", "PER_FACE_LIGHTING"), ("ALPHA_CUTOUT 0.1", "NO_OVERLAY", "PER_FACE_LIGHTING"),
               ("NO_OVERLAY", "PER_FACE_LIGHTING"), ("ALPHA_CUTOUT 0.1", "PER_FACE_LIGHTING", "EMISSIVE"),
               ("ALPHA_CUTOUT 0.1", "APPLY_TEXTURE_MATRIX", "NO_OVERLAY", "NO_CARDINAL_LIGHTING"),
               ("ALPHA_CUTOUT 0.1", "EMISSIVE", "NO_OVERLAY", "NO_CARDINAL_LIGHTING", "APPLY_TEXTURE_MATRIX"),
               ("EMISSIVE", "NO_OVERLAY", "NO_CARDINAL_LIGHTING")],
}
SCREENQUAD = """#version 330
out vec2 texCoord;
void main() { vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); texCoord = p; gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0); }
"""


class GLUnavailable(kit.KitError):
    """No usable EGL or OpenGL on this machine."""


class Context:
    """A windowless OpenGL 3.3 core context."""

    def __init__(self):
        if sys.platform == "darwin":
            return self._apple()
        try:
            egl = C.CDLL(ctypes.util.find_library("EGL") or "libEGL.so.1")
            egl.eglGetProcAddress.restype = C.c_void_p
            egl.eglGetProcAddress.argtypes = [C.c_char_p]
            address = egl.eglGetProcAddress(b"eglGetPlatformDisplayEXT")
            if not address:
                raise OSError("no platform displays")
            egl_display = C.CFUNCTYPE(C.c_void_p, C.c_uint, C.c_void_p, C.c_void_p)(address)(0x31DD, None, None)   # surfaceless
            for name, args in {"eglInitialize": 3, "eglChooseConfig": 5, "eglCreateContext": 4, "eglMakeCurrent": 4}.items():
                getattr(egl, name).argtypes = [C.c_void_p] * args
            egl.eglCreateContext.restype = C.c_void_p
            if not egl_display or not egl.eglInitialize(egl_display, None, None):
                raise OSError("EGL has no surfaceless display")
            egl.eglBindAPI(0x30A2)
            attributes = (C.c_int * 7)(0x3098, 3, 0x30FB, 3, 0x30FD, 1, 0x3038)
            context = egl.eglCreateContext(egl_display, None, None, attributes)
            if not context or not egl.eglMakeCurrent(egl_display, None, None, context):
                raise OSError("no OpenGL 3.3 core context")
        except (OSError, AttributeError) as e:
            raise GLUnavailable(f"offline OpenGL is not available: {e}") from None
        self.egl = egl

    def _apple(self):
        """Apple's compiler through CGL: a 4.1 core context without a window, which is what the game uses on a Mac."""
        try:
            gl = C.CDLL("/System/Library/Frameworks/OpenGL.framework/OpenGL")
            shape, count, context = C.c_void_p(), C.c_int(), C.c_void_p()
            for wanted in ((99, 0x3200, 96, 0), (99, 0x3200, 70, 0x20400, 0)):      # core profile; second try: Apple's software renderer
                gl.CGLChoosePixelFormat((C.c_int * len(wanted))(*wanted), C.byref(shape), C.byref(count))
                if shape:
                    break
            gl.CGLCreateContext.argtypes, gl.CGLSetCurrentContext.argtypes = [C.c_void_p, C.c_void_p, C.c_void_p], [C.c_void_p]
            if not shape or gl.CGLCreateContext(shape, None, C.byref(context)) or gl.CGLSetCurrentContext(context):
                raise OSError("CGL gives no core context")
        except (OSError, AttributeError) as e:
            raise GLUnavailable(f"offline OpenGL is not available: {e}") from None
        self.egl, self.library = None, gl

    def __call__(self, name, *args, restype=None):
        address = C.cast(getattr(self.library, name), C.c_void_p).value if self.egl is None else self.egl.eglGetProcAddress(name.encode())
        types = [C.c_float if isinstance(a, float) else C.c_ssize_t if isinstance(a, int) and abs(a) > 1 << 31 else C.c_int if isinstance(a, int) else C.c_void_p for a in args]
        return C.CFUNCTYPE(restype, *types)(address)(*args)

    def program(self, vertex: str, fragment: str, keep=True) -> int:
        """Compile and link, or raise KitError with the driver's message. A program is kept for the next picture: the big ones take a second and
        many megabytes in a software renderer. keep=False only tries it."""
        kept = self.__dict__.setdefault("kept", {})
        if (vertex, fragment) in kept:
            return kept[vertex, fragment]
        p, stages = self("glCreateProgram", restype=C.c_uint), []
        try:
            self._build(p, stages, vertex, fragment)
        except kit.KitError:
            keep = False
            raise
        finally:
            for s in stages:                                          # they live on in the program
                self("glDeleteShader", s)
            if not keep:
                self("glDeleteProgram", p)
        if keep:
            while len(kept) > 11:
                self("glDeleteProgram", kept.pop(next(iter(kept))))
            kept[vertex, fragment] = p
        return p

    def _build(self, p: int, stages: list, vertex: str, fragment: str) -> None:
        for kind, source in ((0x8B31, vertex), (0x8B30, fragment)):
            s = self("glCreateShader", kind, restype=C.c_uint)
            stages.append(s)
            text = C.c_char_p(source.encode())
            self("glShaderSource", s, 1, C.cast(C.pointer(text), C.c_void_p), None)
            self("glCompileShader", s)
            self._status(s, "glGetShaderiv", 0x8B81, "glGetShaderInfoLog", source)
            self("glAttachShader", p, s)
        self("glLinkProgram", p)
        self._status(p, "glGetProgramiv", 0x8B82, "glGetProgramInfoLog", "")

    def _status(self, obj, query, what, log, source):
        ok = C.c_int()
        self(query, obj, what, C.cast(C.pointer(ok), C.c_void_p))
        if not ok.value:
            buffer = C.create_string_buffer(4096)
            self(log, obj, 4096, None, C.cast(buffer, C.c_void_p))
            message = buffer.value.decode(errors="replace").strip().splitlines()[0] if buffer.value else "unknown error"
            line = re.match(r"\d+:(\d+)", message)
            near = f" near: {source.splitlines()[int(line[1]) - 1].strip()}" if line and source else ""
            raise kit.KitError(message + near)


_context: Context | None = None


def context() -> Context:
    global _context
    _context = _context or Context()
    return _context


def _defined(source: str, defines) -> str:
    return source.replace("#version 330\n", "#version 330\n" + "".join(f"#define {d}\n" for d in defines), 1)


def game_of(files) -> int:
    """The number of the game a set was written for, 0 for 1.21.11."""
    for path, data in files.items():
        if path.startswith(kit.CORE + "core/"):
            found = re.search(rb"#define MCK_GAME (\d+)", data)
            return int(found[1]) if found else 0
    return 0


def sources(files, old: str, new: str, defines=(), late=()) -> tuple[str, str]:
    """(vertex, fragment) of a program of a set for any version. old, new: its name in 1.21.11 and since 26.3; late: defines that only the new one has."""
    number = game_of(files)
    if not number:
        return tuple(_defined(kit.flatten(files, f"{kit.CORE}core/{old}.{s}"), defines) for s in ("vsh", "fsh"))
    import shader_port
    return tuple(shader_port.with_defines(shader_port.flatten(files, f"{kit.CORE}core/{new}.{s}"), ("gl_VertexIndex gl_VertexID", *defines, *late)) for s in ("vsh", "fsh"))


def blocks(files, *, view, projection, size, at=(0.0, 0.0, 0.0), seconds=0.0, fog=None, modulator=(1, 1, 1, 1)) -> dict[str, bytes]:
    """The uniform blocks of the game as bytes. at: the camera. fog: colour and distances, None = no fog."""
    ident, far = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], 3.4e38
    block, W, H = [math.floor(v) for v in at], *size
    offset, now = [b - v for b, v in zip(block, at)], seconds / 1200.0 % 1.0
    if game_of(files):                                               # the same fields in another order
        moves = struct.pack("16f16f4f4f", *view, *ident, *modulator, 0, 0, 0, 0)
        world = struct.pack("3if3ff2f2i", *block, 1.0, *offset, now, W, H, 0, 0)
    else:
        moves = struct.pack("16f4f4f16f", *view, *modulator, 0, 0, 0, 0, *ident)
        world = struct.pack("4i3f4x2f2f2i", *block, 0, *offset, W, H, 1.0, now, 0, 0)
    return {"DynamicTransforms": moves, "Projection": struct.pack("16f", *projection), "Globals": world,
            "Fog": struct.pack("10f", *(fog or (0, 0, 0, 0, far, far, far, far, far, far))) + bytes(8), "Lighting": struct.pack("3f4x3f4x", 0.2, 0.7, 0.69, -0.5, 0.5, 0.7)}


def compile_pack(files, only=None) -> list[str]:
    """Driver messages for every program of the pack, in every variant the game uses. only: names such as "core/entity", to share the work."""
    gl, problems = context(), []
    names = sorted({p[len(kit.CORE):-4] for p in files if p.startswith(kit.CORE + "core/")} & (set(only) if only else {p[len(kit.CORE):-4] for p in files}))
    for name in names:
        vsh, fsh = (f"{kit.CORE}{name}.{s}" for s in ("vsh", "fsh"))
        if vsh not in files and not name.endswith("lightmap") or fsh not in files:
            problems.append(f"{name}: only one of the two stages is in the pack, so it was not compiled")
            continue
        for defines in VARIANTS.get(name.split("/")[1], [()]):
            try:
                gl.program(_defined(kit.flatten(files, vsh), defines) if vsh in files else SCREENQUAD, _defined(kit.flatten(files, fsh), defines), keep=False)
            except kit.KitError as e:
                problems.append(f"{name} {' '.join(defines)}: {e}")
    return problems


def evaluate(fragment: str, width: int, height: int) -> bytes:
    """Run a fragment shader (output `out vec4 result`) on width x height pixels and return the RGBA bytes, lowest row first. For tests."""
    gl = context()
    gl("glUseProgram", gl.program(SCREENQUAD, fragment))
    names = [C.c_uint() for _ in range(3)]
    for name, value in zip(("glGenTextures", "glGenFramebuffers", "glGenVertexArrays"), names):
        gl(name, 1, C.cast(C.pointer(value), C.c_void_p))
    gl("glActiveTexture", 0x84C0)
    gl("glBindTexture", 0x0DE1, names[0].value)
    gl("glTexImage2D", 0x0DE1, 0, 0x8058, width, height, 0, 0x1908, 0x1401, None)
    gl("glTexParameteri", 0x0DE1, 0x2801, 0x2600)
    gl("glBindFramebuffer", 0x8D40, names[1].value)
    gl("glFramebufferTexture2D", 0x8D40, 0x8CE0, 0x0DE1, names[0].value, 0)
    gl("glBindVertexArray", names[2].value)
    gl("glViewport", 0, 0, width, height)
    gl("glDisable", 0x0BE2)
    gl("glDrawArrays", 0x0004, 0, 3)
    pixels = C.create_string_buffer(width * height * 4)
    gl("glPixelStorei", 0x0D05, 1)
    gl("glReadPixels", 0, 0, width, height, 0x1908, 0x1401, C.cast(pixels, C.c_void_p))
    return pixels.raw


def render_glyph(files, gid, out, color=(255, 255, 255), opacity=255, seconds=100.0, size=(1280, 720), gui_scale=3, background=(96, 128, 112), blocks=8.0, shape=None, nudge=0.0):
    """Draw one stamped glyph as the game would: overlays, gauges and images on a screen, world effects face on."""
    manifest = json.loads(files[kit.MANIFEST])
    if gid not in manifest["glyphs"]:
        raise kit.KitError(f"no glyph {gid!r}; the pack has {', '.join(manifest['glyphs'])}")
    kind = manifest["glyphs"][gid]["kind"]
    if kind == "sky":
        raise kit.KitError("a sky needs a camera; look at it in the game")
    face_on = (*(shape or (blocks, blocks)), blocks) if kind == "world" else None
    render_line(files, [(gid, color, opacity)], out, seconds=seconds, size=(720, 720) if face_on else size, gui_scale=gui_scale, background=background, face_on=face_on, nudge=nudge)


def _view(camera, size, fov=70.0):
    """(projection, view) as column-major lists. camera = x, y, z, yaw, pitch with the angles of the game."""
    f, near, far = 1 / math.tan(math.radians(fov) / 2), 0.05, 1024.0
    projection = [f * size[1] / size[0], 0, 0, 0, 0, f, 0, 0, 0, 0, -(far + near) / (far - near), -1, 0, 0, -2 * far * near / (far - near), 0]
    a, b = math.radians(camera[3] + 180), math.radians(camera[4])
    ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
    rows = ((ca, 0, sa), (sa * sb, cb, -ca * sb), (-sa * cb, sb, ca * cb))
    return projection, [rows[r][c] if r < 3 and c < 3 else float(r == c) for c in range(4) for r in range(4)]


def render_line(files, items, out=None, *, shift=0, camera=(0, 64, 0), seconds=100.0, size=(1280, 720), gui_scale=3, background=(96, 128, 112), face_on=None, nudge=0.0, daylight=255, first=0):
    """Draw stamped glyphs over each other, first one lowest. items: (glyph id, colour, opacity 0..255); a picture (width, height, RGBA) instead of the id is an ordinary letter. shift: distance by which the server moved the line (minimap). camera: (x, y, z) for the screen; (x, y, z, yaw, pitch)
    draws the glyphs of a text display at the camera. background: a colour or a PNG of the size of the picture. first: number of the first vertex; since
    26.x a glyph may begin at any number. Returns RGBA bytes, upper row first."""
    manifest, gl = json.loads(files[kit.MANIFEST]), context()
    world, game = bool(face_on) or len(camera) == 5, game_of(files)
    p = gl.program(*sources(files, "rendertype_text", "text", late=("AFFECTED_BY_FOG_AND_LIGHT",) if world and game >= 2604 else ("IS_GUI",) if not world and game and game < 2604 else ()))
    W, H = size
    gw, gh = math.ceil(W / gui_scale), math.ceil(H / gui_scale)
    ident = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    view = ident
    if face_on:                                                        # quad in front of a perspective camera
        projection = [12.0 / face_on[2], 0, 0, 0, 0, 12.0 / face_on[2], 0, 0, 0, 0, 0, -1, 0, 0, 0, 0]
    elif len(camera) == 5:
        projection, view = _view(camera, size)
    else:
        projection = [2 * gui_scale / W, 0, 0, 0, 0, -2 * gui_scale / H, 0, 0, 0, 0, -0.001, 0, -1, 1, 0, 1]
    blocks_ = blocks(files, view=view, projection=projection, size=size, at=camera[:3], seconds=seconds)
    gl("glUseProgram", p)
    made = []
    for i, (name, data) in enumerate(blocks_.items()):
        index = gl("glGetUniformBlockIndex", p, C.cast(C.c_char_p(name.encode()), C.c_void_p), restype=C.c_uint)
        if index != 0xFFFFFFFF:
            buffer = C.c_uint()
            gl("glGenBuffers", 1, C.cast(C.pointer(buffer), C.c_void_p))
            gl("glBindBufferBase", 0x8A11, i, buffer.value)
            gl("glBufferData", 0x8A11, len(data), C.cast(C.c_char_p(data), C.c_void_p), 0x88E4)
            gl("glUniformBlockBinding", p, index, i)
            made.append(("glDeleteBuffers", buffer))

    def texture(unit, tw, th, data):
        t = C.c_uint()
        gl("glGenTextures", 1, C.cast(C.pointer(t), C.c_void_p))
        gl("glActiveTexture", 0x84C0 + unit)
        gl("glBindTexture", 0x0DE1, t.value)
        gl("glTexImage2D", 0x0DE1, 0, 0x8058, tw, th, 0, 0x1908, 0x1401, C.cast(C.c_char_p(bytes(data)), C.c_void_p) if data else None)
        for key in (0x2800, 0x2801):
            gl("glTexParameteri", 0x0DE1, key, 0x2600)
        made.append(("glDeleteTextures", t))
        return t.value
    scene = None
    if not isinstance(background, (tuple, list)):
        bw, bh, px = kit.read_png(background)
        if (bw, bh) != (W, H):
            raise kit.KitError(f"the background is {bw}x{bh}, the picture {W}x{H}")
        scene = b"".join(bytes(px[y * W * 4:(y + 1) * W * 4]) for y in range(H - 1, -1, -1))
        background = (0, 0, 0)
    target = texture(5, W, H, scene)
    light = bytearray(b"\xff" * 1024)
    for y in range(16):
        light[y * 64:y * 64 + 4] = bytes((*((daylight,) * 3 if isinstance(daylight, int) else daylight), 255))      # no lamp, full sky
    texture(2, 16, 16, light)
    for name, unit in (("Sampler0", 0), ("Sampler2", 2)):
        where = gl("glGetUniformLocation", p, C.cast(C.c_char_p(name.encode()), C.c_void_p), restype=C.c_int)
        if where >= 0:
            gl("glUniform1i", where, unit)
    frame = C.c_uint()
    gl("glGenFramebuffers", 1, C.cast(C.pointer(frame), C.c_void_p))
    made.append(("glDeleteFramebuffers", frame))
    gl("glBindFramebuffer", 0x8D40, frame.value)
    gl("glFramebufferTexture2D", 0x8D40, 0x8CE0, 0x0DE1, target, 0)
    gl("glViewport", 0, 0, W, H)
    if scene is None:
        gl("glClearColor", *(c / 255 for c in background), 1.0)
        gl("glClear", 0x4000)
    gl("glEnable", 0x0BE2)
    gl("glBlendFuncSeparate", 0x0302, 0x0303, 1, 0x0303)
    array, buffer = C.c_uint(), C.c_uint()
    gl("glGenVertexArrays", 1, C.cast(C.pointer(array), C.c_void_p))
    gl("glBindVertexArray", array.value)
    gl("glGenBuffers", 1, C.cast(C.pointer(buffer), C.c_void_p))
    gl("glBindBuffer", 0x8892, buffer.value)
    made += [("glDeleteBuffers", buffer), ("glDeleteVertexArrays", array)]
    for gid, color, opacity in items:
        w, h, px = kit.read_png(gid if isinstance(gid, tuple) else files[f"assets/{kit.NS}/textures/{manifest['glyphs'][gid]['texture']}"])
        sheet = bytearray(256 * 256 * 4)                                # the game packs glyphs into 256 x 256 sheets
        for y in range(h):
            sheet[(y * 256) * 4:(y * 256 + w) * 4] = px[y * w * 4:(y + 1) * w * 4]
        texture(0, 256, 256, sheet)
        if face_on:
            s, v = face_on[0] / 2, face_on[1] / 2
            corners = [(-s, v, -6.0), (-s, -v, -6.0), (s, -v, -6.0), (s, v, -6.0)]
        elif len(camera) == 5:
            corners = [(-0.1, 0.1, 0.0), (-0.1, -0.1, 0.0), (0.1, -0.1, 0.0), (0.1, 0.1, 0.0)]
        else:
            x = gw // 2 + shift
            corners = [(x, 10, 0), (x, 10 + h, 0), (x + w, 10 + h, 0), (x + w, 10, 0)]
        uv = [(0.01 / 256, 0.01 / 256), (0.01 / 256, (h - 0.01) / 256), ((w - 0.01) / 256, (h - 0.01) / 256), ((w - 0.01) / 256, 0.01 / 256)]
        data = b"".join(struct.pack("3f4f2f2h", *map(float, corners[i]), *((c + nudge) / 255 for c in (*color, opacity)), *uv[i], 240, 240) for i in range(4))
        data = bytes(40 * first) + data
        gl("glBufferData", 0x8892, len(data), C.cast(C.c_char_p(data), C.c_void_p), 0x88E4)
        for name, count, kind, normal, at in (("Position", 3, 0x1406, 0, 0), ("Color", 4, 0x1406, 0, 12), ("UV0", 2, 0x1406, 0, 28), ("UV2", 2, 0x1402, -1, 36)):
            where = gl("glGetAttribLocation", p, C.cast(C.c_char_p(name.encode()), C.c_void_p), restype=C.c_int)
            if where < 0:
                continue
            gl("glEnableVertexAttribArray", where)
            if normal < 0:
                gl("glVertexAttribIPointer", where, count, kind, 40, C.c_void_p(at))
            else:
                gl("glVertexAttribPointer", where, count, kind, normal, 40, C.c_void_p(at))
        gl("glDrawArrays", 0x0006, first, 4)
    pixels = C.create_string_buffer(W * H * 4)
    gl("glPixelStorei", 0x0D05, 1)
    gl("glReadPixels", 0, 0, W, H, 0x1908, 0x1401, C.cast(pixels, C.c_void_p))
    error = gl("glGetError", restype=C.c_uint)
    for name, value in made:
        gl(name, 1, C.cast(C.pointer(value), C.c_void_p))
    if error:
        raise kit.KitError(f"OpenGL error 0x{error:04X} while drawing {', '.join(str(i[0])[:40] for i in items)}")
    rows = b"".join(pixels.raw[y * W * 4:(y + 1) * W * 4] for y in range(H - 1, -1, -1))
    if out is not None:
        Path(out).write_bytes(kit.write_png(W, H, rows))
    return rows


def armour_boxes(part, limbs=(), bare=False) -> list[tuple]:
    """The boxes of one vanilla armour piece as the game sends them: (corners, normal, uv) per quad, corners in the game's order: upper right
    in the texture, upper left, lower left, lower right. Pixels, y up, the figure looks towards +z. limbs: {"arm": degrees, "leg": degrees}.
    bare: the boxes of the body instead."""
    out, limbs = [], dict(limbs)
    rows = {0: [((0, 28, 0), (8, 8, 8), 1.0, (0, 0), False, 0), ((0, 28, 0), (8, 8, 8), 1.5, (32, 0), False, 0)],
            1: [((0, 18, 0), (8, 12, 4), 1.0, (16, 16), False, 0), ((-6, 18, 0), (4, 12, 4), 1.0, (40, 16), False, "arm"), ((6, 18, 0), (4, 12, 4), 1.0, (40, 16), True, "arm")],
            2: [((0, 18, 0), (8, 12, 4), 0.5, (16, 16), False, 0), ((-2, 6, 0), (4, 12, 4), 0.4, (0, 16), False, "leg"), ((2, 6, 0), (4, 12, 4), 0.4, (0, 16), True, "leg")],
            3: [((-2, 6, 0), (4, 12, 4), 0.9, (0, 16), False, "leg"), ((2, 6, 0), (4, 12, 4), 0.9, (0, 16), True, "leg")]}[part]
    for middle, (w, h, d), grow, (u, v), mirror, limb in rows:
        grow = 0.0 if bare else grow
        x, y, z, side = w / 2 + grow, h / 2 + grow, d / 2 + grow, -1 if mirror else 1
        # name: normal, corners as signs, box in the texture (left, upper, right, lower)
        faces = [((0, 1, 0), ((1, 1, -1), (-1, 1, -1), (-1, 1, 1), (1, 1, 1)), (u + d, v, u + d + w, v + d)), ((0, -1, 0), ((1, -1, -1), (-1, -1, -1), (-1, -1, 1), (1, -1, 1)), (u + d + w, v, u + d + 2 * w, v + d)),
                 ((-1, 0, 0), ((-1, 1, 1), (-1, 1, -1), (-1, -1, -1), (-1, -1, 1)), (u, v + d, u + d, v + d + h)), ((0, 0, 1), ((1, 1, 1), (-1, 1, 1), (-1, -1, 1), (1, -1, 1)), (u + d, v + d, u + d + w, v + d + h)),
                 ((1, 0, 0), ((1, 1, -1), (1, 1, 1), (1, -1, 1), (1, -1, -1)), (u + d + w, v + d, u + 2 * d + w, v + d + h)), ((0, 0, -1), ((-1, 1, -1), (1, 1, -1), (1, -1, -1), (-1, -1, -1)), (u + 2 * d + w, v + d, u + 2 * d + 2 * w, v + d + h))]
        angle = math.radians(limbs.get(limb, 0)) * side
        c, s = math.cos(angle), math.sin(angle)
        for normal, corners, (u0, v0, u1, v1) in faces:
            def swing(p, pivot=h / 2 - (2 if limb == "arm" else 0)):
                a, b = p[1] - pivot, p[2]
                return p[0], a * c - b * s + pivot, a * s + b * c
            quad = [(tuple(m + q for m, q in zip(middle, swing((side * i * x, j * y, k * z)))), (uu / 64, vv / 32)) for (i, j, k), (uu, vv) in zip(corners, ((u1, v0), (u0, v0), (u0, v1), (u1, v1)))]
            zero = swing((0.0, 0.0, 0.0))
            out.append((quad[::-1] if mirror else quad, tuple(a - b for a, b in zip(swing((side * normal[0], normal[1], normal[2])), zero))))
    return out


def render_armour(files, colors, *, yaw=25.0, pitch=8.0, size=(330, 480), background=(66, 60, 88), limbs=(), body=None, first=0) -> bytes:
    """The clothes of wardrobe_kit on a figure, through the real shader for worn armour. colors: dyed_color of head, chest, legs and feet, None = nothing.
    body: draws the bare figure first in this colour. first: number of the first vertex. Returns RGBA bytes, upper row first."""
    gl, (W, H) = context(), size
    p = gl.program(*sources(files, "entity", "entity", ("ALPHA_CUTOUT 0.1", "NO_OVERLAY", "PER_FACE_LIGHTING")))
    a, b, unit = math.radians(yaw), math.radians(pitch), 0.05859
    ca, sa, cb, sb, k = math.cos(a), math.sin(a), math.cos(b), math.sin(b), 2 / (38 * unit)
    view = [ca, sa * sb, -sa * cb, 0, 0, cb, sb, 0, sa, -ca * sb, ca * cb, 0, 0, 0, 0, 1]
    blocks_ = blocks(files, view=view, projection=[k * H / W, 0, 0, 0, 0, k, 0, 0, 0, 0, -0.1, 0, 0, 0, 0, 1], size=size)
    made, pointer = [], lambda v: C.cast(C.pointer(v), C.c_void_p)

    def make(what, release):
        name = C.c_uint()
        gl(what, 1, pointer(name))
        made.append((release, name))
        return name.value
    gl("glUseProgram", p)
    for i, (name, data) in enumerate(blocks_.items()):
        index = gl("glGetUniformBlockIndex", p, C.cast(C.c_char_p(name.encode()), C.c_void_p), restype=C.c_uint)
        if index != 0xFFFFFFFF:
            buffer = make("glGenBuffers", "glDeleteBuffers")
            gl("glBindBufferBase", 0x8A11, i, buffer)
            gl("glBufferData", 0x8A11, len(data), C.cast(C.c_char_p(data), C.c_void_p), 0x88E4)
            gl("glUniformBlockBinding", p, index, i)

    def texture(unit_, w, h, data):
        t = make("glGenTextures", "glDeleteTextures")
        gl("glActiveTexture", 0x84C0 + unit_)
        gl("glBindTexture", 0x0DE1, t)
        gl("glTexImage2D", 0x0DE1, 0, 0x8058, w, h, 0, 0x1908, 0x1401, C.cast(C.c_char_p(bytes(data)), C.c_void_p) if data else None)
        for key in (0x2800, 0x2801):
            gl("glTexParameteri", 0x0DE1, key, 0x2600)
        return t
    target = texture(5, W, H, None)
    texture(2, 16, 16, b"\xff" * 1024)
    for name, unit_ in (("Sampler0", 0), ("Sampler2", 2)):
        where = gl("glGetUniformLocation", p, C.cast(C.c_char_p(name.encode()), C.c_void_p), restype=C.c_int)
        if where >= 0:
            gl("glUniform1i", where, unit_)
    gl("glBindFramebuffer", 0x8D40, make("glGenFramebuffers", "glDeleteFramebuffers"))
    gl("glFramebufferTexture2D", 0x8D40, 0x8CE0, 0x0DE1, target, 0)
    gl("glBindRenderbuffer", 0x8D41, make("glGenRenderbuffers", "glDeleteRenderbuffers"))
    gl("glRenderbufferStorage", 0x8D41, 0x81A6, W, H)
    gl("glFramebufferRenderbuffer", 0x8D40, 0x8D00, 0x8D41, made[-1][1].value)
    gl("glViewport", 0, 0, W, H)
    gl("glDisable", 0x0BE2)
    gl("glEnable", 0x0B71)
    gl("glDepthFunc", 0x0203)
    gl("glClearColor", *(c / 255 for c in background), 1.0)
    gl("glClear", 0x4100)
    gl("glBindVertexArray", make("glGenVertexArrays", "glDeleteVertexArrays"))
    gl("glBindBuffer", 0x8892, make("glGenBuffers", "glDeleteBuffers"))

    def draw(quads, color, sheet):
        texture(0, sheet[0], sheet[1], sheet[2])
        data = b"".join(struct.pack("3f4f2f2h3f", *(q * unit - (16 * unit if i == 1 else 0) for i, q in enumerate(at)), *(c / 255 for c in color), 1.0, *uv, 240, 240, *normal)
                        for quad, normal in quads for i in (0, 1, 2, 3) for at, uv in (quad[i],))
        data = bytes(52 * first) + data
        gl("glBufferData", 0x8892, len(data), C.cast(C.c_char_p(data), C.c_void_p), 0x88E4)
        for name, count, kind, at in (("Position", 3, 0x1406, 0), ("Color", 4, 0x1406, 12), ("UV0", 2, 0x1406, 28), ("UV2", 2, 0x1402, 36), ("Normal", 3, 0x1406, 40)):
            where = gl("glGetAttribLocation", p, C.cast(C.c_char_p(name.encode()), C.c_void_p), restype=C.c_int)
            if where >= 0:
                gl("glEnableVertexAttribArray", where)
                gl("glVertexAttribIPointer", where, count, kind, 52, C.c_void_p(at)) if name == "UV2" else gl("glVertexAttribPointer", where, count, kind, 0, 52, C.c_void_p(at))
        for i in range(len(quads)):
            gl("glDrawArrays", 0x0006, first + 4 * i, 4)
    if body:
        for part in (0, 1, 3):
            draw(armour_boxes(part, limbs, bare=True), body, (1, 1, b"\xff" * 4))
    for part, color in enumerate(colors):
        if color is not None:
            name = ("head", "chest", "legs", "feet")[part]
            for layer in ("", "_2"):                                    # since 26.3 the clothes have a layer for each box
                sheet = f"assets/{kit.NS}/textures/entity/equipment/{'humanoid_leggings' if part == 2 else 'humanoid'}/wardrobe_{name}{layer}.png"
                if not layer or sheet in files:
                    draw(armour_boxes(part, limbs), (color >> 16, color >> 8 & 255, color & 255), kit.read_png(files[sheet]))
    pixels = C.create_string_buffer(W * H * 4)
    gl("glPixelStorei", 0x0D05, 1)
    gl("glReadPixels", 0, 0, W, H, 0x1908, 0x1401, C.cast(pixels, C.c_void_p))
    error = gl("glGetError", restype=C.c_uint)
    gl("glDisable", 0x0B71)
    for name, value in made:
        gl(name, 1, pointer(value))
    if error:
        raise kit.KitError(f"OpenGL error 0x{error:04X} while drawing the clothes")
    return b"".join(pixels.raw[y * W * 4:(y + 1) * W * 4] for y in range(H - 1, -1, -1))


def render_item(files, art, color=(255, 255, 255), *, size=(256, 256), seconds=100.0, background=(66, 60, 88), defines=()) -> bytes:
    """An item texture on a flat piece of cardboard, through the real shader for items. art: path, PNG or (width, height, RGBA) with stamped pixels.
    Returns RGBA bytes, upper row first."""
    gl, (W, H) = context(), size
    p = gl.program(*sources(files, "rendertype_item_entity_translucent_cull", "item", defines, late=("ALPHA_CUTOUT 0.1",)))
    ident = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    w, h, px = kit.read_png(art)
    quad = [(-0.9, 0.9, 0.0, 0.0), (-0.9, -0.9, 0.0, 1.0), (0.9, -0.9, 1.0, 1.0), (0.9, 0.9, 1.0, 0.0)]
    data = b"".join(struct.pack("3f4f2f2h2h3f", x, y, 0.0, *(c / 255 for c in color), 1.0, u, v, 0, 10, 240, 240, 0.0, 0.0, 1.0) for x, y, u, v in quad)
    layout = (("Position", 3, 0x1406, 0), ("Color", 4, 0x1406, 12), ("UV0", 2, 0x1406, 28), ("UV1", 2, 0x1402, 36), ("UV2", 2, 0x1402, 40), ("Normal", 3, 0x1406, 44))
    return _picture(gl, p, blocks(files, view=ident, projection=ident, size=size, seconds=seconds), {"Sampler0": (w, h, px), "Sampler1": (16, 16, b"\xff" * 1024), "Sampler2": (16, 16, b"\xff" * 1024)},
                    data, 56, layout, size, background)


def render_sky(files, fog_end=1024.0, camera=(20.0, -20.0), *, size=(320, 180), seconds=100.0, sky=(0.47, 0.65, 1.0), fog=(0.75, 0.85, 1.0), fog_start=0.0) -> bytes:
    """The sky disc through the real sky shader. fog_end: the attribute visual/fog_end_distance, which chooses a mood. camera: yaw, pitch. Returns RGBA bytes, upper row first."""
    gl = context()
    p = gl.program(*sources(files, "sky", "sky"))
    projection, view = _view((0, 0, 0, *camera), size)
    around = [(0.0, 16.0, 0.0)] + [(512.0 * math.cos(math.radians(a)), 16.0, 512.0 * math.sin(math.radians(a))) for a in range(-180, 181, 45)]
    data = b"".join(struct.pack("3f", *v) for v in around)
    fogs = (*fog, 1.0, fog_start, fog_end, 180.0, 192.0, 192.0, 2048.0)
    return _picture(gl, p, blocks(files, view=view, projection=projection, size=size, seconds=seconds, fog=fogs, modulator=(*sky, 1.0)), {}, data, 12, (("Position", 3, 0x1406, 0),), size, [round(c * 255) for c in fog])


def render_screen(files, name, picture, blocks_away=None, *, since=99.0, seconds=100.0) -> bytes:
    """A screen effect of 26.3 and later on a screenshot (path, PNG or (width, height, RGBA)), without the game. blocks_away: distance of every pixel as floats,
    upper row first; without it everything is 12 blocks away. since: seconds after the effect was switched on. Returns RGBA bytes, upper row first."""
    import array
    import shader_port
    gl, (w, h, px) = context(), kit.read_png(picture)
    chain = json.loads(files[f"assets/{kit.NS}/post_effect/{name}.json"])["passes"][2]
    vertex, fragment = (shader_port.with_defines(shader_port.flatten(files, f"assets/{kit.NS}/shaders/post/{f}"), ("gl_VertexIndex gl_VertexID",)) for f in ("screen.vsh", f"{name.removesuffix('_out')}.fsh"))
    p = gl.program(vertex, fragment)
    value = {u["name"]: u["value"] for u in chain["uniforms"]["Effect"]}
    turned = lambda raw, size: b"".join(raw[y * w * size:(y + 1) * w * size] for y in range(h - 1, -1, -1))
    away = array.array("f", blocks_away) if blocks_away is not None else array.array("f", [12.0]) * (w * h)
    began = int((seconds - since) / 1200.0 % 1.0 * 16777216)
    samplers = {"InSampler": (w, h, turned(bytes(px), 4)), "DepthSampler": (w, h, array.array("f", turned(array.array("f", (0.05 / max(d, 0.05) for d in away)).tobytes(), 4))),
                "StartSampler": (1, 1, bytes((began >> 16, began >> 8 & 255, began & 255, 128 if since < value["Seconds"] else 255)))}
    for q in chain["inputs"]:
        if "location" in q:
            samplers["SheetSampler"] = kit.read_png(files[f"assets/{kit.NS}/textures/effect/{q['location'].split(':')[1]}.png"])
    ident = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    uniforms = {"Globals": blocks({kit.CORE + "core/x": b"#define MCK_GAME 2603"}, view=ident, projection=ident, size=(w, h), seconds=seconds)["Globals"],
                "SamplerInfo": struct.pack("8f", w, h, w, h, 0, 0, 0, 0), "Effect": struct.pack("8f", *value["Tint"], value["Strength"], value["Seconds"], value["Way"], 0)}
    return _picture(gl, p, uniforms, samplers, bytes(12), 4, (), (w, h), (0, 0, 0))


def _picture(gl, p, uniforms, samplers, data, stride, layout, size, background) -> bytes:
    """One triangle fan with a finished program."""
    (W, H), made = size, []
    pointer = lambda v: C.cast(C.pointer(v), C.c_void_p)

    def make(what, release):
        name = C.c_uint()
        gl(what, 1, pointer(name))
        made.append((release, name))
        return name.value

    def texture(unit, w, h, px):
        t = make("glGenTextures", "glDeleteTextures")
        gl("glActiveTexture", 0x84C0 + unit)
        gl("glBindTexture", 0x0DE1, t)
        if hasattr(px, "typecode"):                                   # whole numbers would lose the distance
            gl("glTexImage2D", 0x0DE1, 0, 0x822E, w, h, 0, 0x1903, 0x1406, C.cast(C.c_char_p(px.tobytes()), C.c_void_p))
        else:
            gl("glTexImage2D", 0x0DE1, 0, 0x8058, w, h, 0, 0x1908, 0x1401, C.cast(C.c_char_p(bytes(px)), C.c_void_p) if px else None)
        for key in (0x2800, 0x2801):
            gl("glTexParameteri", 0x0DE1, key, 0x2600)
        return t
    gl("glUseProgram", p)
    for i, (name, raw) in enumerate(uniforms.items()):
        index = gl("glGetUniformBlockIndex", p, C.cast(C.c_char_p(name.encode()), C.c_void_p), restype=C.c_uint)
        if index != 0xFFFFFFFF:
            buffer = make("glGenBuffers", "glDeleteBuffers")
            gl("glBindBufferBase", 0x8A11, i, buffer)
            gl("glBufferData", 0x8A11, len(raw), C.cast(C.c_char_p(raw), C.c_void_p), 0x88E4)
            gl("glUniformBlockBinding", p, index, i)
    target = texture(7, W, H, None)
    for unit, (name, art) in enumerate(samplers.items()):
        texture(unit, *art)
        where = gl("glGetUniformLocation", p, C.cast(C.c_char_p(name.encode()), C.c_void_p), restype=C.c_int)
        if where >= 0:
            gl("glUniform1i", where, unit)
    gl("glBindFramebuffer", 0x8D40, make("glGenFramebuffers", "glDeleteFramebuffers"))
    gl("glFramebufferTexture2D", 0x8D40, 0x8CE0, 0x0DE1, target, 0)
    gl("glViewport", 0, 0, W, H)
    gl("glClearColor", *(c / 255 for c in background), 1.0)
    gl("glClear", 0x4000)
    gl("glDisable", 0x0B71)
    gl("glEnable", 0x0BE2)
    gl("glBlendFuncSeparate", 0x0302, 0x0303, 1, 0x0303)
    gl("glBindVertexArray", make("glGenVertexArrays", "glDeleteVertexArrays"))
    gl("glBindBuffer", 0x8892, make("glGenBuffers", "glDeleteBuffers"))
    gl("glBufferData", 0x8892, len(data), C.cast(C.c_char_p(data), C.c_void_p), 0x88E4)
    for name, count, kind, at in layout:
        where = gl("glGetAttribLocation", p, C.cast(C.c_char_p(name.encode()), C.c_void_p), restype=C.c_int)
        if where >= 0:
            gl("glEnableVertexAttribArray", where)
            gl("glVertexAttribIPointer", where, count, kind, stride, C.c_void_p(at)) if kind == 0x1402 else gl("glVertexAttribPointer", where, count, kind, 0, stride, C.c_void_p(at))
    gl("glDrawArrays", 0x0006, 0, len(data) // stride)
    pixels = C.create_string_buffer(W * H * 4)
    gl("glPixelStorei", 0x0D05, 1)
    gl("glReadPixels", 0, 0, W, H, 0x1908, 0x1401, C.cast(pixels, C.c_void_p))
    error = gl("glGetError", restype=C.c_uint)
    for name, value in made:
        gl(name, 1, pointer(value))
    if error:
        raise kit.KitError(f"OpenGL error 0x{error:04X}")
    return b"".join(pixels.raw[y * W * 4:(y + 1) * W * 4] for y in range(H - 1, -1, -1))


def main() -> int:
    """python3 core_shader_gl.py: compile and link every shader of the kit with the driver of this machine, every feature alone and all of
    them together. EGL on Linux, CGL on a Mac. Exit code 1 if the driver refuses one, 2 if there is no OpenGL."""
    try:
        gl = context()
    except GLUnavailable as e:
        print(e)
        return 2
    print(" | ".join((gl("glGetString", n, restype=C.c_char_p) or b"?").decode(errors="replace") for n in (0x1F00, 0x1F01, 0x1F02, 0x8B8C)))
    options = {n: {} for n in kit.FEATURES}
    options["hide_hud"] = {"pieces": ["hearts", "xp_level", "bossbar_white"]}
    options["gauges"] = {"gauges": [{"id": "hp", "kind": "bar", "size": [60, 7]}, {"id": "dash", "kind": "dial", "slot": "bottom_right"}]}
    options["images"] = {"images": [{"id": "dot", "art": (4, 4, b"\xff" * 64), "slot": "top"}]}
    bad = 0
    for title, names in [*((n, [n]) for n in options), ("everything", list(options))]:
        problems = compile_pack(kit.compose({n: options[n] for n in names})[0])
        print(f"{title}: {'ok' if not problems else 'FAILED'}", *problems, sep="\n  ")
        bad += len(problems)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
