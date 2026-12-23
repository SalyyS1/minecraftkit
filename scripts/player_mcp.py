#!/usr/bin/env python3
"""Hands and eyes for a test player whose mind is a language model: a small MCP server on standard input and output.

The assistant program starts this file by itself; player_engine.py writes the line for it. The server knows no game: the body
stays in the process of player.py, because its reflexes must go on while one chapter of the mind ends and the next one begins.
Every call goes over a local wire (127.0.0.1, a random token per evening) and comes back as words and at most one small picture.

  player_mcp.py            for an assistant without a mode for separate runs: first `player.py evening --mind here`, then add this
                           file to its MCP servers. Then the assistant itself plays, and the report says so.
"""
from __future__ import annotations

import base64
import contextlib
import hmac
import io
import json
import os
import re
import secrets
import signal
import socket
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mckit_project import Stop, cache  # noqa: E402

PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
WIDTH = 768                                                             # a picture of 768 x 432 costs 448 tokens and menus stay readable
STEPS_AFTER_THE_END = 4                                                 # the end is soft: a few acts more for the wish that is running

S, N, B = {"type": "string"}, {"type": "number"}, {"type": "boolean"}
PHOTO = {"photo": {**B, "description": "true: also see it with your own eyes (a picture)"}}
EXPECT = {"expect": {**S, "description": "what you think will happen, a few words"}}
WHERE = "forward, back, left, right, with degrees like 'right 30', the number of a thing from the last look like '3', a place you gave a name, or 'ashore' when you swim"


def tool(name: str, text: str, properties: dict, needed: tuple = (), reads: bool = False) -> dict:
    # The three hints are true, and without them `codex exec` refuses a tool nobody can approve.
    return {"name": name, "description": text, "inputSchema": {"type": "object", "properties": properties, "required": list(needed), "additionalProperties": False},
            "annotations": {"readOnlyHint": reads, "destructiveHint": False, "openWorldHint": False}}


TOOLS = [
    tool("look", "Look around: what stands there, or what the open window says. With photo you see it with your own eyes; do that in a new place and when something is odd.", PHOTO, reads=True),
    tool("walk", f"Walk. where: {WHERE}. You stop by yourself when something happens.", {"where": S, "steps": {**N, "description": "1 to 40"}, **PHOTO}, ("where",)),
    tool("turn", "Turn your head: 'left 60', 'right 90', 'back', 'up', 'down', or the number of a thing.", {"where": S, **PHOTO}, ("where",)),
    tool("use", "Right mouse button: talk to, open, take, use what you hold. thing: a number from the last look, or empty for what is right in front of you.", {"thing": S, **EXPECT, **PHOTO}, ("expect",)),
    tool("hit", "Left mouse button: hit or break. seconds: hold it.", {"thing": S, "seconds": N, **EXPECT, **PHOTO}, ("expect",)),
    tool("press", "Press a button or take a thing in the open window, by the words on it.", {"words": S, **EXPECT, **PHOTO}, ("words", "expect")),
    tool("write", "Write into a field of the open window.", {"words": S, "field": S}, ("words",)),
    tool("say", "Write into the chat. A line that begins with / is a command.", {"words": S, **EXPECT}, ("words", "expect")),
    tool("key", "Press a key: menu, bag, escape, jump, drop, sneak, or 1 to 9 for the thing in your hand.", {"name": S, **PHOTO}, ("name",)),
    tool("wait", "Do nothing for some seconds and watch.", {"seconds": N, **PHOTO}, ("seconds",)),
    tool("stroll", "Stroll about without a plan: you go on by yourself and try what comes along, until something is worth a thought. where: like in walk, may be empty.", {"where": S, "seconds": {**N, "description": "5 to 40"}, **PHOTO}),
    tool("remember", "Give the place where you stand a name of your own, so that you find it again.", {"name": S}, ("name",)),
    tool("wish", "What do you want now, and why? One wish at a time. Say it when you begin something new or change your mind. It costs no time.", {"words": S, "why": S}, ("words",)),
    tool("diary", "Your diary, for nobody but you. Write when something makes you smile, stop or swear: what you really saw, in your own words. It costs no time. photo: true glues a picture in.", {"words": S, **{"photo": B}}, ("words",)),
    tool("leave", "Stop playing, whenever you like. Say honestly why.", {"why": S}, ("why",)),
]
NAMES = tuple(t["name"] for t in TOOLS)
FREE = ("wish", "diary", "leave")                                       # words of the mind: no time in the game, no step

