"""Offline OpenGL helper for core_shader_kit.py: compile a pack's shaders and draw one glyph without the game.

Uses the system's EGL and OpenGL (Mesa's software renderer is enough) through ctypes, no window, no extra package.
The vanilla include files are replaced by the kit's own interface stubs, so no client jar is needed.
A driver that accepts a shader here can still differ from a player's driver; the real client stays the final test.
"""

from __future__ import annotations

import ctypes as C
import ctypes.util
import json
import re
import struct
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

    def __call__(self, name, *args, restype=None):
        address = self.egl.eglGetProcAddress(name.encode())
        types = [C.c_float if isinstance(a, float) else C.c_ssize_t if isinstance(a, int) and abs(a) > 1 << 31 else C.c_int if isinstance(a, int) else C.c_void_p for a in args]
        return C.CFUNCTYPE(restype, *types)(address)(*args)

    def program(self, vertex: str, fragment: str) -> int:
        """Compile and link, or raise KitError with the driver's message."""
        p = self("glCreateProgram", restype=C.c_uint)
        for kind, source in ((0x8B31, vertex), (0x8B30, fragment)):
            s = self("glCreateShader", kind, restype=C.c_uint)
            text = C.c_char_p(source.encode())
            self("glShaderSource", s, 1, C.cast(C.pointer(text), C.c_void_p), None)
            self("glCompileShader", s)
            self._status(s, "glGetShaderiv", 0x8B81, "glGetShaderInfoLog", source)
            self("glAttachShader", p, s)
        self("glLinkProgram", p)
        self._status(p, "glGetProgramiv", 0x8B82, "glGetProgramInfoLog", "")
        return p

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


def compile_pack(files) -> list[str]:
    """Driver messages for every program of the pack, in every variant the game uses."""
    gl, problems = context(), []
    names = sorted({p[len(kit.CORE):-4] for p in files if p.startswith(kit.CORE + "core/")})
    for name in names:
        vsh, fsh = (f"{kit.CORE}{name}.{s}" for s in ("vsh", "fsh"))
        if vsh not in files and not name.endswith("lightmap") or fsh not in files:
            problems.append(f"{name}: only one of the two stages is in the pack, so it was not compiled")
            continue
        for defines in VARIANTS.get(name.split("/")[1], [()]):
            try:
                gl.program(_defined(kit.flatten(files, vsh), defines) if vsh in files else SCREENQUAD, _defined(kit.flatten(files, fsh), defines))
            except kit.KitError as e:
                problems.append(f"{name} {' '.join(defines)}: {e}")
    return problems


