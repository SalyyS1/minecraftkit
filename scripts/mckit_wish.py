"""The small words of a wish: how large ("spawn bến cảng nho nhỏ thôi"), how many quests ("có 1 nv"), who plays on a phone ("choi bang dt").

sizes() finds every size and says what it belongs to: the map, a thing on the map, the server, or a child ("cho mấy đứa nhỏ"). The other
readers of the kit get the wish without these words (look_text), so that "bang dt" is no ice and "bản đồ nhỏ" no minimap.

Vietnamese puts the size behind the place ("spawn bến cảng màu xanh nhỏ"), English before it ("a small harbour"), and people leave the accents
out. So the words are compared without accents, and what stands round them decides: "map bé" is small, "map cho bé" is for a child.
Everything here works on the text as it was typed and gives back places in it. Standard library only.
"""
from __future__ import annotations

import functools
import re
import unicodedata
from typing import NamedTuple

import mckit_themes as themes


class Bit(NamedTuple):
    bare: str             # small letters, no accents
    written: str
    start: int
    end: int
    clause: int


class Size(NamedTuple):
    name: str             # small or large
    about: str            # map, thing or server
    start: int            # the words of the size alone
    end: int
    phrase: str           # with the noun it belongs to: "spawn bến cảng nhỏ"


def same_length(text: str) -> tuple[str, str]:
    """(the text, the text without accents and in small letters), both with the same letters at the same places."""
    text = unicodedata.normalize("NFC", text)
    letter = lambda c: "d" if c in "đĐ" else " " if c in "-_" else unicodedata.normalize("NFD", c)[0]
    return text, "".join(letter(c).lower()[:1] or c for c in text)


@functools.lru_cache(maxsize=512)
def bits(text: str) -> tuple[Bit, ...]:
    whole, bare = same_length(text)
    out, clause = [], 0
    for hit in re.finditer(r"\w+|[,.;:!?()\[\]\n/|+&=]", bare):
        if hit[0] in ",.;:!?()[]\n/|+&":
            clause += 1
        else:
            out.append(Bit(hit[0], whole[hit.start():hit.end()], *hit.span(), clause))
    return tuple(out)


def _set(text: str) -> frozenset:
    return frozenset(text.split())


# ---------------------------------------------------------------- how large
SMALL = _set("nho be ti xiu mini small smaller smallish smol tiny little lil compact")
LARGE = _set("to lon rong bu big bigger large larger huge giant gigantic massive enormous")
ENGLISH = _set("small smaller smallish smol tiny little lil compact big bigger large larger huge giant gigantic massive enormous mini")
BEFORE = _set("hoi that sieu cuc rat kha co size kich thuoc thu very really pretty so quite kinda super just fairly rather too nice")      # "hơi nhỏ", "cỡ nhỏ", "thu nhỏ"
AFTER = {"small": _set("nho be ti xiu teo xinh xan nhan gon gang thoi lai hon chut vua hin con co cute little tiny"), "large": _set("to lon rong bu dung rai lam that hon ra co sieu khong lo vo bo qua cute vai ghe")}
LONE_LARGE = (("khong", "lo"), ("hoanh", "trang"), ("menh", "mong"), ("bao", "la"), ("rong", "rai"))
MODERATE = (("vua", "thoi"), ("vua", "vua"), ("vua", "phai"), ("vua", "tam"), ("vua", "du"))      # "vừa thôi" asks for less than usual; "vừa đẹp vừa ngầu" is no size
NOT = _set("dung khong ko k hong hok no not dont without isnt nothing kg khum")
BETWEEN_NOT = _set("can phai lam qua duoc nen co cho de too that very so be it a make want need muon thich xay")      # "đừng làm to quá", "not too big"
MAP = _set("map maps world spawn spawns lobby hub sanh")
MAP_TWO = (("ban", "do"), ("the", "gioi"))
SERVER = _set("server servers sv svr sever serve smp") | {"chu"}
OPENS = _set("co voi va cho them kem cung vs roi gom nhung ma with and for has have having plus where that but on near by beside behind inside who of cua o tren ben")
LISTS = _set("co voi va them kem cung vs gom with and has have having plus")              # what follows is one thing among others
PEOPLE = _set("dua em tre ban nguoi nhoc chau hoc sinh cac may cho co cau chi anh kid kids child children brother brothers bro sister sis cousin cousins son daughter boy boys girl girls friend friends guy guys team group nhom lop ones tui bon dam lu")
CHILD_BEHIND = _set("nha gai trai minh em choi tuoi yeu la hoc thich muon con va ba me to")      # "bé nhà em", "bé gái", "bé chơi"
# After "to" and "be" only these go on with a size: "map to cho 50 người", not "a map to download" or "bậc thang bê tông".
GOES_ON = _set("cho co voi va kieu mau tong tone nha nhe nhen di a o tren duoi giua ven gan nua vay ma nhung choi danh la dep xinh nhung mn ban ae ad may vs cung thoi hon qua lam that ra vo ti xiu teo gon cute sieu bu dung lon to be nho rong dau khong nao u vai ghe")
# An English noun ends before these: "a tiny island what do i do first".
NOUN_ENDS = _set("what how do does did i we they he she it my only every evry so then n w at to from or if when can get gets just please pls lol help thx you u are is r was were in 4 & =") | OPENS
NO_THING = _set("bit thanks fan problem deal game community help time lot lots idea too more less one ones youtuber thing things")
CLASSIFIERS = _set("mot 1 cai con chiec ngoi can toa lam xay tao mo e em minh a an the my our lm xin giup ho dum gium cho i want need make build we us please pls some muon can toi tui de t s")
# Places that can be the whole map. Buildings are not here: "a tiny castle" may stand on a large map.
GROUNDS = themes.GROUND, {k: themes.EXTRA[k] for k in ("village", "forest")}, {k: v for k, v in themes.LAYOUT.items() if k != "harbour"}, {"floating market": themes.THINGS["floating market"]}
MORE_GROUNDS = """garden meadow beach ocean sea oasis desert dungeon space_station city kingdom atlantis farm hell heaven ranch wonderland galaxy factory academy school cove town island biển bãi_biển đảo sa_mạc vũ_trụ
    thành_phố vương_quốc thủy_cung nông_trại trang_trại đồng_quê làng_quê địa_ngục thiên_đường thiên_đàng xứ_sở_thần_tiên hầm_ngục trường_học trường nhà_máy vườn_hoa vùng_đất bến_xe ốc_đảo ao_làng chợ_đêm night_market market bazaar"""