TEXTS = {
    "en": {
        "late": "It is getting late, you can do only a few more things tonight.",
        "last": "It is late. One or two moves more for what you are at, then you have to go.",
        "over": "Your time is over, you have to go now. Write your last words into the diary if you want to, then leave.",
        "enough": "You have had enough of this place. Write your last words into the diary if you want to, then leave.",
        "rest": "You stand still for a moment and look back. Put your hands down and answer now in words only, for yourself, at most 1500 letters: what this place is; where things are, by the names you gave them; what you have "
                "and what you did; what you do not understand; how you feel; and what you want next and why.",
        "resting": "Not now: first finish your thought. Answer in words only: what this place is, where things are, what you have and did, what you do not understand, how you feel, what you want next and why.",
        "left": "You have left the game. A friend asks you: So, how was it? Tell him in your own words, about ten sentences, no headings and no list: what kind of place you think it is, what you did, what you did not "
                "understand, where you got stuck, what was fun, what was ugly or broken and what exactly you saw there, and whether you go back tomorrow and what for.",
        "diary": "Your diary of tonight, to remember:",
        "gone": "You have left the game already. Tell your friend how it was.",
        "nothing": "For a moment nothing reacts.",
        "unknown": "You have no idea how to do that.",
        "suddenly": "Suddenly:",
        "still": "(You are still in the game and nobody hears you like this. Go on with your hands, or leave when you have had enough.)",
    },
    "vi": {
        "late": "Muộn rồi, tối nay bạn chỉ còn làm được vài việc nữa thôi.",
        "last": "Muộn lắm rồi. Làm nốt một hai bước cho xong việc đang dở, rồi phải nghỉ.",
        "over": "Hết giờ rồi, bạn phải nghỉ bây giờ. Muốn thì viết vài lời cuối vào nhật ký, rồi thoát ra (leave).",
        "enough": "Bạn chán chỗ này rồi. Muốn thì viết vài lời cuối vào nhật ký, rồi thoát ra (leave).",
        "rest": "Bạn đứng yên một lúc và nghĩ lại. Bỏ tay ra khỏi phím, chỉ trả lời bằng lời, viết cho chính mình, nhiều nhất 1500 chữ cái: chỗ này là gì; cái gì ở đâu, theo tên bạn đã đặt; bạn đang có gì và đã làm gì; "
                "điều gì chưa hiểu; bạn đang thấy thế nào; và tiếp theo bạn muốn gì, vì sao.",
        "resting": "Khoan đã, nghĩ cho xong đã. Chỉ trả lời bằng lời: chỗ này là gì, cái gì ở đâu, bạn có gì và đã làm gì, điều gì chưa hiểu, bạn thấy thế nào, tiếp theo muốn gì và vì sao.",
        "left": "Bạn đã thoát game. Một người bạn hỏi: Thế nào, chơi có vui không? Kể cho bạn ấy bằng lời của mình, khoảng mười câu, không tiêu đề, không gạch đầu dòng: bạn nghĩ đó là chỗ gì, bạn đã làm gì, điều gì không hiểu, "
                "bị kẹt ở đâu, cái gì vui, cái gì xấu hoặc hỏng và chính xác bạn đã thấy gì ở đó, mai có vào lại không và vào để làm gì.",
        "diary": "Nhật ký tối nay của bạn, để nhớ lại:",
        "gone": "Bạn đã thoát game rồi. Kể cho bạn mình nghe chơi thế nào đi.",
        "nothing": "Trong một lúc chẳng có gì phản ứng.",
        "unknown": "Bạn không biết làm việc đó thế nào.",
        "suddenly": "Bất ngờ:",
        "still": "(Bạn vẫn đang trong game, nói thế này không ai nghe thấy. Dùng tay chơi tiếp đi, hoặc chán rồi thì thoát ra.)",
    },
}


def words(language: str, key: str) -> str:
    return TEXTS.get(language, TEXTS["en"])[key]


# ---------------------------------------------------------------- pictures
def jpeg_size(data: bytes) -> tuple[int, int]:
    """(width, height) from the header, (0, 0) when it is no JPEG."""
    at = 2 if data[:2] == b"\xff\xd8" else len(data)
    while at + 9 < len(data):
        if data[at] != 0xFF:
            break
        kind, length = data[at + 1], int.from_bytes(data[at + 2:at + 4], "big")
        if 0xC0 <= kind <= 0xCF and kind not in (0xC4, 0xC8, 0xCC):
            return int.from_bytes(data[at + 7:at + 9], "big"), int.from_bytes(data[at + 5:at + 7], "big")
        at += 2 + length
    return 0, 0


