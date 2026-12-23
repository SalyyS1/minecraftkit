#!/usr/bin/env python3
"""Which kind of server does somebody mean, what of it does the kit make, and what not?

    server_kinds.py "sv tu tiên 30 người có đấu giá"      what was understood, what is ready, what is missing
    server_kinds.py "op prison" --json                      the same as data
    server_kinds.py --list                                  all kinds with their loop
    server_kinds.py --show towny [--language vi]            one kind

read(text) is what new, plan and the tool search use. It never guesses in silence: "how_sure" says sure, likely, guess or
unknown, and "not_understood" holds the words that no table of the kit knows. The table is data/server-kinds.json; words stand
there with their accents, people may leave them out. Standard library only.

A kind is found in five steps: the sentence is cut into words (mckit_themes.words: clauses, "không có"), slang and typing mistakes
become the word that was meant, every phrase of the table is looked for, longer phrases win over shorter ones inside them, and
kinds that only colour another one ("for my friends", "survival") step back behind it.
"""
from __future__ import annotations

import argparse
import difflib
import functools
import json
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mckit_themes as themes  # noqa: E402
import mckit_wish as wish  # noqa: E402
from mckit_wish import not_counted, quests_wanted, without_size  # noqa: E402,F401  (asked for here by the other tools)

TABLE = Path(__file__).resolve().parents[1] / "data" / "server-kinds.json"
SERVER = {"sv", "sever", "severs", "svr", "server", "servers", "serve", "sevrer", "serverr", "sẻver", "srv", "serv", "servr"}
# What people type on a phone, besides the slang of mckit_themes: the word that is meant.
SHORT = {"lm": "làm", "mún": "muốn", "mun": "muốn", "mik": "mình", "mk": "mình", "hc": "học", "ng": "người", "ngta": "người", "nc": "nước", "đg": "đang", "trg": "trong", "ms": "mới", "nhìu": "nhiều", "bít": "biết", "thik": "thích", "thix": "thích", "iu": "yêu", "wá": "quá", "đc": "được", "zui": "vui", "zị": "vậy", "vk": "vợ", "ck": "chồng",
         "yt": "youtube", "1vs1": "1v1", "2vs2": "2v2", "ep": "episode", "eps": "episodes", "wk": "week", "lv": "level", "lvl": "level", "lvls": "levels", "da": "the", "smth": "something", "sth": "something", "bro": "brother", "sis": "sister", "frds": "friends",  "vid": "video", "vids": "video", "rp": "roleplay", "roleplaying": "roleplay", "skool": "school", "frend": "friend", "frnd": "friend", "frnds": "friends", "fren": "friend", "frens": "friends", "bff": "friends", "bros": "friends", "homies": "friends", "buddies": "friends", "mates": "friends", "fam": "family", "famly": "family", "kiddos": "kids",
         "bday": "birthday", "tgt": "together", "ppl": "people", "n": "and", "&": "and", "surv": "survival", "gamemodes": "modes", "civilisation": "civilization", "civilisations": "civilization", "defence": "defense"}
FOR = {"me", "my", "our", "us", "the", "a", "my", "kids", "friends", "frends", "ppl", "u"}                     # "4 me" is "for me", "4 players" is a number
MODE = {"smp", "mode", "gamemode", "network"}                              # like a word for server: a game is meant, no look
JOINERS = {"and", "và", "va", "or", "hoặc", "hoac", "with", "có", "co", "thêm", "them", "plus", "cùng", "cung", "kèm", "kem", "rồi", "roi", "lẫn", "also"}
REFUSES = {"no", "not", "without", "không", "never"}
SMALL = {"the", "a", "an", "my", "your", "his", "her", "their", "our", "its", "some", "all", "of", "in", "on", "with", "for", "it", "is", "are"}      # "steals their hearts"
TURNS = {"to", "when", "where", "while", "if", "who", "that", "but", "khi", "mà", "nhưng", "nếu"}      # a new thought begins: no phrase goes on behind them
LIKE = {"like", "giống", "giong", "kiểu", "kieu", "như", "nhu", "style", "clone", "copy", "y", "hệt"}
# Signs of a game nobody named: two clear ones; a specific one ("hide as blocks") beside words that only say who plays ("my kids"); any clear one is enough for a question when a server or a game is wanted.
ENOUGH, SPECIFIC, ENOUGH_TO_ASK = 1.6, 1.5, 1.0
A_GAME = {"game", "games", "map", "world", "mode", "tro", "choi", "play", "people", "nguoi"}
STEP_BACK = {0: 0.0, 1: 0.9, 2: 1.2, 3: 1.6, 4: 2.0}                       # "soft" of a kind: how far it steps back behind another one
MAIN = ("open", "story")                                                   # families that can share one world
SAYS_NOTHING = set("""ip io com vn net mc java pc online free miễn phí giùm giúp luôn á ơ ờ ừ yêu quý admin owner mod staff member version phiên bản play player players gamer content idea ideas ý tưởng
    kind type sort server's own chính chủ mở lập dựng setup set up create start host run opening open new mới nhất latest every evening buổi tối hằng ngày week month năm tháng tuần ngày giờ hour hours minute minutes phút
    bằng tuổi hay hoặc cũng vừa vẫn mà thôi khoảng tầm cỡ around about roughly max min most least đông vắng full trống""".split())
FAR = re.compile(r"\d+")
# A Vietnamese syllable typed without its accents ("thung", "nghiep"): never a mistyped English word.
SYLLABLE = re.compile(r"(?:ngh|ng|nh|ch|tr|th|ph|kh|gh|gi|qu|[bcdghklmnprstvx])?(?:uye|uya|uyu|oai|oay|uay|uoi|uou|ieu|yeu|uay|ai|ao|au|ay|eo|eu|ia|ie|iu|oa|oe|oi|oo|ua|ue|ui|uo|uu|uy|ye|[aeiouy])(?:ng|nh|ch|[cmnpt])?")
CIRCUMSTANCE = re.compile(r"phones?|mobiles?|ipads?|iphones?|androids?|tablets?|smartphones?|dien|thoai|dt|dtdd|dthoai|xai|bedrock|pe|mcpe|pc|xbox|playstation|crossplay|cross|play|cracked?|tlauncher|gb|gig|ram|offline|online")      # options() reads these


