"""Starts the server folders that the kit makes the way a double click does:  python -B tests/start_files_e2e.py -v

start.bat runs through cmd in a console of its own, start.command through bash in a terminal, in a folder with spaces and
Vietnamese letters. The server is a tiny Java class made here: it writes down how it was started, repeats what is typed and ends
at the word stop. No Minecraft file is loaded, and nothing comes from the internet.

Needs a JDK, and for the choice between versions JAVA_HOME_17_*, JAVA_HOME_21_* and JAVA_HOME_25_*, as GitHub sets them. Without
them Linux and macOS use one Java that claims to be the others. Windows also needs:  pip install pywinpty
"""
from __future__ import annotations

import codecs
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mckit_project  # noqa: E402
import mckit_ship  # noqa: E402
import mckit_try  # noqa: E402
import mckit_version  # noqa: E402
import server_setup  # noqa: E402
from plain_java import plain_java  # noqa: E402

WINDOWS = os.name == "nt"
EXE = "java.exe" if WINDOWS else "java"
HELLO = "Máy chủ đã sẵn sàng, Nguyễn ơi"
NAMED = "Máy chủ của Nguyễn"
SLOW = 90                                                               # seconds; the first Java on a fresh Windows runner takes long
STAND_IN = r"""
import java.io.*;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;

public class StandIn {
    static void note(String line) throws IOException {
        Files.write(Paths.get("run.txt"), (line + "\n").getBytes(StandardCharsets.UTF_8), StandardOpenOption.CREATE, StandardOpenOption.APPEND);
    }
    public static void main(String[] args) throws Exception {
        String claimed = System.getenv("STAND_IN_JAVA");
        note("java " + (claimed != null ? claimed : System.getProperty("java.version").split("\\.")[0]));
        for (String flag : ManagementFactory.getRuntimeMXBean().getInputArguments()) note("flag " + flag);
        note("args " + String.join(" ", args));
        System.out.println("@HELLO@");
        if (Files.exists(Paths.get("crash.txt"))) { System.err.println("Broken on purpose"); System.exit(1); }
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        for (String line; (line = in.readLine()) != null; ) {
            if (line.trim().equals("stop")) { note("stopped"); System.out.println("Goodbye"); return; }
            System.out.println("heard <" + line + ">");
        }
        note("no input");
    }
}
"""


def real_java(version: int) -> Path | None:
    return next((Path(v) for k, v in sorted(os.environ.items()) if re.fullmatch(rf"JAVA_HOME_{version}_\w+", k) and (Path(v) / "bin" / EXE).is_file()), None)


def any_java() -> Path:
    for version in (25, 21, 17):
        if real_java(version):
            return real_java(version)
    found = shutil.which("javac")
    if not found:
        raise unittest.SkipTest("no JDK here")
    return Path(found).resolve().parents[1]


def put_java(version: int, home: Path) -> Path:
    """A Java of this version in the folder HOME: a copy on Windows, a small script that calls the real one elsewhere."""
    real = real_java(version)
    if not real and os.environ.get("CI"):
        raise AssertionError(f"JAVA_HOME_{version}_* is not set, so the choice between versions is not tested")
    if WINDOWS:
        if not real:
            raise unittest.SkipTest(f"JAVA_HOME_{version}_X64 is not set")
        shutil.copytree(real, home, ignore=shutil.ignore_patterns("jmods", "src.zip", "include", "legal", "demo", "man"))
        return home
    (home / "bin").mkdir(parents=True)
    lie = "" if real else f"if [ \"$1\" = -version ]; then echo 'openjdk version \"{version}.0.1\"' >&2; exit 0; fi\nexport STAND_IN_JAVA={version}\n"
    (home / "bin" / "java").write_text(f"#!/bin/sh\n{lie}exec '{(real or any_java()) / 'bin' / 'java'}' \"$@\"\n")
    (home / "bin" / "java").chmod(0o755)
    return home


def pack_answers(port: int) -> bool:
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{port}/pack.zip", timeout=3) as answer:
            return answer.read() == b"the pack"
    except OSError:
        return False


