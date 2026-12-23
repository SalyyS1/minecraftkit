"""Detectors that run beside every test player: they notice what is broken by rule, do not get tired, and tell nobody during the evening.

A mind may take a purple and black block for a market stall; these rules do not. They read what passes through the body, uncut and with
everything a player never hears (ids, places, the log of the client). Every find becomes one line in the record, with a picture:
{"kind": "find", "what": "dead-button", "words", "say": {"en", "vi"}, "sure", "times", "n", "picture", "at", "window", "button"}
sure is False where only a person can decide: such a find is a question and no fault.
"""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter

FINDS = {
    "dead-button": ('The button "{button}" in the window "{window}" does nothing, pressed twice.', 'Nút "{button}" trong bảng "{window}" bấm hai lần đều không có gì xảy ra.'),
    "raw-text": ('A text shows "{odd}", which was meant for the computer: "{text}"', 'Có dòng chữ lộ ra "{odd}", thứ chỉ dành cho máy: "{text}"'),
    "missing-model": ("Something has no picture, players see a purple and black block: {thing}", "Có món bị thiếu hình, người chơi thấy khối tím đen: {thing}"),
    "client-log": ("The game complains while it loads the pack ({area}): {text}", "Game báo lỗi khi nạp gói tài nguyên ({area}): {text}"),
    "paid-nothing": ('"{button}" cost {paid}, and nothing arrived in the bag.', 'Mua "{button}" bị trừ {paid} nhưng trong túi không có gì.'),
    "wrong-price": ('"{button}" says {price}, but {paid} were taken.', '"{button}" ghi giá {price} nhưng bị trừ {paid}.'),
    "invisible-wall": ("The way looks free, but something invisible stops the player.", "Đường nhìn thì trống nhưng có bức tường vô hình chặn lại."),
    "no-way-out": ("The player got into a hole and cannot get out by walking and jumping.", "Người chơi rơi vào một chỗ mà đi hay nhảy đều không ra được."),
    "fell-out": ("The player fell out of the world.", "Người chơi rơi ra khỏi thế giới."),
    "death-on-arrival": ("The player died {seconds} seconds after he arrived.", "Người chơi chết chỉ {seconds} giây sau khi vào."),
    "stuck": ("The player tried for {seconds} seconds and did not get away from the spot.", "Người chơi loay hoay {seconds} giây mà không đi được đi đâu."),
    "long-text": ("A text of {letters} letters; this player stopped after {reads}: \"{text}\"", "Một đoạn chữ dài {letters} ký tự, người chơi này chỉ đọc {reads} ký tự đầu: \"{text}\""),
    "window-stays": ('"{button}" took the player to another place, but the window stayed open in front of it.', 'Bấm "{button}" thì được đưa sang chỗ khác, nhưng cái bảng vẫn mở che mất.'),
    "title-covered": ('The big letters "{first}" were covered by "{second}" before anybody could read them.', 'Dòng chữ to "{first}" bị "{second}" đè lên, chưa kịp đọc.'),
    "silent-figure": ('"{name}" does not react: used twice, no window, no word, no sound.', '"{name}" không phản ứng: bấm hai lần, không có bảng, không nói gì, không có tiếng.'),
    "out-of-reach": ("A quest wants \"{thing}\", and the one here cannot be reached.", "Nhiệm vụ cần \"{thing}\" nhưng món ở đây không với tới được."),
    "crash": ("The game of the player crashed: {text}", "Game của người chơi bị sập: {text}"),
    "hard-ashore": ("Whoever falls into the water here swims about for {seconds} seconds before he finds a way out. Steps or a ladder near this place would help.", "Rơi xuống nước ở đây phải bơi {seconds} giây mới tìm được chỗ lên bờ. Gần đó nên có bậc hoặc thang."),
    "no-way-in": ("This player has a phone: no key, no typed command, no line of the chat to press. In {minutes} minutes nothing there opened {missing}. Put somebody or a sign to touch beside the arrival that opens the menu.",
                  "Người chơi này dùng điện thoại: không có phím, không gõ lệnh, không bấm được dòng chữ trong chat. Suốt {minutes} phút không mở được {missing}. Hãy đặt một nhân vật hoặc tấm biển ngay chỗ vào, chạm vào là mở menu."),
    "other-language": ("A text in another language ({tongue}) than the rest of the place: \"{text}\"", "Có câu chữ thứ tiếng khác ({tongue}) với cả server: \"{text}\""),
}
NEVER_SURE = {"long-text", "title-covered", "stuck", "hard-ashore"}
PHONE_TIME, PHONE_ACTS = 110, 18                                         # seconds and acts after which a player on a phone has had a fair chance to find the menu
DOORS = {"menu": ("the menu", "menu"), "shop": ("the shop", "cửa hàng"), "quest": ("a quest", "nhiệm vụ")}
PROMISE = {"menu": re.compile(r"\bmenu\b", re.I), "shop": re.compile(r"\bshop\b|cửa hàng", re.I), "quest": re.compile(r"\bquests?\b|nhiệm vụ", re.I)}
WET = 40                                                                # seconds of trying after which water is a trap for somebody who only fell in
TONGUES = {"en": ("English", "tiếng Anh"), "vi": ("Vietnamese", "tiếng Việt"), "de": ("German", "tiếng Đức"), "fr": ("French", "tiếng Pháp"), "es": ("Spanish", "tiếng Tây Ban Nha"), "pt": ("Portuguese", "tiếng Bồ Đào Nha"), "pl": ("Polish", "tiếng Ba Lan"),
           "ru": ("Russian", "tiếng Nga"), "zh": ("Chinese", "tiếng Trung"), "ja": ("Japanese", "tiếng Nhật"), "ko": ("Korean", "tiếng Hàn")}