@functools.lru_cache(maxsize=1)
def table() -> dict:
    return json.loads(TABLE.read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=1)
def rows() -> dict:
    """The plugins that server_setup.py installs and configures, by the id of their row in data/server-setup.json."""
    try:
        return json.loads((TABLE.parent / "server-setup.json").read_text(encoding="utf-8"))["plugins"]
    except (OSError, ValueError, KeyError):
        return {}


# ---------------------------------------------------------------- the phrases of the table
def _same(typed: str, meant: str) -> bool:
    """Typed without accents counts for every accent; typed with accents it has to be the word itself. One or many: "zombies" is "zombie"."""
    return themes._said(typed, meant) or len(typed) > 3 and typed.isascii() and meant.isascii() and (typed == meant + "s" or meant == typed + "s")


@functools.lru_cache(maxsize=8192)
def _root(word: str) -> str:
    """An English word without its ending: "raided", "raids" and "raid", "fishing" and "fish", "machines" and "machine"."""
    if not word.isascii() or len(word) < 4 or word == "server":
        return word
    ending = next((e for e in ("ings", "ing", "ies", "ied", "ed", "es", "s") if word.endswith(e) and len(word) - len(e) >= 3), "")
    word = word[:-len(ending)] + ("y" if ending in ("ies", "ied") else "") if ending else word
    return word[:-1] if word[-1] == "e" and len(word) > 3 or len(word) > 3 and word[-1] == word[-2] else word


def _normal(words: list) -> list[str]:
    """Every word for a server is one word, "máy chủ" too; slang is the word it stands for. As many words as before."""
    out = []
    for i, w in enumerate(words):
        following = words[i + 1].text if i + 1 < len(words) else ""
        out.append("server" if w.text in SERVER else "for" if w.text == "4" and following in FOR else SHORT.get(w.text, w.text))
    for i in range(len(out) - 1):
        if themes.plain(out[i]) == "may" and themes.plain(out[i + 1]) == "chu" and words[i].clause == words[i + 1].clause:
            out[i], out[i + 1] = "server", "server"
    return out


@functools.lru_cache(maxsize=1)
def _letters() -> tuple[dict[str, set[str]], set[str]]:
    """(English words of five or more letters in the phrases of the table by first letter, Vietnamese words of the table without their accents)."""
    english: dict[str, set[str]] = {}
    vietnamese: set[str] = set()
    for w in (w for p in (*(p for group in _index()[0].values() for p in group), *(s[0] for group in _signs().values() for s in group)) for w in p.words):
        if not w.isascii():
            vietnamese.add(themes.plain(w))
        elif len(w) >= 5 and w.isalpha() and w != "server" and not SYLLABLE.fullmatch(w):
            english.setdefault(w[0], set()).add(w)
    return english, vietnamese


@functools.lru_cache(maxsize=1)
def _real() -> frozenset:
    return frozenset(table()["real_words"].split())


@functools.lru_cache(maxsize=4096)
def _spelled(word: str) -> str:
    """The word of the table somebody mistyped ("frends", "farmin", "bedrok"), or the word itself. Only when one alone comes close and the word means nothing else."""
    if len(word) < 5 or not word.isascii() or not word.isalpha() or word in _real() or SYLLABLE.fullmatch(word) or word in themes.RIGHT_AS_THEY_ARE or themes.known_word(word, themes.IDLE) or word in themes._vocabulary():
        return word
    english, vietnamese = _letters()
    known = english.get(word[0], set())
    if word.endswith("in") and word + "g" in known:                        # "growin crops"
        return word + "g"
    if word in known or word in vietnamese or word.endswith("s") and word[:-1] in known:
        return word
    most = 2 if len(word) > 8 else 1
    near = [(themes._near(word, w), w) for w in known if abs(len(w) - len(word)) <= most]
    best = min((n for n, _ in near), default=9)
    fits = {w.rstrip("s") for n, w in near if n == best <= most}
    return min((w for n, w in near if n == best), key=len) if len(fits) == 1 else word


class Phrase:
    __slots__ = ("words", "owner", "what", "text", "end", "alone", "exact")

    def __init__(self, text: str, owner: str, what: str):
        self.end = text.endswith("$")                                      # without accents only at the end of a clause: "sv tu", not "sv tu do"
        self.alone = text.endswith("!")                                    # only when the wish says nothing else: "sky", not "a beautiful sky"
        self.exact = text.endswith("=")                                    # only with its accents: "kiem tien" is "kiếm tiền"
        self.text, self.owner, self.what = text.rstrip("$!="), owner, what  # what: strong, weak, like, feature
        self.words = tuple(_normal(themes.words(self.text)))


@functools.lru_cache(maxsize=1)
def _index() -> tuple[dict[str, list[Phrase]], dict[str, Phrase], dict[str, Phrase]]:
    """(phrases by their first word without accents, one-word phrases written as one word, commands like /ah)."""
    first: dict[str, list[Phrase]] = {}
    joined: dict[str, Phrase] = {}
    commands: dict[str, Phrase] = {}

    def add(text: str, owner: str, what: str) -> None:
        if text.startswith("/"):
            commands[text[1:]] = Phrase(text, owner, what)
            return
        p = Phrase(text, owner, what)
        first.setdefault(themes.plain(p.words[0]), []).append(p)
        turned = p.words[1:] + p.words[:1] if p.words[0] == "server" else p.words[-1:] + p.words[:-1] if p.words[-1] == "server" and p.words[0] not in REFUSES else None
        if turned and len(turned) > 1 and what != "feature":               # "earth server" is "sv earth" in Vietnamese
            other = Phrase(text, owner, what)
            other.words = turned
            first.setdefault(themes.plain(turned[0]), []).append(other)
        if len(p.words) == 1 and p.words[0].isascii() and len(p.words[0]) > 5:
            joined.setdefault(p.words[0], p)                               # "bed wars", "life steal", "one block"
    data = table()
    for ident, kind in data["kinds"].items():
        for w in kind["words"]:
            add(w, ident, "strong")
        for w in kind.get("weak", []):
            add(w, ident, "weak")
        for w in kind.get("like", {}):
            add(w, ident, "like")
    for ident, feature in data["features"].items():
        for w in feature.get("words", []):
            add(w, ident, "feature")
    for group in first.values():
        group.sort(key=lambda p: -len(p.words))
    return first, joined, commands