@functools.lru_cache(maxsize=1)
def _grounds() -> frozenset:
    """Places as tuples of words without accents: ("ben", "cang")."""
    names = [w for table in GROUNDS for words in table.values() for w in words.split()] + MORE_GROUNDS.split()
    return frozenset(tuple(themes.plain(w).split("_")) for w in names if len(themes.plain(w)) > 2)


@functools.lru_cache(maxsize=1)
def _buildings() -> frozenset:
    return frozenset(tuple(themes.plain(w).split("_")) for words in themes.LANDMARK.values() for w in words.split())


def _holds(said: list[str], names) -> bool:
    return any(tuple(said[i:i + n]) in names for n in (1, 2, 3) for i in range(len(said) - n + 1))


def _names_the_map(said: list[str]) -> bool:
    return bool(MAP & set(said)) or _holds(said, frozenset(MAP_TWO))


def _english(row: tuple[Bit, ...]) -> bool:
    return bool({b.bare for b in row} & _set("the a an with and for my i should is of want make it one some please")) and not themes._vietnamese(themes.words(" ".join(b.written for b in row)))


def _refuses(row: tuple[Bit, ...], i: int) -> bool:
    """Is this "không", "đừng", "not"? "dung" without accents is one only before "lam", "to" and the like: "dung map nho" is dựng or dùng."""
    if row[i].bare != "dung":
        return row[i].bare in NOT
    return row[i].written.lower() == "đừng" or row[i].written.lower() == "dung" and i + 1 < len(row) and row[i + 1].bare in ("lam", "to", "co", "cho", "de", "lon", "qua", "nho")