class Window:
    """A console or terminal window with one start file in it. text() is what a person reads there."""

    def __init__(self, folder: Path, variables: dict[str, str]):
        self.raw, self.lock = "", threading.Lock()
        elsewhere = str(folder.parent)                                  # the start file has to find its folder by itself
        if WINDOWS:
            from winpty import PtyProcess
            self.pty = PtyProcess.spawn(["cmd.exe", "/c", str(folder / "start.bat")], cwd=elsewhere, env=variables, dimensions=(60, 240))
        else:
            import fcntl
            import pty
            import termios
            self.end, inner = pty.openpty()
            self.process = subprocess.Popen(["bash", str(folder / "start.command")], cwd=elsewhere, env=variables, stdin=inner, stdout=inner, stderr=inner,
                                            start_new_session=True, preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0))
            os.close(inner)
        self.reader = threading.Thread(target=self.collect, daemon=True)
        self.reader.start()

    def collect(self) -> None:
        letters = codecs.getincrementaldecoder("utf-8")("replace")      # a letter may arrive in two halves
        with contextlib.suppress(EOFError, OSError):
            while True:
                if WINDOWS:
                    piece = self.pty.read(4096)
                else:
                    data = os.read(self.end, 4096)
                    if not data:
                        return
                    piece = letters.decode(data)
                with self.lock:
                    self.raw += piece

    def text(self) -> str:
        with self.lock:
            text = self.raw
        text = re.sub(r"\x1b\][^\x07\x1b]*(\x07|\x1b\\)", "", text)     # window title
        text = re.sub(r"\x1b\[(\d*)C", lambda m: " " * int(m[1] or 1), text)
        text = re.sub(r"\x1b\[[\d;]*H", "\n", text)                     # Windows jumps to a line instead of ending the one before
        return re.sub(r"\x1b\[[\d;?]*[a-zA-Z]", "", text).replace("\r", "")

    def type(self, keys: str) -> None:
        if WINDOWS:
            self.pty.write(keys)
        else:
            os.write(self.end, keys.encode())

    def is_open(self) -> bool:
        return self.pty.isalive() if WINDOWS else self.process.poll() is None

    def close(self) -> None:
        if WINDOWS:
            if self.is_open():
                self.pty.terminate(force=True)
            return
        if self.is_open():
            os.killpg(self.process.pid, 9)
        self.process.wait(10)
        self.reader.join(5)
        os.close(self.end)


class StartFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = Path(tempfile.mkdtemp(prefix="start files ")).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.temp, True)
        source = cls.temp / "StandIn.java"
        source.write_text(STAND_IN.replace("@HELLO@", "".join(c if c.isascii() else f"\\u{ord(c):04x}" for c in HELLO)), encoding="ascii")
        subprocess.run([str(any_java() / "bin" / ("javac.exe" if WINDOWS else "javac")), "--release", "17", "-d", str(cls.temp), str(source)], check=True, timeout=SLOW)
        cls.jar = cls.temp / "stand-in.jar"
        with zipfile.ZipFile(cls.jar, "w") as z:
            z.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\nMain-Class: StandIn\n")
            z.write(cls.temp / "StandIn.class", "StandIn.class")

    def setUp(self) -> None:
        self.base = self.temp / self._testMethodName / NAMED
        self.home = self.base / "Nhà của Nguyễn (x64)"
        self.home.mkdir(parents=True)

    # -- the folders, made by the real generators
    def from_setup(self) -> Path:
        folder = self.base / "server sinh tồn"
        plan = {"minecraft": server_setup.table()["minecraft"], "kind": "survival", "name": NAMED, "players": 5, "host_gb": None, "heap_mb": 512, "bedrock": False, "offline": False, "language": "vi", "owner": "", "plugins": [], "notes": [], "open": []}
        with mock.patch("builtins.print"), mock.patch.object(server_setup, "fetch", side_effect=lambda item, target, store=None: shutil.copyfile(self.jar, target)):
            server_setup.make(server_setup.table(), plan, folder, None, False)
        return folder

    def from_ship(self, minecraft: str = "26.3") -> Path:
        def results(project, state, folder, fresh, real=False):
            (folder / "pack.zip").write_bytes(b"the pack")
            return True, None
        paper = self.base / "paper"
        paper.mkdir()
        shutil.copyfile(self.jar, paper / "paper.jar")
        project = mckit_project.Project(self.base / "dự án", {"name": NAMED, "namespace": "nguyen", "languages": ["vi", "en"], "theme": {}, "parts": [], "minecraft": minecraft})
        with mock.patch.object(mckit_try, "paper", return_value=(paper, "paper")), mock.patch.object(mckit_try, "install", side_effect=results), mock.patch.object(mckit_version, "java_tool", side_effect=lambda name, need: ("java", need)):
            return mckit_ship.make_server(project, {"facts": {"sha1": "0123456789abcdef0123456789abcdef01234567"}, "parts": {}})

    def ready(self, minecraft: str = "26.3") -> Path:
        """Of mckit ship --server, with the question about the EULA answered; there is no Minecraft in it."""
        folder = self.from_ship(minecraft)
        (folder / "eula.txt").write_text("eula=true\n")
        return folder

    # -- the computer: only the Java named here can be found on it
    def computer(self, *on_path: Path, java_home: Path | None = None) -> dict[str, str]:
        if WINDOWS:
            keep = {k: v for k, v in os.environ.items() if "JAVA" not in k.upper() and k.upper() not in ("PATH", "LOCALAPPDATA", "CLASSPATH", "JDK_JAVA_OPTIONS")}
            system = Path(os.environ["SYSTEMROOT"])
            path = [system / "System32", system, system / "System32" / "Wbem"]
            keep["LOCALAPPDATA"] = str(self.home)
        else:
            tools = self.base / "tools"                                 # /usr/bin itself often has a java
            if not tools.is_dir():
                tools.mkdir()
                for name in ("sh", "bash", "dirname", "sed", "grep", "find", "head", "cat"):
                    (tools / name).symlink_to(shutil.which(name))
            path, keep = [tools], {"HOME": str(self.home), "TERM": "xterm", "LANG": "en_US.UTF-8" if sys.platform == "darwin" else "C.UTF-8"}
        keep["PATH"] = os.pathsep.join(str(p) for p in [*path, *(j / "bin" for j in on_path)])
        if java_home:
            keep["JAVA_HOME"] = str(java_home)
        return keep

    def java(self, version: int) -> Path:
        home = self.temp / f"jdk {version}"
        return home if home.is_dir() else put_java(version, home)

    def own_place(self, version: int) -> Path:
        """Where the kit puts the Java it downloads for this user."""
        cache = self.home / ("minecraftkit" if WINDOWS else "Library/Caches/minecraftkit" if sys.platform == "darwin" else ".cache/minecraftkit")
        return cache / "java" / str(version) / f"jdk-{version}.0.1+1"

    # -- what a person does
    def open(self, folder: Path, computer: dict[str, str]) -> Window:
        window = Window(folder, computer)
        self.addCleanup(window.close)
        return window

    def until(self, window: Window, wanted, what: str) -> None:
        end = time.monotonic() + SLOW
        while time.monotonic() < end:
            if wanted():
                return
            time.sleep(0.2)
        self.fail(f"waited {SLOW} s for: {what}. The window says:\n{window.text()}")

    def sees(self, window: Window, words: str) -> None:
        self.until(window, lambda: words in window.text() or not window.is_open(), words)
        if words not in window.text():
            time.sleep(1)                                               # the last words of a window that has closed
        self.assertIn(words, window.text())

    def stays_open_until_a_key(self, window: Window) -> None:
        time.sleep(2)
        self.assertTrue(window.is_open(), f"the window closed before anybody could read it:\n{window.text()}")
        window.type("\r")
        self.until(window, lambda: not window.is_open(), "the window closes after a key")

    def play(self, folder: Path, computer: dict[str, str], ended: str, meanwhile=lambda window: None) -> list[str]:
        """One start, a word, stop, and the key at the end. Returns what the server wrote down."""
        (folder / "run.txt").unlink(missing_ok=True)
        window = self.open(folder, computer)
        self.sees(window, HELLO)
        window.type("say hi\r")
        self.sees(window, "heard <say hi>")
        meanwhile(window)
        window.type("stop\r")
        self.sees(window, "Goodbye")
        self.sees(window, ended)
        self.stays_open_until_a_key(window)
        lines = (folder / "run.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[-1], "stopped")
        return lines

    def look_at_the_files(self, folder: Path) -> None:
        bat = (folder / "start.bat").read_bytes()
        self.assertTrue(bat.startswith(b"@echo off\r\n"))
        self.assertEqual(bat.count(b"\n"), bat.count(b"\r\n"))
        bat.decode("ascii")
        for name in ("start.sh", "start.command"):
            data = (folder / name).read_bytes()
            self.assertTrue(data.startswith(b"#!/bin/sh\n"), name)
            self.assertNotIn(b"\r", data, name)
            data.decode("ascii")
            if not WINDOWS:
                self.assertTrue(os.access(folder / name, os.X_OK), name)

    # -- server_setup.py make
    def test_setup_start_stop_and_start_again(self) -> None:
        folder = self.from_setup()
        self.look_at_the_files(folder)
        for _ in range(2):
            lines = self.play(folder, self.computer(self.java(25)), "The server has ended.")
            self.assertEqual(lines[0], "java 25")
            self.assertLessEqual({"args --nogui", *(f"flag {f}" for f in ("-Xms512M", "-Xmx512M", "-Dfile.encoding=UTF-8", *server_setup.FLAGS))}, set(lines))

    def test_setup_takes_the_java_that_is_new_enough(self) -> None:
        folder = self.from_setup()
        on_path = [self.java(21), self.java(25)] if WINDOWS else [self.java(25)]      # only Windows can list every java of the PATH
        self.assertEqual(self.play(folder, self.computer(*on_path, java_home=self.java(17)), "The server has ended.")[0], "java 25")

    def test_setup_uses_java_of_the_server_folder(self) -> None:
        folder = self.from_setup()
        put_java(25, folder / "java")
        computer = self.computer(self.java(21), java_home=self.java(17))
        self.assertEqual(self.play(folder, computer, "The server has ended.")[0], "java 25")
        with mock.patch.dict(os.environ, {"JAVA_HOME": str(self.java(17))}):
            self.assertEqual(server_setup.java_version(server_setup.java_for(folder, 25)), 25)

    def test_setup_says_which_java_is_missing(self) -> None:
        folder = self.from_setup()
        for computer, found in ((self.computer(self.java(21), java_home=self.java(17)), "(found: 17 21)"), (self.computer(), "(found: none)")):
            window = self.open(folder, computer)
            self.sees(window, f"This server needs Java 25 {found}")
            self.sees(window, "https://adoptium.net/temurin/releases/?version=25")
            self.stays_open_until_a_key(window)
        self.assertFalse((folder / "run.txt").exists(), "started with a Java that is too old")

    def test_setup_window_stays_when_the_server_breaks(self) -> None:
        folder = self.from_setup()
        (folder / "crash.txt").touch()
        window = self.open(folder, self.computer(self.java(25)))
        self.sees(window, "Broken on purpose")
        self.sees(window, "The server has ended.")
        self.stays_open_until_a_key(window)

    # -- mckit ship --server
    def test_ship_start_stop_and_start_again(self) -> None:
        folder = self.ready()
        self.look_at_the_files(folder)
        port = int(re.search(r"127\.0\.0\.1\\:(\d+)/pack", (folder / "server.properties").read_text())[1])
        for memory in ("2G", "1G"):                                     # the second time the user has changed the number
            for name in ("start.bat", "start.command"):
                (folder / name).write_bytes((folder / name).read_bytes().replace(b"MEMORY=2G", b"MEMORY=" + memory.encode()))
            lines = self.play(folder, self.computer(java_home=self.java(25)), "The server is off.",
                              lambda window: self.until(window, lambda: pack_answers(port), f"the resource pack at 127.0.0.1:{port}"))
            self.assertEqual(lines[0], "java 25")
            self.assertLessEqual({"flag -Xms512M", f"flag -Xmx{memory}", "args --nogui"}, set(lines))
            end = time.monotonic() + 15
            while pack_answers(port) and time.monotonic() < end:
                time.sleep(0.5)
            self.assertFalse(pack_answers(port), "the server is off, but the program that sends the pack still runs")

    def test_ship_finds_the_java_that_the_kit_downloaded(self) -> None:
        folder = self.ready()
        put_java(25, self.own_place(25))
        self.assertEqual(self.play(folder, self.computer(self.java(17), java_home=self.java(21)), "The server is off.")[0], "java 25")

    def test_ship_for_1_21_11_is_content_with_java_21(self) -> None:
        folder = self.ready("1.21.11")
        self.assertEqual(self.play(folder, self.computer(self.java(17), java_home=self.java(21)), "The server is off.")[0], "java 21")

    def test_ship_says_that_java_is_missing(self) -> None:
        folder = self.ready()
        window = self.open(folder, self.computer(java_home=self.java(21)))
        self.sees(window, "Java 25 is missing.")
        self.stays_open_until_a_key(window)
        self.assertFalse((folder / "run.txt").exists())

    def test_ship_window_stays_when_the_server_breaks(self) -> None:
        folder = self.ready()
        (folder / "crash.txt").touch()
        window = self.open(folder, self.computer(self.java(25)))
        self.sees(window, "Broken on purpose")
        self.sees(window, "The server is off.")
        self.stays_open_until_a_key(window)

    def test_ship_starts_nothing_without_a_yes(self) -> None:
        folder = self.from_ship()
        window = self.open(folder, self.computer(self.java(25)))
        self.sees(window, "Type yes and press Enter")
        window.type("no\r")
        self.until(window, lambda: not window.is_open(), "the window closes")
        self.assertFalse((folder / "run.txt").exists() or (folder / "eula.txt").exists())

    # -- what the assistant reads
    def test_vietnamese_words_survive_a_pipe(self) -> None:
        run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "server_setup.py"), "plan", "sinh tồn cho 5 người"], capture_output=True, timeout=SLOW,
                             env={k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")})
        self.assertEqual(run.returncode, 0, run.stderr.decode("utf-8", "replace"))
        self.assertIn("người", run.stdout.decode("utf-8"))

    @unittest.skipUnless(WINDOWS, "only Windows has cmd")
    def test_how_cmd_asks_java(self) -> None:
        """The way both start files need to ask. The other answers are printed: they tell why the start files look as they do."""
        near, far = self.java(21) / "bin" / EXE, put_java(21, self.own_place(21)) / "bin" / EXE
        ways = {
            "outer quotes with carets": (near, r'''^""%~1" -version 2^>^&1^"'''),
            "outer quotes without carets": (near, r'''""%~1" -version 2^>^&1"'''),
            "path with accents": (far, r'''^""%~1" -version 2^>^&1^"'''),
        }
        said = {}
        for name, (path, ask) in ways.items():
            probe = self.temp / "probe.bat"
            probe.write_bytes(f"@echo off\r\nchcp 65001 >nul\r\nfor /f \"delims=\" %%A in ('{ask}') do echo %%A\r\n".encode("ascii"))
            run = subprocess.run(f'cmd.exe /c ""{probe}" "{path}""', capture_output=True, timeout=SLOW, stdin=subprocess.DEVNULL)
            said[name] = (run.stdout + run.stderr).decode("utf-8", "replace").splitlines()
        print(json.dumps(said, ensure_ascii=False, indent=1), file=sys.stderr)
        self.assertIn('version "21', " ".join(said["outer quotes with carets"]))
        # Java cannot run from a folder with accents, but from a copy elsewhere: the reason for :plain and plain_java().
        does = {name: subprocess.run([str(path), "--list-modules"], capture_output=True, timeout=SLOW).returncode
                for name, path in (("near", near), ("accents", far), ("copy", plain_java(str(far))))}
        print(json.dumps(does), file=sys.stderr)
        self.assertEqual((does["near"], does["copy"]), (0, 0))


if __name__ == "__main__":
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    unittest.main()