@functools.lru_cache(maxsize=1)
def _signs() -> dict[str, list[tuple[Phrase, frozenset, float]]]:
    """What describes a game without naming it, by its first word: (phrase, the kinds it speaks for, how much it says). A sign of one kind only says most."""
    kinds: dict[str, set[str]] = {}
    for ident, kind in table()["kinds"].items():
        for sign in kind.get("signs", ()):
            kinds.setdefault(sign, set()).add(ident)
    out: dict[str, list] = {}
    for sign, owners in kinds.items():
        p, faint = Phrase(sign.rstrip("-"), "", "sign"), sign.endswith("-")      # "xây-", "house-": people say it about everything
        out.setdefault(_root(themes.plain(p.words[0])), []).append((p, frozenset(owners), 0.3 if faint else {1: 1.0, 2: 0.7, 3: 0.55}.get(len(owners), 0.4) + 0.25 * min(2, len(p.words) - 1 if sign.isascii() else len(p.words) - 2 if len(p.words) > 2 else 0)))      # two syllables are one Vietnamese word
    return out


class Hit:
    __slots__ = ("phrase", "at", "places", "score", "typo")

    def __init__(self, phrase: Phrase, places: list[int], typo: bool = False):
        self.phrase, self.places, self.at, self.typo, self.score = phrase, places, places[0], typo, 0.0


def _fits(phrase: Phrase, start: int, given: list, normal: list[str]) -> list[int] | None:
    """The places of the words of this phrase from `start` on. Up to two words that say nothing may stand between them."""
    places, at, exact = [], start, True
    for n, meant in enumerate(phrase.words):
        skipped = 0
        while True:
            if at >= len(normal) or given[at].clause != given[start].clause:
                return None
            if _same(normal[at], meant) or phrase.what == "sign" and _root(normal[at]) == _root(meant) and normal[at].isascii() and meant.isascii():
                break
            if n == 0 or skipped == 2 or normal[at] == "server" or normal[at] in TURNS or meant == "server" or not (any(c.isdigit() for c in normal[at]) or phrase.what == "sign" and normal[at] in SMALL or themes.known_word(normal[at], themes.IDLE)):
                return None                                                # "sv làm về câu cá" is a fishing server, "sky for my server" is no sky server
            skipped, at = skipped + 1, at + 1
        exact = exact and normal[at] == meant
        places.append(at)
        at += 1
    typed = [normal[i] for i in places]
    if all(w.isascii() for w in typed):
        following = normal[at] if at < len(normal) and given[at].clause == given[start].clause else ""
        if phrase.end and following and (following not in JOINERS or following in ("có", "co")):      # "sv ma" is a ghost server, "server ma giet ai" and "server ma co" are "server mà ..."
            return None
        if not all(w.isascii() for w in phrase.words) and (phrase.exact or len(phrase.words) == 1 and len(typed[0]) < 7 or all(w in themes.MISTAKEN for w in typed)):      # "sung", "mo", "den do" mean too much without their accents
            return None
    return places


def _read_words(text: str) -> tuple[list, list[str], set[int]]:
    """(words as written, words as meant, places of corrected typing mistakes)."""
    given = themes.words(text)
    plain = _normal(given)
    meant = [_spelled(w) for w in plain]
    return given, meant, {i for i, (a, b) in enumerate(zip(plain, meant)) if a != b}


def _hits(text: str, given: list, normal: list[str], mistyped: set[int] = frozenset()) -> list[Hit]:
    first, joined, commands = _index()
    out = []
    others = sum(w != "server" for w in normal)
    for i, word in enumerate(normal):
        for p in first.get(themes.plain(word), ()):
            if (places := _fits(p, i, given, normal)) and not (p.alone and others > len(places) + 1):
                out.append(Hit(p, places, bool(mistyped & set(places))))
        if i + 1 < len(normal) and given[i].clause == given[i + 1].clause and (p := joined.get(word + normal[i + 1])):
            out.append(Hit(p, [i, i + 1]))
    for name in re.findall(r"(?<![\w/])/([a-z]+)\b", text.lower()):
        if name in commands:
            places = [i for i, w in enumerate(given) if w.text == name][:1]
            out.append(Hit(commands[name], places or [0]))
    return out


def _longest(hits: list[Hit]) -> list[Hit]:
    """Of hits that share a word the longer one counts, and of two equally long ones the surer one: in "sv eco sword" it is "eco sword", not "sv eco"."""
    order, kinds = {"strong": 0, "like": 1, "feature": 2, "weak": 3}, table()["kinds"]
    taken: set[int] = set()
    out = []
    for hit in sorted(hits, key=lambda h: (-len(h.places), h.typo, order[h.phrase.what], kinds.get(h.phrase.owner, {}).get("soft", 0), h.at)):
        if not taken & set(hit.places):
            taken |= set(hit.places)
            out.append(hit)
    return sorted(out, key=lambda h: h.at)