def _runs(row: tuple[Bit, ...]):
    """(small or large, first word, word behind the last) of every size in the wish, with the words that only make it stronger."""
    accented = {b.clause for b in row if not b.written.isascii()}          # people mix: one half with accents, the other without
    english = _english(row)
    i = 0
    while i < len(row):
        accents = row[i].clause in accented
        here, following = row[i], row[i + 1] if i + 1 < len(row) and row[i + 1].clause == row[i].clause else None
        pair = (here.bare, following.bare) if following else ()
        behind = row[i + 2] if following and i + 2 < len(row) and row[i + 2].clause == here.clause else None
        name, end = "", i + 1
        if pair in MODERATE:
            name, end = "small", i + 2
        elif pair in LONE_LARGE and not (pair == ("khong", "lo") and behind and behind.bare == "lang"):      # "không lo lắng" is no worry
            name, end = "large", i + 2
        elif here.bare in SMALL or here.bare in LARGE:
            name = "small" if here.bare in SMALL else "large"
            if not _is_size(row, i, accents, english):
                name = ""
        if following and here.bare in ("to", "lon", "rong") and following.bare == "bang" and behind and not (accents and following.written.lower() == "băng"):
            end = next((k for k in range(i, len(row)) if row[k].clause != here.clause), len(row))
            yield "as large as", i, end                                    # "to bằng cái sân bóng": a measure the starters do not know
            i = end
            continue
        if not name:
            i += 1
            continue
        while end < len(row) and row[end].clause == here.clause and row[end].bare in AFTER[name]:
            n = row[end].bare                                              # "nhỏ có hồ" goes on with the wish, "nhỏ co" does not
            if n in ("co", "ra", "to", "con") and not (n == "to" and name == "large" and row[end - 1].bare in ("to", "sieu")) or n == "khong" and not (end + 1 < len(row) and row[end + 1].bare == "lo"):
                break
            if n in ("nho", "be", "vua") and name == "small" and end + 1 < len(row) and row[end + 1].bare in CHILD_BEHIND and n == "be":
                break
            end += 1
        first = i
        while first and row[first - 1].clause == here.clause and row[first - 1].bare in BEFORE and not (row[first - 1].bare == "co" and row[first - 1].written.lower() not in ("cỡ", "co")) and not (row[first - 1].bare == "co" and not accents and first > 1 and row[first - 2].bare not in MAP):
            first -= 1
        while end < len(row) and row[end].clause == here.clause and row[end].bare in ("qua", "lam", "dau", "ti", "chut"):
            end += 1
        turned = first
        while turned and row[turned - 1].clause == here.clause and first - turned < 3 and row[turned - 1].bare in BETWEEN_NOT and not _refuses(row, turned - 1):
            turned -= 1
        if turned and row[turned - 1].clause == here.clause and _refuses(row, turned - 1):
            if name == "large":                                             # "đừng to quá", "ko cần to đâu": rather a small one
                yield "small", turned - 1, end
        else:
            yield name, first, end
        i = end


def _is_size(row: tuple[Bit, ...], i: int, accents: bool, english: bool) -> bool:
    """Is this word about a size at all? "nho" with other accents round it is a grape, "bé" may be a child, "to" an English word."""
    here = row[i]
    same = lambda k: 0 <= k < len(row) and row[k].clause == here.clause
    before, after = row[i - 1].bare if same(i - 1) else "", row[i + 1].bare if same(i + 1) else ""
    written = here.written.lower()
    if here.bare == "nho":
        return not (accents and written == "nho" and after != "nho") and after not in ("dan",) and before not in ("tu", "hoi") or before == "hoi" and after != "dan"
    if here.bare in ("be", "ti", "xiu"):
        if here.bare == "xiu" or here.bare == "ti" and written != "ti" and written != "tí":
            return False                                                   # they only follow another one: "nhỏ xíu"
        if here.bare == "ti":
            return after in ("hon", "teo", "ti", "xiu") and not english
        if english or accents and written != "bé":
            return False
        if after == "tong":                                                # "bê tông" is concrete
            return False
        if before in ("co", "size", "loai", "thuoc") and (before != "co" or row[i - 1].written.lower() in ("cỡ", "co")):
            return True                                                    # "cảng biển cỡ bé"
        if after in ("be", "ti", "xiu", "thoi", "hon", "teo", "nho", "gon", "xinh"):
            return before not in ("cho", "cac", "em", "con", "may") or after in ("ti", "xiu", "teo", "be")
        return (not after or after in GOES_ON) and before not in PEOPLE and before not in ("", "va", "voi", "cung", "vs") and after not in CHILD_BEHIND and not after.isdigit()
    if here.bare == "to":
        return not english and written == "to" and before not in ("giay", "me") and (not after or after in GOES_ON) and (before in MAP or before in ("do", "gioi", "to", "co", "size", "sieu", "that", "hoi", "rong") or after in ("to", "dung", "bu", "lon", "qua", "hon", "lam", "vo", "that", "thoi", "bang", "vai", "ghe") or before in NOT or before in BETWEEN_NOT or not after or before != "" and themes._vietnamese(themes.words(" ".join(b.written for b in row))))
    if here.bare == "lon":
        return before not in ("nguoi", "nguoi", "ong", "ba") and after not in ("len", "nho", "tuoi") and before != "nho"
    if here.bare == "rong":
        return before != "mo" and written != "rồng" and written != "rỗng" and (written == "rộng" or after == "rai" or before in ("hoi", "that", "rat", "sieu") or before in MAP or before == "do") and after not in ("bang", "lua", "den", "vang")      # "rong" without accents is a dragon first
    if here.bare == "bu":
        return before != "an" and written in ("bu", "bự")
    if here.bare == "mini":
        return after not in ("game", "games", "map", "maps", "boss", "bosses", "event", "events", "me")
    if here.bare in ("smaller", "bigger", "larger") and after not in MAP and before not in (*MAP, "be", "is", "do"):
        return False                                                       # "like 2b2t but smaller"
    if here.bare in ENGLISH and after in NO_THING and not (after in ("one", "ones") and not same(i + 2)):
        return False                                                       # "a small one" is a size, "a big one night event" none
    return True