# What a text of a finished server never contains.
ODD = re.compile(r"\bnull\b|\bundefined\b|\bNaN\b|\[object Object\]|\$\{[^}]*\}|\$\([a-z_]+\)|%[A-Za-z_]\w*%|\{[A-Za-z_][\w.:-]*\}|§\w?|(?<![\w&])&(?:[0-9a-fk-orx](?=[A-Z\d\s&\[])|#[0-9A-Fa-f]{6})|\bminecraft:[a-z_/]+|\b[a-z_]{3,}:[a-z_]+/[a-z_/]+"
                 r"|</?(?:red|green|blue|gold|yellow|white|gray|aqua|bold|italic|gradient|color|reset|#[0-9a-f]{6})\b[^>]*>|\{\s*\"text\"\s*:"
                 r"|\b(?:block|item|entity|gui|menu|chat|commands?|multiplayer|translation|advancements?|container|itemGroup|key|options|subtitles|death|enchantment|effect|biome|stat|dialog|attribute)\.[a-z_]+(?:\.[\w-]+)+")
DOTTED = re.compile(r"\b[a-z][a-z0-9_]*(?:\.[a-z0-9_]+){3,}\b")
SITE = re.compile(r"^(www|play|mc|store|shop|discord|https?)\.|\.(com|net|org|gg|vn|io|me|xyz|fun|online|club|eu|de|fr|us|uk)$")
CURRENCY = re.compile(r"coins?|xu\b|petals?|gold|gems?|points?|credits?|tokens?|money|balance|vàng|đồng|điểm|ngọc|tiền|số dư|[$₫€]", re.I)
IN_BAG = re.compile(r"\bbag\b|inventory|\btúi\b|kho đồ|túi đồ|hành trang|backpack", re.I)
WANTS = re.compile(r"\bfind\b|\bbring\b|\bcollect\b|\btìm\b|\bmang\b|\bnhặt\b|\bthu thập\b|\d+\s*/\s*\d+", re.I)

REFUSES = re.compile(r"not enough|too (?:few|little|expensive)|already|cannot|can't|locked|need|required|full|wait|cooldown|not (?:finished|open|yet)|coming soon|không đủ|chưa|đã|hết|cần|khóa|đợi|chờ|sắp", re.I)