# ---------------------------------------------------------------- reading a wish
def _described(given: list, normal: list[str], marks: list[int], hits: list[Hit]) -> list[tuple[float, str, list[int]]]:
    """[(score, kind, places)], best first, for a wish that tells what happens and names no game: "four teams protect their beds".
    A word that is a feature of its own ("vote rewards") only speaks for the kinds that have this feature."""
    kinds = table()["kinds"]
    of_feature = {i: h.phrase.owner for h in hits if h.phrase.what == "feature" for i in h.places}
    named = {i for h in hits if h.phrase.what in ("strong", "like") for i in h.places}
    seen: dict[str, dict[tuple, tuple[float, list[int]]]] = {}
    for i, word in enumerate(normal):
        for p, owners, weight in _signs().get(_root(themes.plain(word)), ()):
            if (places := _fits(p, i, given, normal)) and not set(places) <= named and (p.words[0] in REFUSES or not any(marks[n] == 2 for n in places)):
                for ident in owners:
                    if not {of_feature.get(n) for n in places} <= set(of_feature.values()) - {*kinds[ident]["ready"], *kinds[ident]["missing"]}:
                        seen.setdefault(ident, {})[p.words] = (weight, places)
    for hit in (h for h in hits if h.phrase.what == "weak"):
        seen.setdefault(hit.phrase.owner, {}).setdefault(hit.phrase.words, (0.8, hit.places))
    out = []
    for ident, signs in seen.items():
        taken, score = set(), 0.0
        for weight, places in sorted(signs.values(), key=lambda s: (-len(s[1]), -s[0])):
            if not taken & set(places):                                    # "protect their beds" and "beds" are one sign
                taken |= set(places)
                score += weight
        out.append((round(score - 0.3 * (kinds[ident].get("soft", 0) >= 2), 2), ident, sorted(taken)))
    return sorted(out, key=lambda s: (-s[0], kinds[s[1]].get("soft", 0)))


def size_words(text: str) -> str:
    """"small map", "spawn bến cảng nhỏ": the size of the map with its noun, as they were typed, or ""."""
    size = wish.size_of_map(text)
    return size.phrase if size else ""


def options(text: str) -> dict:
    """Numbers and circumstances: {"players": 20, "phones": True, "cracked": True, "memory": 8, "version": "26.3", "map": "small", "quests": 1}."""
    said, out = themes.plain(text.lower()), {}
    count = re.search(r"(\d{1,4})\s*(?:-\s*(\d{1,4})\s*)?(?:nguoi|ng\b|players?|people|slots?|members?|friends?|dua\b|ban\b|kids|pupils|students|hoc sinh|be\b)", said)
    if count:
        out["players"] = int(count[2] or count[1])
    memory = re.search(r"(\d{1,3})\s*(?:gb|gig|g ram|g\b)", said)
    if memory:
        out["memory"] = int(memory[1])
    if wish.phones(text):
        out["phones"] = True
    if re.search(r"\boffline\b|crack|tlauncher|khong ban quyen|chua mua game|khong can mua", said):
        out["cracked"] = True
    version = re.search(r"\b(1\.\d{1,2}(?:\.\d{1,2})?|2[6-9]\.\d(?:\.\d)?)\b", said)
    if version:
        out["version"] = version[1]
    elif re.search(r"ban moi nhat|newest version|latest version|newest minecraft", said):
        out["version"] = "newest"
    if size := wish.size_of_map(text):
        out["map"] = size.name
    if quests := quests_wanted(text):
        out["quests"] = quests[0]
    return out


NO_IDEA = re.compile(r"(?:khong|chua|ko|hong|chang|k) biet (?:nen |phai |se |la |minh )?(?:lam|mo|xay|choi|chon|tao)\b|\bgoi y\b|\by tuong\b|\bbi y\b|nen (?:lam|mo|choi|tao) (?:sv|server|kieu|the loai|cai) (?:gi|nao)|kieu (?:sv |server )?nao (?:hay|vui|hot|de)"
                     r"|\bno ideas?\b|(?:dont|don't|do not|not sure|no clue) (?:know )?(?:what|which)|(?:what|which) (?:kind|type|sort)? ?(?:of )?(?:minecraft )?(?:server )?(?:should|could|can) i|\bideas? for\b|\bneed (?:an? |some )?ideas?\b|\brecommend|\bsuggest")


def wants_ideas(text: str) -> bool:
    """Do they ask what to make at all?"""
    return bool(NO_IDEA.search(themes.plain(text.lower())))


def _beside(hit: Hit, given: list, normal: list[str]) -> bool:
    """Does a word for a server or a game stand next to it ("zombie server", "sv có nông trại")? Only words that say nothing may lie between."""
    for step, edge in ((-1, min(hit.places)), (1, max(hit.places))):
        i = edge + step
        while 0 <= i < len(normal) and given[i].clause == given[edge].clause and abs(i - edge) <= 3:
            if normal[i] == "server" or normal[i] in MODE:
                return True
            if not themes.known_word(normal[i], themes.IDLE) and normal[i] not in JOINERS:
                break
            i += step
    return False


def _blend(a: str, b: str) -> bool:
    """Can these two be one world? Lifesteal with towns can, SkyBlock with BedWars cannot."""
    kinds = table()["kinds"]
    if min(kinds[a].get("soft", 0), kinds[b].get("soft", 0)) >= 2 or max(kinds[a].get("soft", 0), kinds[b].get("soft", 0)) >= 2 and "survival" not in (a, b):
        return True                                                        # "for my class", "for the family": who plays, not what
    return kinds[a]["family"] in MAIN and kinds[b]["family"] in MAIN and not (kinds[a].get("own_world") or kinds[b].get("own_world"))