# Without accents some of the words that open a new thought are the first half of a place: "bến cảng", "chợ nổi", "cửa hàng", "cung điện".
HALF = {"ben": _set("cang tau xe thuyen do vinh song"), "cho": _set("noi dem tet hoa que troi"), "cua": _set("hang"), "cung": _set("dien"), "co": _set("trang dien"), "tren": frozenset()}
ACCENTED = {"co": ("có", "co"), "cho": ("cho",), "ma": ("mà", "ma"), "cua": ("của", "cua"), "cung": ("cùng", "cung", "cũng"), "ben": ("bên", "ben"), "va": ("và", "va"), "voi": ("với", "voi"), "o": ("ở", "o"), "them": ("thêm", "them"), "kem": ("kèm", "kem"), "gom": ("gồm", "gom"), "nhung": ("nhưng", "nhung", "những")}


def _opens(row: tuple[Bit, ...], i: int, stop: int) -> bool:
    """Does the noun of a size begin behind this word? stop: where the size begins."""
    here = row[i]
    if here.bare not in OPENS or here.bare in ACCENTED and here.written.lower() not in ACCENTED[here.bare] or here.written in ("ma", "cung", "ben", "o", "cua", "them", "kem", "gom", "nhung") and any(not x.written.isascii() for x in row if x.clause == here.clause):      # "cổ" is no "có", "chợ" no "cho", "trường học ma ám" is haunted
        return False
    following = row[i + 1].bare if i + 1 < stop else ""
    return not (following in HALF.get(here.bare, ()) or not following and here.bare in ("co", "cho", "ma", "ben"))      # "lang co nho", "cho nho": an old village, a market


def _owner(row: tuple[Bit, ...], first: int, end: int) -> tuple[int, int, bool]:
    """(first word, word behind the last, stands in a list?) of the noun a size belongs to, the size itself included."""
    clause, english = row[first].clause, row[end - 1].bare in ENGLISH or row[first].bare in ENGLISH
    if english and first and row[first - 1].clause == clause and (row[first - 1].bare in MAP or row[first - 1].bare == "do"):      # "spawn mini kiểu lâu đài"
        english = False
    a, b, listed = first, end, False
    if english and end < len(row) and row[end].clause == clause and row[end].bare not in NOUN_ENDS and row[end].bare not in ("one", "ones"):
        while b < len(row) and row[b].clause == clause and row[b].bare not in NOUN_ENDS and b - end < 4:
            b += 1
        listed = first > 0 and row[first - 1].clause == clause and any(x.bare in LISTS for x in row[max(0, first - 2):first] if x.clause == clause)
        return a, b, listed
    while a and row[a - 1].clause == clause and not _opens(row, a - 1, first):
        a -= 1
    if a and row[a - 1].clause == clause:
        word = row[a - 1]
        listed = word.bare in LISTS
        if word.bare in ("tren", "o", "of", "ben", "on", "cua"):           # "đền trên núi nhỏ": one phrase, look further
            more = _owner(row, a - 1, a)
            return more[0], b, more[2]
    return a, b, listed


def on_screen(clause: str) -> bool:
    """Beside these words "bản đồ nhỏ" is the picture in the corner."""
    return bool(re.search(r"\b(?:goc|man hinh|hud|corner|screen|waypoints?|chi duong|di toi dau|tren dau|bam m)\b", clause))