def render_glyph(files, gid, out, color=(255, 255, 255), opacity=255, seconds=100.0, size=(1280, 720), gui_scale=3, background=(96, 128, 112), blocks=6.0):
    """Draw one stamped glyph as the game would: overlays, gauges and images on a screen, world effects face on."""
    manifest = json.loads(files[kit.MANIFEST])
    if gid not in manifest["glyphs"]:
        raise kit.KitError(f"no glyph {gid!r}; the pack has {', '.join(manifest['glyphs'])}")
    g = manifest["glyphs"][gid]
    w, h, px = kit.read_png(files[f"assets/{kit.NS}/textures/{g['texture']}"])
    world, gl = g["kind"] == "world", context()
    if g["kind"] == "sky":
        raise kit.KitError("a sky needs a camera; look at it in the game")
    if world:
        size = (720, 720)
    p = gl.program(*(kit.flatten(files, f"{kit.CORE}core/rendertype_text.{s}") for s in ("vsh", "fsh")))
    W, H = size
    gw, gh = W / gui_scale, H / gui_scale
    ident = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    if world:                                                          # quad of `blocks` size in front of a perspective camera
        near = [2.0 / blocks, 0, 0, 0, 0, 2.0 / blocks, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0]
        s = blocks / 2
        corners = [(-s, s, -1.0), (-s, -s, -1.0), (s, -s, -1.0), (s, s, -1.0)]
        projection = near
    else:
        projection = [2 / gw, 0, 0, 0, 0, -2 / gh, 0, 0, 0, 0, -0.001, 0, -1, 1, 0, 1]
        corners = [(10, 10, 0), (10, 10 + h, 0), (10 + w, 10 + h, 0), (10 + w, 10, 0)]
    far = 3.4e38
    blocks_ = {
        "DynamicTransforms": struct.pack("16f", *ident) + struct.pack("4f", 1, 1, 1, 1) + struct.pack("4f", 0, 0, 0, 0) + struct.pack("16f", *ident),
        "Projection": struct.pack("16f", *projection),
        "Globals": struct.pack("4i3f4x2f2f2i", 0, 64, 0, 0, 0, 0, 0, W, H, 1.0, seconds / 1200.0 % 1.0, 0, 0),
        "Fog": struct.pack("10f", 0, 0, 0, 0, far, far, far, far, far, far) + bytes(8),
    }
    gl("glUseProgram", p)
    for i, (name, data) in enumerate(blocks_.items()):
        index = gl("glGetUniformBlockIndex", p, C.cast(C.c_char_p(name.encode()), C.c_void_p), restype=C.c_uint)
        if index != 0xFFFFFFFF:
            buffer = C.c_uint()
            gl("glGenBuffers", 1, C.cast(C.pointer(buffer), C.c_void_p))
            gl("glBindBufferBase", 0x8A11, i, buffer.value)
            gl("glBufferData", 0x8A11, len(data), C.cast(C.c_char_p(data), C.c_void_p), 0x88E4)
            gl("glUniformBlockBinding", p, index, i)

    def texture(unit, tw, th, data):
        t = C.c_uint()
        gl("glGenTextures", 1, C.cast(C.pointer(t), C.c_void_p))
        gl("glActiveTexture", 0x84C0 + unit)
        gl("glBindTexture", 0x0DE1, t.value)
        gl("glTexImage2D", 0x0DE1, 0, 0x8058, tw, th, 0, 0x1908, 0x1401, C.cast(C.c_char_p(bytes(data)), C.c_void_p) if data else None)
        for key in (0x2800, 0x2801):
            gl("glTexParameteri", 0x0DE1, key, 0x2600)
        return t.value
    target = texture(5, W, H, None)
    sheet = bytearray(256 * 256 * 4)                                    # the game packs glyphs into 256 x 256 sheets
    for y in range(h):
        sheet[(y * 256) * 4:(y * 256 + w) * 4] = px[y * w * 4:(y + 1) * w * 4]
    texture(0, 256, 256, sheet)
    texture(2, 16, 16, b"\xff" * 1024)
    for name, unit in (("Sampler0", 0), ("Sampler2", 2)):
        where = gl("glGetUniformLocation", p, C.cast(C.c_char_p(name.encode()), C.c_void_p), restype=C.c_int)
        if where >= 0:
            gl("glUniform1i", where, unit)
    frame = C.c_uint()
    gl("glGenFramebuffers", 1, C.cast(C.pointer(frame), C.c_void_p))
    gl("glBindFramebuffer", 0x8D40, frame.value)
    gl("glFramebufferTexture2D", 0x8D40, 0x8CE0, 0x0DE1, target, 0)
    gl("glViewport", 0, 0, W, H)
    gl("glClearColor", *(c / 255 for c in background), 1.0)
    gl("glClear", 0x4000)
    gl("glEnable", 0x0BE2)
    gl("glBlendFuncSeparate", 0x0302, 0x0303, 1, 0x0303)
    uv = [(0.01 / 256, 0.01 / 256), (0.01 / 256, (h - 0.01) / 256), ((w - 0.01) / 256, (h - 0.01) / 256), ((w - 0.01) / 256, 0.01 / 256)]
    data = b"".join(struct.pack("3f4B2f2h", *map(float, corners[i]), *color, opacity, *uv[i], 240, 240) for i in range(4))
    array, buffer = C.c_uint(), C.c_uint()
    gl("glGenVertexArrays", 1, C.cast(C.pointer(array), C.c_void_p))
    gl("glBindVertexArray", array.value)
    gl("glGenBuffers", 1, C.cast(C.pointer(buffer), C.c_void_p))
    gl("glBindBuffer", 0x8892, buffer.value)
    gl("glBufferData", 0x8892, len(data), C.cast(C.c_char_p(data), C.c_void_p), 0x88E4)
    for name, count, kind, normal, at in (("Position", 3, 0x1406, 0, 0), ("Color", 4, 0x1401, 1, 12), ("UV0", 2, 0x1406, 0, 16), ("UV2", 2, 0x1402, -1, 24)):
        where = gl("glGetAttribLocation", p, C.cast(C.c_char_p(name.encode()), C.c_void_p), restype=C.c_int)
        if where < 0:
            continue
        gl("glEnableVertexAttribArray", where)
        if normal < 0:
            gl("glVertexAttribIPointer", where, count, kind, 28, C.c_void_p(at))
        else:
            gl("glVertexAttribPointer", where, count, kind, normal, 28, C.c_void_p(at))
    gl("glDrawArrays", 0x0006, 0, 4)
    pixels = C.create_string_buffer(W * H * 4)
    gl("glPixelStorei", 0x0D05, 1)
    gl("glReadPixels", 0, 0, W, H, 0x1908, 0x1401, C.cast(pixels, C.c_void_p))
    error = gl("glGetError", restype=C.c_uint)
    if error:
        raise kit.KitError(f"OpenGL error 0x{error:04X} while drawing {gid}")
    rows = [pixels.raw[y * W * 4:(y + 1) * W * 4] for y in range(H - 1, -1, -1)]
    Path(out).write_bytes(kit.write_png(W, H, b"".join(rows)))