def read(text: str) -> dict:
    """What a wish says about the kind of server. Every key is always there; "kind" is None when no kind was heard."""
    data, whole, text = table(), text, wish.without_sizes(wish.without_circumstances(text))
    kinds, features = data["kinds"], data["features"]
    given, normal, mistyped = _read_words(text)
    marks = themes._refused(given)
    speaks = any(w == "server" or w in MODE for w in normal)
    chosen, refused = [], []
    for hit in _longest(_hits(text, given, normal, mistyped)):
        if all(marks[i] == 2 for i in hit.places):
            refused.append(" ".join(given[i].written for i in hit.places))
        else:
            chosen.append(hit)

    scores: dict[str, float] = {}
    best: dict[str, Hit] = {}
    near = {id(h): _beside(h, given, normal) for h in chosen if h.phrase.what == "weak"}
    for hit in (h for h in chosen if h.phrase.what != "feature"):
        what = hit.phrase.what
        value = {"strong": 3.0, "like": 2.7, "weak": 1.6 if near.get(id(hit)) else 0.7}[what] + 0.25 * min(3, len(hit.places) - 1) - 0.6 * hit.typo
        before = {normal[i] for i in range(max(0, hit.at - 3), hit.at) if given[i].clause == given[hit.at].clause}
        if what == "like" and before & LIKE:
            value += 0.2
        if scores and (before & JOINERS or given[hit.at].clause != given[next(iter(best.values())).at].clause):
            value -= 0.5                                                   # "a prison server with a skyblock island": the first one is the server
        ident = hit.phrase.owner
        hit.score = value
        if ident in scores:
            scores[ident] += 0.3
        else:
            scores[ident] = value - STEP_BACK[kinds[ident].get("soft", 0)]
            best[ident] = hit
        if value > best[ident].score:
            scores[ident] += value - best[ident].score
            best[ident] = hit
    named = [k for k, h in best.items() if h.phrase.what in ("strong", "like")]
    if speaks and all(kinds[k].get("soft", 0) >= 3 for k in named):
        for hit in (h for h in chosen if h.phrase.what == "feature"):      # "a server with secret roles": no kind is named, but only one has that
            ident = features[hit.phrase.owner].get("points_to")
            if ident and ident not in scores and (not named or features[hit.phrase.owner].get("defines")):      # "smp with legendary weapons" is more than a survival server
                scores[ident], best[ident], near[id(hit)] = 1.4 + 0.25 * min(3, len(hit.places) - 1), hit, True
    order = sorted(scores, key=lambda k: (-scores[k], best[k].at))
    told = 0.0
    if not order or best[order[0]].phrase.what in ("weak", "feature") or kinds[order[0]].get("soft", 0) >= 2:      # no game is named: what is told about it?
        described = _described(given, normal, marks, chosen)
        if quests_wanted(whole):                                           # "có 1 nv": one quest on a map makes no RPG
            described = [x for x in described if {normal[i] for i in x[2]} - {"nv", "quest", "quests"}]
        enough = SPECIFIC if order and (kinds[order[0]].get("soft", 0) >= 2 or best[order[0]].phrase.what == "weak") else ENOUGH if order or not (speaks or any(themes.plain(w) in A_GAME for w in normal)) else ENOUGH_TO_ASK
        if order and kinds[order[0]].get("soft", 0) >= 2:                   # one kind that says who plays does not push out another one
            described = [x for x in described if kinds[x[1]].get("soft", 0) < 2 or x[1] == order[0]]
        if described and described[0][0] >= enough and (len(described) == 1 or described[0][0] - described[1][0] >= 0.25 or described[1][1] in order[:1]):
            told, ident, places = described[0]
            if ident not in best or best[ident].phrase.what in ("weak", "feature"):
                best[ident] = Hit(Phrase(" ".join(normal[i] for i in places), ident, "sign"), places)
                order = [ident, *(k for k in order if k != ident)]
                scores[ident] = max(scores.get(ident, 0), 1 + scores[order[1]] if len(order) > 1 else 1.0)
    top = order[0] if order else None

    def sureness(ident: str) -> float:
        hit = best[ident]
        if hit.phrase.what == "sign":
            return 0.6 if told >= 2.6 else 0.4
        value = {"strong": 0.95, "like": 0.85}.get(hit.phrase.what, 0.65 if near.get(id(hit)) else 0.35) - 0.15 * hit.typo
        rivals = [k for k in order if k != ident and not _blend(ident, k)]
        if rivals and scores[ident] - scores[rivals[0]] < 0.6:
            value -= 0.2
        return round(max(0.1, value), 2)

    covered = {i for h in (*chosen, *best.values()) for i in h.places}
    mine = {i for h in chosen if h.phrase.what != "feature" for i in h.places}
    wanted = [{"id": h.phrase.owner, "words": " ".join(given[i].written for i in h.places)} for h in chosen if h.phrase.what == "feature"]
    sure = sureness(top) if top else 0.0
    parts = [{"id": k, "confidence": sureness(k), "words": [" ".join(given[i].written for i in h.places) for h in (*chosen, *([best[k]] if best[k].phrase.what == "sign" else [])) if h.phrase.owner == k and h.phrase.what != "feature" or h is best[k]], "like": best[k].phrase.what == "like"} for k in order]
    apart = [k for k in order if k != top and best[k].phrase.what != "weak" and not _blend(top, k) and _joined(given, normal, best[top], best[k])]
    if apart and "network" not in order and any(themes.plain(w) in ("lobby", "sanh", "hub", "cum", "network", "chon") for w in normal):
        apart.append("network")
        if len(apart) > 2 or any(themes.plain(w) in ("ip", "chon", "choose") for w in normal):
            best["network"], order = best[top], ["network", *order]
            apart, top = [top, *apart[:-1]], "network"
    unknown = _not_understood(text, given, covered, marks)
    if top and len(unknown) >= 3:
        sure = round(max(0.1, sure - 0.1), 2)
    if top and kinds[top].get("soft", 0) >= 3 and len(unknown) >= 2:       # "an SMP where ..." and the rest was not understood: more than survival is meant
        sure = min(sure, 0.6)
    seen = {w["id"] for w in wanted}
    return {"kind": top, "confidence": sure, "how_sure": "unknown" if not top else "sure" if sure >= 0.8 else "likely" if sure >= 0.5 else "guess", "second": next((k for k in order[1:]), None), "kinds": parts,
            "sure": sure >= 0.8, "wants_ideas": not (top and sure >= 0.8) and wants_ideas(text), "several": [top, *apart] if apart else [], "features": [w for n, w in enumerate(wanted) if w["id"] not in {x["id"] for x in wanted[:n]}] if seen else [], "options": options(whole), "speaks_of_a_server": speaks,
            "not_understood": unknown, "refused": refused, "places": sorted(mine)}