@functools.lru_cache(maxsize=512)
def sizes(text: str) -> tuple[Size, ...]:
    """Every size of the wish with what it belongs to, in the order of the words."""
    whole, row, out = same_length(text)[0], bits(text), []
    runs = list(_runs(row))
    everything = [b.bare for b in row]
    for name, first, end in runs:
        if name == "as large as":
            out.append(Size(name, "thing", row[first].start, row[end - 1].end, whole[row[first].start:row[end - 1].end]))
            continue
        a, b, listed = _owner(row, first, end)
        said = [x.bare for x in row[a:first]] + [x.bare for x in row[end:b]]
        own = [w for w in said if w not in CLASSIFIERS and w not in ("keep", "stay", "leave", "made") and not themes.known_word(w, themes.IDLE)]
        clause = " ".join(x.bare for x in row if x.clause == row[first].clause)
        phrase = whole[row[a].start:row[b - 1].end]
        while a < first and row[a].bare in CLASSIFIERS:
            a += 1
            phrase = whole[row[a].start:row[b - 1].end]
        before = row[first - 1].bare if first and row[first - 1].clause == row[first].clause else ""
        turned = next((k for k in range(a, first) if _refuses(row, k)), None)
        if turned is not None and name == "small":
            continue                                                       # "không cần bản đồ nhỏ"
        if turned is not None and _names_the_map(said):
            name, first = "small", turned                                  # "không cần map to": the whole of it, or the rest would refuse the map
            end = b
        lead = next((k for k in range(a - 1, -1, -1) if row[k].bare not in CLASSIFIERS), None)
        if said and said[-1] in ("game", "games") or lead is not None and row[lead].clause == row[first].clause and row[lead].bare in ("on", "tren") and not _names_the_map(said):
            continue                                                       # "game nhỏ" are minigames; "you start on a tiny island" is how it plays
        if (("ban", "do") in zip(said, said[1:]) or "map" in said) and on_screen(clause):
            continue
        if _names_the_map(said):
            about = "map"
        elif before in PEOPLE and not own and before not in ("cho", "co") or said and said[0] in PEOPLE and row[end - 1].bare in ENGLISH:
            continue                                                       # "mấy đứa nhỏ", "my little brother"
        elif SERVER & set(said) and not _holds(own, _grounds()):
            about = "server"
        elif _holds(said, _grounds()) and not _holds(said, _buildings()) and not (listed and (_names_the_map(everything) or _holds(everything[:a], _grounds()))):
            about = "map"
        elif not own and not listed and (first == a or not said or {"it", "one", "lam", "keep", "make", "do", "no", "size", "xay"} & set(said) or b - a == end - first):
            about = "map"                                                  # "..., nhỏ thôi", "keep it small": the whole of it
        elif own or any(w not in CLASSIFIERS for w in said):
            about = "thing"
        else:
            continue
        if about == "map" and any(s.about == "map" for s in out) and not MAP & {x.bare for x in row[a:first] if x.start >= out[-1].end}:
            about = "thing"                                                # "spawn nhỏ trên cây to"
        out.append(Size(name, about, row[first].start, row[end - 1].end, phrase))
    return tuple(out)


def size_of_map(text: str) -> Size | None:
    return next((s for s in sizes(text) if s.about == "map"), None)


def without_size(text: str) -> str:
    """The wish without the size of the map. The look reader and the table of features took "bản đồ nhỏ" for a minimap and "tiny" for nothing they know."""
    whole = same_length(text)[0]
    for s in reversed([s for s in sizes(text) if s.about == "map"]):
        whole = whole[:s.start] + whole[s.end:]
    return tidy(whole) if size_of_map(text) else text


def without_sizes(text: str) -> str:
    """The same without the sizes of things and of the server: they are told by not_counted()."""
    whole = same_length(text)[0]
    for s in reversed(sizes(text)):
        whole = whole[:s.start] + whole[s.end:]
    return tidy(whole) if sizes(text) else text


def tidy(text: str) -> str:
    text = re.sub(r"\s{2,}", " ", text)
    text = re.sub(r"\s+,", ",", text)
    return re.sub(r"(?:,\s*){2,}", ", ", text).strip(" ,")