def small(path: Path, width: int = WIDTH) -> bytes:
    """The picture as the mind gets it. Without Pillow it goes as the game made it; that costs a fifth more and nothing breaks."""
    data = path.read_bytes()
    if jpeg_size(data)[0] > width:
        try:
            from PIL import Image
            picture = Image.open(io.BytesIO(data)).convert("RGB")
            picture.thumbnail((width, width))
            out = io.BytesIO()
            picture.save(out, "JPEG", quality=74)
            return out.getvalue()
        except (ImportError, OSError):
            pass
    return data


# ---------------------------------------------------------------- the rules of the table
class Hands:
    """What one mind may do in one evening: calls in, words and a picture out. The body plays; this counts steps and closes the evening.

    `body` is what player_body.Body offers: perceive, act, tell, note, news. Time, boredom and the record are the body's own business.
    """

    def __init__(self, body, steps: int = 60, chapter: int = 25):
        self.body, self.limit, self.chapter = body, steps, chapter
        self.language = getattr(body, "language", "en") or "en"
        self.lock = threading.Lock()                                    # one act at a time, also when a mind sends two calls at once
        self.steps = self.in_chapter = self.calls = 0
        self.left = self.resting = self.closed = False
        self.why = ""                                                   # why the evening ended, "" as long as it goes on
        self.warned = ""                                                # he was told that it is late: who leaves then does not leave by himself
        self.answered = time.time()                                     # since when the mind thinks
        self.busy = False
        self.began: float | None = None
        self.thoughts: list[float] = []                                 # seconds per decision
        self.recent: list[str] = []                                     # the last answers, for the beginning of the next chapter
        self.pages: list[str] = []                                      # the diary, for the tale at the end
        self.by_hand = False                                            # the assistant itself plays: its last words come through the diary too
        self.told = ""
        self.gate = threading.Event()                                   # closed until the engine knows that this mind has nothing but the body
        self.gate.set()

    # -- from outside: the engine
    def close(self, why: str) -> None:
        """Money, plan or the user end the evening: from now on only the diary and the door work."""
        self.closed, self.why = True, self.why or why

    def new_chapter(self) -> None:
        self.in_chapter, self.resting, self.answered = 0, False, time.time()

    def news(self) -> str:
        """Events that came while the mind was thinking, in words; they are also told with the next answer."""
        found = []
        queue = getattr(self.body, "news", None)
        while queue is not None:
            try:
                event = queue.get_nowait()
            except Exception:                                           # noqa: BLE001  empty: queue.Empty or whatever the body uses
                break
            if event.get("weight", 0) >= 3:
                found.append(event["words"])
        return " ".join(dict.fromkeys(found))

    # -- from the mind
    def call(self, name: str, arguments: dict) -> tuple[str, bytes | None, bool]:
        """(words, picture or None, is it an error). Never tells anything about the program behind the game."""
        if not self.gate.wait(30):
            return words(self.language, "nothing"), None, True
        with self.lock:
            now = time.time()
            self.began = self.began or now
            self.calls += 1
            self.busy = True
            try:
                return self._call(name, {k: v for k, v in (arguments or {}).items() if v is not None}, now)
            except Exception as error:                                  # noqa: BLE001  a broken evening must not teach the mind about files and lines
                self.body.note("trouble", verb=name, error=f"{type(error).__name__}: {error}"[:400])
                return words(self.language, "nothing"), None, True
            finally:
                self.busy, self.answered = False, time.time()

    def _call(self, name: str, a: dict, now: float) -> tuple[str, bytes | None, bool]:
        if name not in NAMES:
            return words(self.language, "unknown"), None, True
        if self.left:
            if self.by_hand and name == "diary":
                self.told = str(a.get("words", "")).strip()
            return words(self.language, "gone") if not self.told else "", None, False
        if name in FREE:
            return self._free(name, a), None, False
        if self.resting:
            return words(self.language, "resting"), None, False
        if self.closed:
            return words(self.language, "enough" if self.why == "bored" else "over"), None, False
        self.thoughts.append(round(now - self.answered, 2))
        eyes, expect = bool(a.pop("photo", False)), str(a.pop("expect", ""))
        outcome = self.body.act(name, a, expect)
        moment = self.body.perceive(eyes)
        self.news()                                                     # what came until now stands at the head of this answer
        self.steps += 1
        self.in_chapter += 1
        text = self.body.tell(moment, outcome)
        self.recent = [*self.recent[-3:], text]
        text += self._end(moment, outcome)
        picture = self._picture(moment)
        self.body.note("told", n=getattr(self.body, "steps", self.steps), words=text, **({"picture": moment["picture"]} if picture else {}))
        return text, picture, False

    def _picture(self, moment: dict) -> bytes | None:
        name = moment.get("picture")
        path = Path(self.body.out) / "pictures" / str(name)
        return small(path) if name and path.is_file() else None

    def _end(self, moment: dict, outcome: dict) -> str:
        """The soft end: a warning, a few more acts, then only diary and door. And the pause for a thought between two chapters."""
        left = self.limit - self.steps
        over = moment.get("over") or (outcome.get("stopped_by") == "over" and "time")
        if over or left <= -STEPS_AFTER_THE_END:                        # the body ends time and boredom softly by itself
            self.close(over or "steps")
            return "\n" + words(self.language, "enough" if over == "bored" else "over")
        self.warned = self.warned or ("time" if moment.get("late") else "steps" if left <= 5 else "")
        if left == 5 and not moment.get("late"):
            return "\n" + words(self.language, "late")
        if left <= 0 and not moment.get("late"):
            return "\n" + words(self.language, "last")
        calm = moment.get("late", "") == "" and not moment.get("window") and all(e.get("weight", 0) < 3 for e in moment.get("happened", []))
        if left > 6 and (self.in_chapter >= self.chapter and calm or self.in_chapter >= self.chapter + 8):       # nobody thinks about life while a zombie bites
            self.resting = True
            return "\n\n" + words(self.language, "rest")
        return ""

    def _free(self, name: str, a: dict) -> str:
        outcome = self.body.act(name, a, "")
        if name == "diary":
            self.pages.append(str(a.get("words", "")))
        if name != "leave":
            sudden = self.news()                                        # it is told again with the next act, but bad news does not wait
            return (f"{words(self.language, 'suddenly')} {sudden}\n" if sudden else "") + str(outcome.get("did") or "")
        self.left, self.why = True, self.why or self.warned or "left"
        pages = "\n".join(f"- {p}" for p in self.pages)
        return words(self.language, "left") + (" (diary)" if self.by_hand else "") + (f"\n\n{words(self.language, 'diary')}\n{pages}" if pages else "")