def _joined(given: list, normal: list[str], a: Hit, b: Hit) -> bool:
    """Are these two named one after the other ("skyblock and bedwars", "skyblock, bedwars"), or is one the colour of the other ("sky survival")?"""
    if a.at > b.at:
        a, b = b, a
    between = range(max(a.places) + 1, b.at)
    return given[a.at].clause != given[b.at].clause or any(normal[i] in JOINERS for i in between)


def _not_understood(text: str, given: list, covered: set[int], marks: list[int]) -> list[str]:
    """Words that neither the kinds, nor the features, nor the looks of the kit know, in the way they were written."""
    left = []
    for t in themes.tokens(text):
        inside = set(range(t.at, t.end))
        word = t.meaning
        if t.refused or inside & covered or word in themes._vocabulary() or word in SAYS_NOTHING or themes.plain(word) in SAYS_NOTHING or FAR.fullmatch(word) or len(word) < 2 or word == "bang" or CIRCUMSTANCE.fullmatch(themes.plain(word)):
            continue
        if given[t.at].text in SERVER or given[t.at].text in MODE or given[t.at].text in SHORT or marks[t.at] == 1 or re.fullmatch(r"\d+\w{0,3}", word):
            continue
        left.append(t)
    return list(dict.fromkeys(themes._phrases(left, text))) if left else []


# ---------------------------------------------------------------- what the look reader still needs to hear
def for_the_look(text: str, found: dict | None = None) -> str:
    """The wish without the words that name the kind of server: "donut smp" is no sweet, "sv prison" no castle. Words that are a look as well
    ("tu tiên", "zombie") stay."""
    found = found or read(text)
    kinds, features = table()["kinds"], table()["features"]
    given, normal, mistyped = _read_words(text)
    away = set()
    for hit in _longest(_hits(text, given, normal, mistyped)):
        if hit.phrase.what == "feature":
            if features[hit.phrase.owner]["have"] == "no":
                away |= set(hit.places)
            continue
        keep = [p for w in kinds[hit.phrase.owner].get("keep", []) if (p := Phrase(w, "", ""))]
        stays = {i for p in keep for i in hit.places if (places := _fits(p, i, given, normal)) for i in places}
        away |= set(hit.places) - stays
    out, clause = [], None
    for i, w in enumerate(given):
        if i in away:
            continue
        out.append(("" if clause in (None, w.clause) else ", ") + w.written)
        clause = w.clause
    return " ".join(out).replace(" , ", ", ").strip(" ,")


def look_for(found: dict) -> str:
    """Words for --as that suit this kind when the wish names no look: a series gives its own, else the kind does."""
    if not found["kind"]:
        return ""
    kind = table()["kinds"][found["kind"]]
    said = " ".join(w for k in found["kinds"] if k["id"] == found["kind"] for w in k["words"]).lower()
    return next((look for name, look in kind.get("like", {}).items() if look and name in said), kind["look"])


def look_words(text: str, found: dict) -> tuple[str, list[str]]:
    """(the words a starter is made from, what the kind added to them). A wish without a look gets the one that suits the kind. A wish with a setting
    but without a place gets the place of the kind: "kitpvp samurai" is an arena in that setting."""
    if not found["kind"]:
        return text, []
    rest, own = for_the_look(text, found), look_for(found)
    preset = themes.resolve(rest)[1] if rest else {"heard": {}, "land": {}}
    setting = bool(rest) and themes.pick(rest)[1]
    placed = any(what.startswith(("landmark", "layout")) or what.endswith("as the ground") for what in preset["heard"])
    if not setting and not placed:
        coloured = [w for ws in (preset["heard"].get("colours") or [],) for w in ws]
        return " ".join([own, *coloured]), own.split()
    place = [w for w in own.split() if w not in themes.PRESETS]
    if placed or not place:
        return rest, []
    unfit = set(themes.resolve(f"{rest}, {' '.join(place)}")[1]["unused"])
    place = [w for w in place if w not in unfit]
    return ", ".join([rest, *([" ".join(place)] if place else [])]), place      # behind a comma: "no ships" must not refuse them


# ---------------------------------------------------------------- telling it
def label(ident: str, language: str = "en") -> str:
    return table()["features"][ident][language]


def done_by(ident: str) -> list[str]:
    """The rows of the plugin table that do this feature, those that are there."""
    return [row for row in table()["features"][ident].get("by", {}).get("rows", ()) if row in rows()]


def have(ident: str) -> str:
    """yes, partly or no. What a plugin of the checked table does counts as soon as its row is there."""
    feature = table()["features"][ident]
    return feature["by"]["have"] if done_by(ident) else feature["have"]


def note(ident: str, language: str = "en") -> str:
    """What is still missing of a feature that is there in part."""
    feature = table()["features"][ident]
    return (feature["by"] if done_by(ident) else feature).get("note", {}).get(language, "")


def named(ident: str, language: str = "en") -> str:
    """The label, with the plugin that does it: "safe trade between two players (AxTrade)"."""
    plugins = ", ".join(rows()[row]["name"] for row in done_by(ident))
    return label(ident, language) + (f" ({plugins})" if plugins else "")


def stands(kind: str | None, wanted: list[dict] = (), state: str = "no") -> list[str]:
    """Features in this state that the wish names or the kind needs, what the wish names itself first."""
    row = table()["kinds"][kind] if kind else {"ready": (), "missing": ()}
    return [f for f in dict.fromkeys([*(w["id"] for w in wanted), *row["ready"], *row["missing"]]) if have(f) == state]


def missing(kind: str | None, wanted: list[dict] = ()) -> list[str]:
    """Features this kind needs, or the wish names, that the kit does not make."""
    return stands(kind, wanted, "no")


def half(kind: str | None, wanted: list[dict] = ()) -> list[str]:
    """Features the kit makes in part."""
    return stands(kind, wanted, "partly")


def ready(kind: str | None, wanted: list[dict] = ()) -> list[str]:
    return stands(kind, wanted, "yes")


def setup(kind: str) -> dict:
    """How server_setup.py starts such a server: {"base": one of its kinds or "", "add": [rows], "leave": [rows]}. Rows it does not have yet are left out."""
    row = table()["kinds"][kind]
    return {"base": row.get("base") or "", "add": [x for x in row.get("add", ()) if x in rows()], "leave": list(row.get("without", ()))}