# ---------------------------------------------------------------- how many quests
NUMBERS = {w: n for n, group in enumerate(("a one single mot", "two hai couple", "three ba", "four bon", "five nam", "six sau", "seven bay", "eight tam", "nine chin", "ten muoi"), 1) for w in group.split()}
_NUMBER = rf"(\d{{1,3}}|{'|'.join(NUMBERS)})"
_QUEST = r"(quests?|missions?|nhiem vu|nv)"
_ONLY = r"(?:(?:only|just|exactly|chi|chi co|duy nhat|dung|co dung|moi|vai) )*"
_KINDS = r"(?:(?:single|of|cai|con|simple|small|little|short|easy|side|main|fun|tiny|duy nhat|nho|de) )*"
_BEFORE_IT = re.compile(rf"\b{_ONLY}{_NUMBER} {_KINDS}{_QUEST}\b(?: (?:duy nhat|max|only|thoi|toi da))*")
_BEHIND_IT = re.compile(rf"\b{_QUEST} (?:(?:thi|la|chi|co|chi co|khoang|duy nhat) )*{_NUMBER}(?: (?:cai|con|thoi|nv|duy nhat|la du|la duoc))+\b")
_EVERY_DAY = re.compile(r"\b(?:daily|every day|per day|a day|each day|moi ngay|hang ngay|moi toi|hang tuan|every week)\b")


def _quest_hit(bare: str):
    if _EVERY_DAY.search(bare):                                            # "mỗi ngày một nhiệm vụ" is no number of quests
        return None
    if hit := _BEFORE_IT.search(bare):
        return hit, hit[1], hit.span(2)
    if hit := _BEHIND_IT.search(bare):
        return hit, hit[2], hit.span(1)
    return None


def quests_wanted(text: str) -> tuple[int, str] | None:
    """(3, "three quests") when the wish says how many."""
    whole, bare = same_length(text)
    found = _quest_hit(bare)
    number = 0 if not found else int(found[1]) if found[1].isdigit() else NUMBERS[found[1]]
    return (number, whole[found[0].start():found[0].end()]) if number else None


# ---------------------------------------------------------------- who plays on a phone
DEVICE = r"(?:dien thoai|dthoai|dtdd|smart ?phones?|phones?|mobiles?|ipads?|iphones?|androids?|tablets?|may tinh bang|mcpe|bedrock|pocket edition)"
_PHONE = re.compile(rf"\b(?:{DEVICE}|xbox|playstation|crossplay|cross play)\b")
_BEFORE_DT = r"(?:choi|bang|tren|dung|xai|qua|co|ca|chung|con|dua|cam|cua|ban|vs|va|lan|bang may|=) ?"
_BEHIND_DT = r" (?:cung|cx|duoc|dc|dk|choi|vao|lan|va|vs|voi|hoac|hay|pc|may|cua|nua|yeu|lag|het|e|em|me|ba)\b"
_USING = r"(?:(?:choi|play|plays|playing|xai|dung|xem|vao) )?(?:(?:duoc|dc|ca|chung|toan) )*(?:(?:tren|bang|qua|on|on a|on an|on their|on the|from|using|=|vs|voi) ?)?"


def _phone_hits(text: str) -> list[tuple[int, int]]:
    whole, bare = same_length(text)
    out = [h.span() for h in _PHONE.finditer(bare)]
    for h in re.finditer(r"\bdt(?:dd)?\b", bare):
        written = whole[h.start():h.end()]
        before, after = re.search(rf"(?:^|[\s,.;=/+])(?:{_BEFORE_DT})$", bare[:h.start()]), re.match(_BEHIND_DT, bare[h.end():])
        if written.lower().startswith("đ") or before or after and written == "dt":      # "DT Craft" is a name
            out.append(h.span())
    out += [h.span() for h in re.finditer(r"\bpe\b", bare)]
    return sorted(out)


def phones(text: str) -> bool:
    """Does the wish speak of phones, tablets or the Bedrock edition? "đt" is điện thoại; "dt" only beside words that go with a phone."""
    return bool(_phone_hits(text))


def without_phones(text: str) -> str:
    """The wish without "chơi bằng dt": who plays is no look, and "bang" is no ice there."""
    whole, bare = same_length(text)
    for start, end in reversed(_phone_hits(text)):
        lead = re.search(rf"(?:\b|(?==)){_USING}$", bare[:start])
        tail = re.match(r"(?: (?:cung|cx|duoc|dc|dk|luon|het))*(?: (?:lan|va|vs|voi|and|hoac|hay|or) (?:pc|may tinh|laptop|computers?|java))?\b", bare[end:])
        a, b = lead.start() if lead else start, end + (tail.end() if tail else 0)
        whole, bare = whole[:a] + whole[b:], bare[:a] + bare[b:]
    return tidy(whole)