# ---------------------------------------------------------------- the wire between the server of the assistant and the body
class Wire:
    """Listens on this computer only and answers nobody without the token of this evening."""

    def __init__(self, hands: Hands):
        self.hands, self.token = hands, secrets.token_hex(16)
        self.sock = socket.create_server(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        self.link = f"{self.port}:{self.token}"
        threading.Thread(target=self._listen, daemon=True).start()

    def _listen(self) -> None:
        while True:
            try:
                connection, _ = self.sock.accept()
            except OSError:
                return                                                  # closed
            threading.Thread(target=self._serve, args=(connection,), daemon=True).start()

    def _serve(self, connection: socket.socket) -> None:
        with connection, connection.makefile("rwb") as lines:
            for raw in lines:
                try:
                    asked = json.loads(raw)
                    known = hmac.compare_digest(str(asked.get("token", "")), self.token)
                except (ValueError, AttributeError):
                    return
                if not known:
                    return
                if asked.get("watch"):
                    continue                                            # stays open and says nothing: its end tells the other side that we are gone
                text, picture, wrong = self.hands.call(str(asked.get("name")), asked.get("arguments") or {})
                try:
                    lines.write(json.dumps({"text": text, "picture": base64.b64encode(picture).decode() if picture else "", "error": wrong}, ensure_ascii=False).encode() + b"\n")
                    lines.flush()
                except OSError:
                    return                                              # the mind is gone, the evening is not

    def close(self) -> None:
        self.sock.close()

    def __enter__(self) -> "Wire":
        return self

    def __exit__(self, *_) -> None:
        self.close()


def link_file() -> Path:
    """Where an open evening of `--mind here` waits for the assistant that plays itself."""
    return cache() / "player" / "open-evening.json"


def open_link(link: str | None = None) -> tuple[socket.socket, str]:
    """(connection, token) of the evening that is named, given by the environment, or waiting in the file."""
    link = link or os.environ.get("PLAYER_LINK", "")
    if not link:
        try:
            link = json.loads(link_file().read_text(encoding="utf-8"))["link"]
        except (OSError, ValueError, KeyError):
            raise Stop("No evening is open.", "player.py evening --mind here   then ask again") from None
    port, _, token = link.partition(":")
    if not re.fullmatch(r"\d{2,5}", port) or not token:
        raise Stop("The link to the evening is damaged.", "Start the evening again.")
    sock = socket.create_connection(("127.0.0.1", int(port)), 5)
    sock.settimeout(None)
    return sock, token


class Far:
    """The body at the other end of the wire: call it with a verb and its arguments. It connects at the first use, and again when the connection was lost."""

    def __init__(self, link: str | None = None):
        self.link, self.sock, self.lines, self.token = link, None, None, ""

    def __call__(self, name: str, arguments: dict) -> tuple[str, str, bool]:
        for _ in range(2):
            try:
                if self.lines is None:
                    self.sock, self.token = open_link(self.link)
                    self.lines = self.sock.makefile("rwb")
                self.lines.write(json.dumps({"token": self.token, "name": name, "arguments": arguments}, ensure_ascii=False).encode() + b"\n")
                self.lines.flush()
                answer = json.loads(self.lines.readline() or b"null")
                if answer:
                    return answer["text"], answer["picture"], answer["error"]
            except (OSError, ValueError, KeyError):                     # cut off: once more with a new connection
                pass
            except Stop as error:
                return error.problem, "", True
            self.close()
        return TEXTS["en"]["nothing"], "", True

    def close(self) -> None:
        for end in (self.lines, self.sock):
            if end is not None:
                with contextlib.suppress(OSError):
                    end.close()
        self.sock = self.lines = None


# ---------------------------------------------------------------- MCP: one JSON object per line
def answer(message: dict, call) -> dict | None:
    """The answer to one message of the client, None for a notification."""
    if "id" not in message or "method" not in message:
        return None
    method, p = message["method"], message.get("params") or {}
    if method == "initialize":
        wanted = p.get("protocolVersion")
        result = {"protocolVersion": wanted if wanted in PROTOCOLS else PROTOCOLS[0], "capabilities": {"tools": {}}, "serverInfo": {"name": "body", "version": "1"}}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        text, picture, wrong = call(str(p.get("name", "")), p.get("arguments") or {})
        content = [{"type": "text", "text": text}] + ([{"type": "image", "data": picture, "mimeType": "image/jpeg"}] if picture else [])
        result = {"content": content, "isError": wrong}
    elif method == "ping":
        result = {}
    else:
        return {"jsonrpc": "2.0", "id": message["id"], "error": {"code": -32601, "message": "unknown method"}}
    return {"jsonrpc": "2.0", "id": message["id"], "result": result}


def serve(call, lines=None, out=None) -> None:
    lines, out = lines or sys.stdin.buffer, out or sys.stdout.buffer
    for raw in lines:
        if not raw.strip():
            continue
        try:
            message = json.loads(raw)
            reply = answer(message, call) if isinstance(message, dict) else None
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "no valid JSON"}}
        if reply:
            out.write(json.dumps(reply, ensure_ascii=False).encode() + b"\n")
            out.flush()


def watch_the_evening() -> None:
    """Ends the assistant program when the process of the evening is gone, however it died. Otherwise an orphan would go on and use up the plan of the user.

    Only for a program that player_engine.py started for this one evening (PLAYER_ALONE); the user's own assistant is never touched.
    """
    try:
        sock, token = open_link()
        with sock:
            sock.sendall(json.dumps({"token": token, "name": "", "watch": True}).encode() + b"\n")
            while sock.recv(64):
                pass
    except (OSError, Stop):
        pass
    time.sleep(1)                                                       # at a normal end the program has closed us by now
    with contextlib.suppress(OSError):
        os.kill(os.getppid(), signal.SIGTERM)
    os._exit(0)


def main() -> int:
    if len(sys.argv) > 1:
        print(__doc__)
        return 0 if sys.argv[1] in ("-h", "--help") else 2
    if os.environ.get("PLAYER_ALONE") and os.environ.get("PLAYER_LINK"):
        threading.Thread(target=watch_the_evening, daemon=True).start()
    serve(Far())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