def adds(kind: str | None, wanted: list[dict] = ()) -> list[str]:
    """The words for `mckit.py add` that suit this kind: ["daily", "quests"]."""
    features = table()["features"]
    return list(dict.fromkeys(features[f]["add"] for state in ("yes", "partly") for f in stands(kind, wanted, state) if "add" in features[f]))


def support(kind: str) -> str:
    """ready, partly, look or none. The first thing in "missing" is the heart of a kind: does a plugin of the table do it, there is more than a look; is that plugin not there yet, there is only a look."""
    row = table()["kinds"][kind]
    if row["support"] == "look" and have(row["missing"][0]) != "no":
        return "partly"
    return "look" if row["support"] == "partly" and any(x not in rows() for x in row.get("add", ())[:1]) else row["support"]


def sentence(found: dict, language: str = "en") -> str:
    """One honest sentence for the user: the kind, its loop, what is there, what is not."""
    vi = language == "vi"
    if not found["kind"] and found["wants_ideas"]:
        return ("Ba kiểu dễ bắt đầu: sinh tồn cho nhóm bạn, SkyBlock để cày nhiều tuần, BedWars cho một buổi tối. Bạn thích kiểu nào? Hoặc kể mình nghe: ai sẽ chơi, và mọi người thích xây, đánh nhau, cày đồ hay theo cốt truyện?" if vi else
                "Three that start well: survival for a group of friends, SkyBlock for many weeks, BedWars for one evening. Which one sounds right? Or tell me who plays, and whether they like to build, fight, collect or follow a story.")
    if not found["kind"]:
        words = ", ".join(found["not_understood"])
        if vi:
            return ("Mình chưa hiểu đây là kiểu server gì" + (f" (chưa rõ: {words})" if words else "") + ". Người chơi vào sv sẽ làm gì mỗi tối? Kể tên một sv giống vậy cũng được.")
        return ("I do not know this kind of server yet" + (f" (not understood: {words})" if words else "") + ". What do the players do there every evening? The name of a similar server helps as well.")
    kind = table()["kinds"][found["kind"]]
    gaps = missing(found["kind"], found["features"])
    names = [label(f, language) for f in gaps[:5]]
    head = f"{kind['title'][language]}: {kind['loop'][language]}."
    if vi:
        return head + (f" Chưa có sẵn: {'; '.join(names)}." if names else " Phần cần thiết đã có sẵn.")
    return head + (f" Not made yet: {'; '.join(names)}." if names else " What it needs is ready.")


def brief(found: dict, language: str = "en") -> list[str]:
    """What `new` says about the kind of server: a few lines. The whole of it is report()."""
    data = table()
    if not found["kind"]:
        if not found["speaks_of_a_server"] and not found["wants_ideas"]:
            return []                                                      # a look alone fits every kind
        return [f"  kind    not known{': ' + ', '.join(found['not_understood']) if found['not_understood'] and not found['wants_ideas'] else ', the wish names none'}. Ask the user: {sentence(found, language)}"]
    kind = data["kinds"][found["kind"]]
    lines = [f"  kind    {found['kind']}: {kind['title']['en']} ({how_sure(found)}). Loop: {kind['loop']['en']}"]
    if found["how_sure"] == "guess":
        lines.append("          only a guess: ask before you build on it, or say it with --kind")
    if found["several"]:
        lines.append(f"          the wish names {len(found['several'])} games: {', '.join(data['kinds'][k]['title']['en'] for k in found['several'])}. Each needs a world of its own, begin with one")
    if gaps := missing(found["kind"], found["features"]):
        lines.append(f"  missing for this kind: {'; '.join(label(f) for f in gaps)}")
    if parts := [f"{named(f)}, but {note(f)}" for f in half(found["kind"], found["features"])]:
        lines.append(f"  partly  {'; '.join(parts)}")
    return [*lines, f"  tell    {sentence(found, language)}"]


def how_sure(found: dict) -> str:
    words = ", ".join(w for k in found["kinds"] if k["id"] == found["kind"] for w in k["words"])
    second = f"; or {table()['kinds'][found['second']]['title']['en']}?" if found["second"] and found["how_sure"] != "sure" else ""
    return f"{found['how_sure']}, from the words: {words}{second}"


def report(found: dict, language: str = "en") -> list[str]:
    """What an assistant has to know before anything is written: understood, ready, half, missing, plugins, questions."""
    data = table()
    if not found["kind"]:
        lines = ["kind     unknown: no kind of server stands in these words" + ("" if found["speaks_of_a_server"] else ". A look alone is fine: map, menus and items fit every kind")]
        lines += [f"  unclear  {', '.join(found['not_understood'])}"] if found["not_understood"] and not found["wants_ideas"] else []
        lines += [f"  asked    {named(f['id'])}: {STATE[have(f['id'])]}" for f in found["features"]]
        return [*lines, f"  ask      {sentence(found, language)}"]
    kind = data["kinds"][found["kind"]]
    lines = [f"kind     {found['kind']}: {kind['title']['en']} ({how_sure(found)})", f"  loop     {kind['loop']['en']}", f"  first    {' > '.join(kind['first']['en'])}"]
    if found["several"]:
        lines.append(f"  several  {', '.join(data['kinds'][k]['title']['en'] for k in found['several'])}: each needs a world of its own. Start with one and open the next when people play at the same time; gates: references/project-workflow.md, more servers: references/server-from-zero.md")
    if any(k["like"] for k in found["kinds"] if k["id"] == found["kind"]):
        lines.append("  careful  a famous name says how it plays. It is no theme and no name for the new server")
    lines.append(f"  ready    {'; '.join(named(f) for f in ready(found['kind'], found['features'])) or 'nothing of its own'}")
    if parts := half(found["kind"], found["features"]):
        lines.append("  partly   " + "; ".join(f"{named(f)}, but {note(f)}" for f in parts))
    if gaps := missing(found["kind"], found["features"]):
        lines.append(f"  missing  {'; '.join(label(f) for f in gaps)}")
    known, others = [], []
    for ident in kind.get("helpers", ()):
        (known if ident in rows() else others).append(ident)
    if known:
        lines.append("  extras   free, installed and set up with --add: " + "; ".join(f"{ident} ({data['helpers'][ident]['for']['en']})" for ident in known))
    if others:
        lines.append("  helpers  free, but nobody of us tried them: " + "; ".join(f"{h['name']} ({h['for']['en']}; {h['licence']}; {h['source']})" for h in (data["helpers"][x] for x in others)))
    if kind.get("base"):
        lines.append(f"  plugins  {plan_command(found['kind'])}")
    if words := adds(found["kind"], found["features"]):
        lines.append(f"  in a project  mckit.py add {','.join(words)}")
    lines.append(f"  size     {found['options'].get('players') or kind['players']} players" + (f"; {memory(kind, found['options'].get('players'))}" if kind.get("base") else ""))
    if kind.get("version"):
        lines.append(f"  version  {kind['version']['en']}")
    elif version := new_version():
        lines.append(f"  version  {found['options'].get('version') or version}" + ("" if found["options"].get("version") else ": most servers run it. A server that exists keeps its own"))
    lines += [f"  careful  {kind['careful']['en']}"] if kind.get("careful") else []
    lines += [f"  instead  {kind['instead']['en']}"] if kind.get("instead") else []
    lines += [f"  ask      {q[language]}  (without an answer: {q['default'][language]})" for q in kind.get("ask", [])]
    lines += [f"  unclear  {', '.join(found['not_understood'])}: ask, or say that it was not understood"] if found["not_understood"] else []
    return [*lines, f"  say      {sentence(found, language)}"]