STOPWORDS = {
    "en": "the and you your is are for with this that have not from they what can will to of in it on be at or an all here one more our",
    "vi": "khong ban cua nguoi duoc nhung trong mot cho cac nay voi den day muon",
    "de": "der die das und ist nicht ein eine mit den dem von zu auf für sie ich wir ihr am im dein deine komm zurück drei bist hast",
    "fr": "le la les des est et vous une dans pour pas que qui sur avec votre vos nous au aux du ce cette ici",
    "es": "el los las una es y para con por que del en tu su aquí más está esta este como pero hay al",
    "pt": "o os as uma é para com por que do da em seu sua aqui mais está este não você ao na no",
    "pl": "jest nie się na do to w z i jak tu tutaj masz ty jesteś dla oraz",
}
STOPS = {k: set(v.split()) for k, v in STOPWORDS.items()}
# What languages call themselves. "[ English ] [ Tiếng Việt ]" is a choice of languages, no sentence in one of them.
NAMED = {"english": "en", "tiếng việt": "vi", "deutsch": "de", "français": "fr", "español": "es", "português": "pt", "polski": "pl", "русский": "ru", "简体中文": "zh", "繁體中文": "zh", "中文": "zh", "日本語": "ja", "한국어": "ko"}
OWN_NAMES = re.compile(rf"(?<!\w)(?:{'|'.join(NAMED)})(?!\w)", re.I)
MARKS = {"vi": "ăđơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ", "de": "äöüß", "es": "ñ¿¡", "pt": "ãõ", "pl": "łżźśćńęą", "fr": "èêëîïôûçœ"}


def language_of(text: str) -> str:
    """The language of a text, or "" when it is too short to say. Good enough to notice one German line in an English place."""
    text = OWN_NAMES.sub(" ", unicodedata.normalize("NFC", text))
    for tongue, area in (("ja", "\u3040-\u30ff"), ("ko", "\uac00-\ud7af"), ("zh", "\u4e00-\u9fff"), ("ru", "\u0400-\u04ff")):
        if len(re.findall(f"[{area}]", text)) >= 2:
            return tongue
    low = text.lower()
    words = re.findall(r"[^\W\d_]+", low)
    marks, marked = sum(c in MARKS["vi"] for c in low), sum(not w.isascii() for w in words)
    if (marks >= 2 or marks == 1 and len(low.split()) < 5) and marked >= 0.4 * len(words):      # "Welcome to Bến Hoa Đăng, have fun" is English with a name in it
        return "vi"
    score = Counter({k: sum(w in s for w in words) for k, s in STOPS.items()})
    for tongue, letters in MARKS.items():
        score[tongue] += (1.5 if tongue != "vi" else 1) * sum(any(c in letters for c in w) for w in words)
    if marks >= 2 and not any(hits for tongue, hits in score.items() if tongue != "vi"):
        return "vi"
    (best, hits), (_, second) = score.most_common(2)
    return best if hits >= 2 and hits > second and hits / max(1, len(words)) >= 0.18 else ""


def named_languages(text: str) -> set[str]:
    """The languages a text offers by their own names: "[ English ] [ Tiếng Việt ]" is {"en", "vi"}."""
    return {NAMED[name.lower()] for name in OWN_NAMES.findall(unicodedata.normalize("NFC", text))}


def is_language(text: str) -> str:
    """Which language a button chooses, when its whole text is the name of one; else ""."""
    plain = OWN_NAMES.fullmatch(unicodedata.normalize("NFC", text).strip(" []|·-<>"))
    return NAMED[plain[0].lower()] if plain else ""


def odd_text(text: str) -> str:
    """The part of a text that no player should ever see, or ""."""
    found = ODD.search(text)
    if found and not (found[0] == "null" and language_of(text) == "de"):       # German: zero
        return found[0]
    dotted = DOTTED.search(text)
    return dotted[0] if dotted and not SITE.search(dotted[0]) else ""


def number(text: str) -> float | None:
    """The one number of a short text: "60 coins" is 60, "1.250 xu" is 1250, "0/5" is none."""
    if re.search(r"\d\s*[/:]\s*\d", text):
        return None
    found = re.findall(r"\d+(?:[.,]\d{3})*(?:[.,]\d{1,2})?", text)
    if len(found) != 1:
        return None
    plain = re.sub(r"[.,](?=\d{3}\b)", "", found[0]).replace(",", ".")
    return float(plain)


def purse(texts: list[str]) -> dict[str, float]:
    """Texts with one number, by what stands around the number: {"# coins": 250}."""
    out = {}
    for text in texts:
        n = number(text)
        if n is not None and not re.search(r"\d+\s*(?:s|sec|min|h|giây|phút)\b", text, re.I):
            out.setdefault(" ".join(re.sub(r"\d[\d.,]*", "#", text).split()).casefold(), n)
    return out