# ---------------------------------------------------------------- the wish for the look reader
def look_text(text: str) -> str:
    """What the look reader needs to hear: the wish without its size, without who plays on what, and with "3 nv" as nothing but "nv"."""
    text = without_phones(without_sizes(text))
    whole, bare = same_length(text)
    if found := _quest_hit(bare):
        whole = whole[:found[0].start()] + whole[slice(*found[2])] + whole[found[0].end():]
    return without_circumstances(whole) or text


def without_circumstances(text: str) -> str:
    """The wish without the language of its texts, a computer to play on and an age."""
    whole, bare = same_length(text)
    for start, end in reversed([h.span() for h in re.finditer(r"\b(?:(?:sv|server) )?(?:bang )?(?:toan )?tieng (?:viet|anh)\b|\b(?:choi )?bang (?:may tinh|pc|lap|laptop|java)\b|\b\d{1,2} (?:tuoi|years? old)\b", bare)]):
        whole = whole[:start] + whole[end:]
    return tidy(whole) if len(whole) < len(text) else text


# ---------------------------------------------------------------- what no starter follows
_PLACES = "|".join(sorted(("shops? houses? towers? arenas? npcs? islands? temples? gates? portals? stalls? castles? villages? boss(?:es)? nha thap dao lang cong".split() + ["cua hang", "ngoi nha", "can nha", "dau truong", "hon dao", "ngoi den", "ngoi lang", "quay hang", "lau dai", "con boss"]), key=len, reverse=True))
_COUNTED = re.compile(rf"\b(?:\d{{1,3}}|{'|'.join(w for w in NUMBERS if w not in ('a', 'one', 'single', 'mot', 'couple'))}) (?:cai |con |\w+ )?(?:{_PLACES})\b")


def not_counted(text: str) -> list[tuple[str, bool]]:
    """Numbers and sizes beside a thing that no starter follows: [("tiny castle", False), ("3 shops", True)]; True for a number."""
    whole, bare = same_length(text)
    out = [(s.start, s.phrase, False) for s in sizes(text) if s.about != "map"]
    for hit in _COUNTED.finditer(bare):
        said = whole[hit.start():hit.end()]
        if not re.match(r"0*1\b", hit[0]):
            out.append((hit.start(), said, True))
    return list(dict.fromkeys((said, number) for _, said, number in sorted(out)))


# Words that every sentence may hold and that yet say something about the place. The starters make nothing of them, so nobody may say "every word was used".
# Creatures choose a setting ("khủng long" is the jungle), but none of them stands on the map.
CREATURES = {"khủng_long", "dinosaur", "dinosaurs", "rồng", "dragon", "dragons", "tiên_cá", "nàng_tiên_cá", "mermaid", "mermaids", "robot", "robots", "zombie", "zombies", "vampire", "ma_cà_rồng", "tuần_lộc", "reindeer"}


def creatures(text: str) -> list[str]:
    """The creatures of the wish as they were typed."""
    return list(dict.fromkeys(t.written for t in themes.tokens(text) if not t.refused and (t.meaning in CREATURES or any(themes._said(t.meaning, c) for c in CREATURES))))


MOOD = {"old", "ancient", "cổ", "xưa", "lost", "hidden", "cũ", "cao", "nho"}
OLD_ANYWAY = {"desert", "undead", "royal", "sakura", "vietnam", "xianxia", "viking", "western", "jungle", "pirate"}      # "kiểu trung quốc cổ": the setting itself is old


def only_mood(text: str, setting: str = "") -> list[str]:
    """"ancient", "cổ", "cao": understood, and nothing was done for them."""
    taken = {i for t in themes.tokens(text) for i in range(t.at, t.end)}
    given = themes.words(text)
    marks = themes._refused(given)
    accented = {w.clause for w in given if not w.written.isascii()}
    return list(dict.fromkeys(w.written for i, w in enumerate(given) if w.text in MOOD and not (w.text == "nho" and w.clause not in accented) and not (setting in OLD_ANYWAY and w.text in ("old", "ancient", "cổ", "xưa")) and i not in taken and not marks[i]))