STATE = {"yes": "ready", "partly": "partly there", "no": "not made yet"}


def plan_command(kind: str) -> str:
    """The command that plans the server itself; it reads this table for what the kind adds and leaves out."""
    script = str(Path(__file__).with_name("server_setup.py"))
    return f"{'python' if os.name == 'nt' else 'python3'} {json.dumps(script) if ' ' in script else script} plan \"their words\" --kind {kind}"


def make_command(kind: str, words: str) -> str:
    """The command that writes the whole server folder."""
    script = str(Path(__file__).with_name("server_setup.py"))
    return f"{'python' if os.name == 'nt' else 'python3'} {json.dumps(script) if ' ' in script else script} make FOLDER {json.dumps(words, ensure_ascii=False)} --kind {kind}"


def whole_server(found: dict) -> bool:
    """Do they want a server to open, or only a look? A word for a server or a game that is no look as well ("skyblock", not "xianxia"), how many people play, on
    which phones, with how much memory."""
    kind = table()["kinds"].get(found["kind"], {})
    game = found["sure"] and (kind.get("own_world") or not kind.get("keep"))
    return bool(kind.get("base")) and kind["support"] != "none" and bool(game or found["speaks_of_a_server"] or {"players", "phones", "cracked", "memory"} & set(found["options"]))


def two_tools(found: dict) -> str:
    """One sentence: which of the two tools of the kit makes this wish. A project knows no phones, no ranks and no homes; server_setup.py knows no look."""
    phones = " and phone players" if found["options"].get("phones") else ""
    if whole_server(found):
        return f"The whole server with its plugins{phones} comes from server_setup.py make, only its spawn map, menus and items from mckit.py new; mckit.py deploy --folder FOLDER puts the second into the first."
    if phones:
        return "Phone players are no part of a project: server_setup.py make FOLDER \"their words\" --bedrock builds a server they can join."
    return ""


def new_version() -> str:
    """The version a new server of the kit gets, "" in a copy without the table of versions."""
    try:
        import mc_versions
        return mc_versions.choose("new")
    except (ImportError, OSError, ValueError, KeyError):
        return ""


def memory(kind: dict, players: int | None = None) -> str:
    """Java memory after the rule of server_setup.py, from its own table."""
    base = json.loads((TABLE.parent / "server-setup.json").read_text(encoding="utf-8"))["kinds"][kind["base"]]
    need = -(-(base["heap_mb"] + base["mb_per_player"] * (players or kind["players"])) // 512) * 0.5
    return f"about {need:g} GB for Java"


def close(name: str) -> str:
    near = difflib.get_close_matches(name, table()["kinds"], 3, 0.5)
    return f"There is no kind {name!r}." + (f" Close: {', '.join(near)}." if near else "")


def of(ident: str, text: str = "") -> dict:
    """The reading when somebody names the kind himself."""
    found = read(text) if text else {**read(""), "speaks_of_a_server": True}
    rest = [k for k in found["kinds"] if k["id"] != ident]
    mine = next((k for k in found["kinds"] if k["id"] == ident), {"id": ident, "words": ["chosen"], "like": False})
    return {**found, "kind": ident, "confidence": 1.0, "how_sure": "sure", "kinds": [{**mine, "confidence": 1.0}, *rest], "second": rest[0]["id"] if rest else None, "several": []}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("words", nargs="*", help="the wish, in the words of the user")
    p.add_argument("--list", action="store_true", help="all kinds")
    p.add_argument("--show", metavar="KIND", help="one kind")
    p.add_argument("--language", choices=("en", "vi"), help="language of questions and of the sentence for the user; default: the one of the wish")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    data = table()
    if a.list:
        for ident, kind in data["kinds"].items():
            print(f"{ident:14} {data['support'][support(ident)]['en']:12} {kind['title']['en']}: {kind['loop']['en']}")
        return 0
    text = " ".join(a.words)
    if not (text or a.show):
        p.error("say what kind of server is wanted, or use --list")
    if a.show and a.show not in data["kinds"]:
        print(close(a.show), file=sys.stderr)
        return 2
    found = of(a.show, text) if a.show else read(text)
    language = a.language or ("vi" if text and themes._vietnamese(themes.words(text)) else "en")
    print(json.dumps({**found, "say": sentence(found, language)}, ensure_ascii=False, indent=1) if a.json else "\n".join(report(found, language)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