def paid(before: list[str], after: list[str], price: float | None) -> float:
    """How much money went away between two readings. A number that is no money has no currency beside it and is not the price either."""
    old, new = purse(before), purse(after)
    gone = [(old[k] - new[k], k) for k in old if k in new and new[k] < old[k]]
    if price:
        for amount, _ in gone:
            if amount == price:
                return amount
    return next((amount for amount, k in gone if CURRENCY.search(k)), 0.0)


def one_of(names: list[str], last: str) -> str:
    """"the menu, the shop or a quest"."""
    return last.join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else "".join(names)


def fold(text: str) -> str:
    return " ".join(str(text or "").casefold().split())


class Detectors:
    MOST = 6                                                            # of one kind in one evening; more of the same helps nobody

    def __init__(self, body):
        self.body = body
        self.finds: dict[str, dict] = {}
        self.pending: list[dict] = []
        self.dull: Counter = Counter()                                  # (window, button) or figure -> how often nothing happened
        self.alive: set = set()                                         # buttons and figures that have answered at least once
        self.owed: list[dict] = []                                      # paid, and nobody has looked into the bag yet
        self.tries: list[dict] = []                                     # walks that did not get far
        self.reached: Counter = Counter()
        self.titles: list[tuple[float, str]] = []
        self.texts: dict[tuple, dict] = {}                              # (which choice of language was in force, text) -> its language, and when and where it was read first
        self.offers: set[str] = set()                                   # languages the place lets a player choose
        self.chosen = 0                                                 # how often he has chosen one: what he read before is no mistake afterwards
        self.wanted: set[str] = set()                                   # texts that ask the player to find or bring something
        self.free: list[dict] = []
        self.long = 0
        self.promised: set[str] = set()                                 # what the place says it has, or its project holds: menu, shop, quest
        self.opened: set[str] = set()                                   # the windows of the place he has seen, whatever opened them
        self.arrived: list = []
        self.wet: dict = {}                                             # in the water: since when, where he stood before, how often he tried to get out

    def _act(self) -> int:
        """The number of the act that runs now, or of the last one: that far a scenario has to go to meet the same again."""
        return self.body.steps + bool(self.body._acting)

    # ------------------------------------------------------------ writing it down
    def find(self, what: str, key: str = "", sure: bool = True, button: str = "", window: str = "", **values) -> None:
        """Once with a picture; again only counts."""
        name = f"{what}:{fold(key or button or ' '.join(str(v) for v in values.values()))}"
        if name in self.finds:
            self.finds[name]["times"] += 1
            return
        if sum(f["what"] == what for f in self.finds.values()) >= self.MOST:
            return
        fill = {**{k: (f"{v:g}" if isinstance(v, float) else str(v)[:180]) for k, v in values.items()}, "button": button, "window": window or "?"}
        own = lambda i: {**({"tongue": TONGUES.get(values["tongue"], ("?", "?"))[i]} if "tongue" in values else {}), **({"missing": one_of([DOORS[k][i] for k in values["missing"]], (" or ", " hay ")[i])} if "missing" in values else {})}      # noqa: E731
        say = dict(zip(("en", "vi"), (t.format(**{**fill, **own(i)}) for i, t in enumerate(FINDS[what]))))
        one = self.finds[name] = {"what": what, "words": say.get(self.body.language, say["en"]), "say": say, "sure": sure and what not in NEVER_SURE, "times": 1, "n": self._act(), "at": self.body._at(), "window": window, "button": button,
                                  **{k: v for k, v in values.items() if k not in ("tongue",)}}
        self.pending.append(one)

    def flush(self) -> None:
        """Pictures cost a moment, so they are taken when nothing else waits."""
        while self.pending:
            one = self.pending.pop(0)
            one["picture"] = "" if one["what"] in ("client-log", "other-language", "crash", "no-way-in") else self.body.picture()
            self.body.record.write("find", **one)

    # ------------------------------------------------------------ what passes through the body
    def text(self, text: str, window: str = "") -> None:
        text = " ".join(str(text).split())
        if not text:
            return
        odd = odd_text(text)
        if odd:
            self.find("raw-text", key=f"{odd} {text[:40]}", odd=odd, text=text[:140], window=window)
        named = named_languages(text)
        self.offers |= named if len(named) > 1 else set()
        if len(text.split()) >= 3 and (self.chosen, text) not in self.texts:
            self.texts[self.chosen, text] = {"tongue": language_of(text), "n": self._act(), "at": self.body._at(), "window": window}
        if WANTS.search(text):
            self.wanted.add(fold(text))
        self.promised |= {what for what, said in PROMISE.items() if said.search(text)}

    def presses(self, button: str) -> None:
        """Before the hand moves: from now on the place may speak another language, because he asked for it."""
        self.chosen += bool(is_language(button))

    def heard(self, kind: str, text: str) -> None:
        me, now = self.body.now.get("me") or "", self.body.clock.now()
        if kind == "sound" or me and me in text:                        # the game's own lines: joined, died
            return
        self.text(text)
        if kind == "title":
            self.titles = [t for t in self.titles if now - t[0] < 6]
            if self.titles and len(self.titles) < 3:
                at, first = self.titles[-1]
                if first != text and now - at < 1.8 and not text.startswith(first) and not first.startswith(text):
                    self.find("title-covered", key=first, first=first, second=text)
            self.titles.append((now, text))

    def unread(self, text: str, why: str, tongue: str) -> None:
        self.body.record.write("unread", words=text[:400], why=why, language=tongue)
        if why == "long" and self.long < 4:
            self.long += 1
            self.find("long-text", key=text[:60], text=text[:120], letters=len(text), reads=self.body.character.get("reads", 400), window=self.body.now.get("window") or "")

    def window(self, raw: dict) -> None:
        title = raw.get("title") or ""
        if raw.get("kind") in ("death", "pause"):                       # the game's own pages
            return
        if raw.get("kind") == "menu" or raw.get("kind") == "chest" and any(re.search(r"click|bấm|nhấp|nhấn|chạm", " ".join(i.get("lore", [])), re.I) for i in raw.get("things", [])):
            self.opened.add(title or "?")                              # a page of the place; a barrel is none
        for text in raw.get("reads") or raw.get("texts") or []:
            self.text(text, title)
        for b in raw.get("buttons", []):
            for text in (b["words"], *b.get("more", [])):
                self.text(text, title)
        for i in raw.get("things", []) + raw.get("bag", []):
            for text in [i["words"], *i.get("lore", [])]:
                self.text(text, title)
            if i.get("broken"):
                self.find("missing-model", key=i.get("type") or i["words"], thing=i["words"], type=i.get("type", ""), window=title)
        if raw.get("bag") is not None and raw.get("kind") in ("bag", "chest"):
            self._settle(raw["bag"])

    def things(self, things: list[dict]) -> None:
        for t in things:
            if t.get("seen") is False:
                continue
            if t.get("broken") and t["far"] < 24:
                self.find("missing-model", key=t.get("type", ""), thing=t.get("inner") or t.get("words") or "a floating thing", type=t.get("type", ""))
            if t.get("words") and t["what"] != "player":
                self.text(t["words"])

    def ways(self, ways: list[dict]) -> None:
        self.free = ways

    def beat(self, old: dict, s: dict) -> None:
        self.arrived = self.arrived or self.body._at()
        for line in s.get("hud", []) if s.get("hud") != old.get("hud") else []:
            self.text(line)
        hand = s.get("hand")
        if hand and hand != old.get("hand"):
            self.text(hand["name"])
            if hand.get("broken"):
                self.find("missing-model", key=hand.get("type", ""), thing=hand["name"], type=hand.get("type", ""))

        if self.body.swims(s) and not self.wet:
            self.wet = {"since": self.body.clock.now(), "slow": self.body.slow + self.body.lost, "from": self.body.places.dry, "tries": 0}
        elif self.wet and (s.get("jumped") or s.get("dead") or s.get("ground") and not s.get("under")):
            self._out_of_the_water()

    def _out_of_the_water(self) -> None:
        """Swimming for fun is no fault: it counts only when he tried to get out and it took long."""
        wet, self.wet = self.wet, {}
        seconds = self.body.clock.now() - wet["since"] - (self.body.slow + self.body.lost - wet["slow"])
        if wet["from"] and wet["tries"] >= 2 and seconds > WET:
            place = wet["from"]
            self.find("hard-ashore", key=str([round(v / 8) for v in place[1:4]]), seconds=round(seconds), at=[place[0], *(round(v, 1) for v in place[1:4]), 0, 0])

    def fell(self, s: dict) -> None:
        self.find("fell-out", key="out")

    def died(self, seconds: float, s: dict) -> None:
        if seconds < 10:
            self.find("death-on-arrival", key="arrival", seconds=round(seconds))

    # ------------------------------------------------------------ after every act
    def acted(self, step: dict, before: dict, after: dict, events: list[str], more: dict) -> None:
        verb = step["verb"]
        if verb == "press" and "before" in more:
            self._pressed(step, before, after, events, more)
        elif verb == "use":
            self._used(step, more)
        if verb in ("walk", "use"):
            self._walked(step, more)
        self.flush()

    def _pressed(self, step: dict, before: dict, after: dict, events: list[str], more: dict) -> None:
        window, button, page = step["window"], more["asked"], more["before"] or {}
        if not step["changed"]:
            labels = {fold(b["words"]) for b in page.get("buttons", [])}
            thing = next((i for i in page.get("things", []) if fold(button) in fold(i["words"])), None)
            invites = thing and re.search(r"click|buy|bấm|nhấp|mua|nhấn", " ".join(thing.get("lore", [])), re.I)
            told = any(REFUSES.search(text) for text in page.get("reads", []))      # the window already says why
            if fold(button) != fold(page.get("title")) and (window, fold(button)) not in self.alive and not told and (any(fold(button) in x for x in labels) or invites):      # a filler in a chest is no button, and the tab one stands on does nothing
                self.dull[(window, fold(button))] += 1
                if self.dull[(window, fold(button))] == 2:
                    self.find("dead-button", key=f"{window} {button}", button=button, window=window)
            return
        self.alive.add((window, fold(button)))
        if "moved" in events and after.get("window") is not None and after.get("window") == before.get("window"):
            self.find("window-stays", button=button, window=window)
        self._bought(step, before, after, more, page)

    def _bought(self, step: dict, before: dict, after: dict, more: dict, page: dict) -> None:
        now = more.get("after") or {}
        card = next((b for b in page.get("buttons", []) if fold(more["asked"]) in fold(b["words"])), None) or next((i for i in page.get("things", []) if fold(more["asked"]) in fold(i["words"])), {})
        told = [*card.get("more", []), *(x for x in card.get("lore", []) if CURRENCY.search(x) or re.search(r"price|giá|cost", x, re.I)), *([card["words"]] if CURRENCY.search(card.get("words", "")) else [])]
        price = next((n for n in map(number, told) if n), None)
        texts = lambda page, state: [*(page.get("texts") or []), *(page.get("reads") or []), *(state.get("hud") or [])]      # noqa: E731
        gone = paid(texts(page, before), texts(now, after), price)
        rich = max((n for k, n in purse(texts(page, before)).items() if CURRENCY.search(k)), default=0)
        if not gone and price and rich >= price and re.search(r"not enough|too expensive|không đủ", " ".join(now.get("reads") or []), re.I):
            self.find("wrong-price", key=f"{more['asked']} refused", button=more["asked"], window=step["window"], price=float(price), paid=f"> {rich:g}")
        if not gone:
            return
        if price and gone != price:
            self.find("wrong-price", button=more["asked"], window=step["window"], price=float(price), paid=float(gone))
        said = " ".join(now.get("reads") or [])
        if before.get("bag") is not None and after.get("bag") is not None:
            size = lambda bag: sum(i.get("count", 1) for i in bag)      # noqa: E731
            if size(after["bag"]) <= size(before["bag"]):
                self.find("paid-nothing", button=more["asked"], window=step["window"], paid=float(gone), sure=bool(IN_BAG.search(said)) or bool(card.get("type")))
        else:
            self.owed.append({"button": more["asked"], "window": step["window"], "paid": float(gone), "sure": bool(IN_BAG.search(said))})

    def _settle(self, bag: list[dict]) -> None:
        """The bag is open: what was paid for has to be in it."""
        names = [fold(i["words"]) for i in bag]
        for debt in self.owed:
            if not any(fold(debt["button"]) in n or n in fold(debt["button"]) for n in names if n):
                self.find("paid-nothing", button=debt["button"], window=debt["window"], paid=debt["paid"], sure=debt["sure"])
        self.owed = []

    def _used(self, step: dict, more: dict) -> None:
        thing = more.get("goal")
        if not thing or thing["what"] != "figure" and not thing.get("touch"):
            return
        name = thing.get("words") or thing.get("type", "")
        if more.get("silent") and ("figure", name) not in self.alive:
            self.dull[("figure", name)] += 1
            if self.dull[("figure", name)] == 2:
                self.find("silent-figure", name=name, sure=thing["what"] == "figure")
        elif more.get("silent") is False:
            self.alive.add(("figure", name))

    def _walked(self, step: dict, more: dict) -> None:
        why, goal, now = more.get("why", ""), more.get("goal"), self.body.clock.now()
        if self.wet and step["verb"] == "walk" and step["by"] != "stroll":
            self.wet["tries"] += 1
            return                                                      # water has a find of its own
        if goal and goal["what"] in ("thing", "item") and step["verb"] == "walk":
            inner = fold(goal.get("inner"))
            wanted = inner and any(inner in text for text in self.wanted)
            if why in ("blocked", "deep") or not why and self._still_high(goal):
                self.reached[goal["id"]] += 1
                if wanted and self.reached[goal["id"]] == 2:
                    self.find("out-of-reach", key=str(goal["id"]), thing=goal.get("inner"))
        if why == "blocked" and more.get("blocker", {}) and more["blocker"].get("seen") is False:
            edge = any(w.get("end") == "drop" for w in self.free)
            self.find("invisible-wall", key=str([round(v / 6) for v in more["blocker"]["at"]]), sure=not edge)
        if step["verb"] != "walk" or not step.get("to") or not step.get("at"):
            return
        moved = math.dist(step["to"][1:4], step["at"][1:4])
        if moved > 2.5 or why not in ("blocked", "deep"):
            self.tries = []
            return
        self.tries.append({"t": now, "angle": round(more.get("angle", 0) / 45) % 8, "at": step["to"]})
        spent, ways = now - self.tries[0]["t"], {t["angle"] for t in self.tries}
        shut = bool(self.free) and all(w["free"] <= 2.5 for w in self.free) and not any(w.get("end") == "drop" for w in self.free)      # a ledge is no hole: he stood on a rock above the quay and had only to turn round
        if shut and len(self.tries) >= 2 or len(ways) >= 5:
            self.find("no-way-out", key=str([round(v / 6) for v in step["to"][1:4]]), sure=shut or len(ways) >= 6)
        elif spent > 20 and len(ways) >= 3:
            self.find("stuck", key=str([round(v / 6) for v in step["to"][1:4]]), seconds=round(spent))

    def _still_high(self, goal: dict) -> bool:
        """He stands below it, and it hangs too high to touch."""
        try:
            now = next((t for t in self.body.game.things() if t["id"] == goal["id"]), None)
        except Exception:                                               # noqa: BLE001  only a check
            return False
        return bool(now) and now["far"] < 3 and now["up"] > 3

    # ------------------------------------------------------------ when the evening is over
    def _shut_out(self) -> None:
        """A guest on a phone who met no page of the place in a whole evening. Only where the place has one, and only when he had time enough."""
        body = self.body
        seconds = body.clock.now() - body.lost_before - body.slow - body.lost
        if body.phone and self.promised and not self.opened and body.broke is None and seconds > PHONE_TIME and body.steps >= PHONE_ACTS:
            self.find("no-way-in", key="phone", minutes=max(2, round(seconds / 60)), missing=sorted(self.promised & set(DOORS), key=list(DOORS).index), at=self.arrived, n=1)

    def end(self) -> None:
        if self.wet:
            self._out_of_the_water()
        self._shut_out()
        try:
            for p in self.body.game.troubles():
                if p["kind"] in ("texture", "model", "font", "shader", "pack"):
                    self.find("client-log", key=p["words"][:80], area=p["kind"], text=p["words"], files=" ".join(p.get("files", [])))
        except Exception:                                               # noqa: BLE001  the client may be gone already
            pass
        for choice in range(self.chosen + 1):
            read = {text: one for (n, text), one in self.texts.items() if n == choice}
            known = Counter(one["tongue"] for one in read.values() if one["tongue"])
            if sum(known.values()) < 6:
                continue
            main, count = known.most_common(1)[0]
            rest = sum(known.values()) - count
            for text, one in read.items():
                tongue = one["tongue"]
                if tongue and tongue != main and count >= 5 and len(text.split()) >= 4 and rest / (rest + count) <= 0.3:
                    # A sign stands there for players of every language the place offers: whether this text could have been translated for him is a question.
                    self.find("other-language", key=text, text=text[:140], tongue=tongue, sure=rest <= 3 and tongue not in self.offers, n=one["n"], at=one["at"], window=one["window"])
        self.flush()
