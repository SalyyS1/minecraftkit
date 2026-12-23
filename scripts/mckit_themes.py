"""What the words of a wish mean: resolve("jungle temple") -> (theme for mckit.json, preset, known).

The theme is what the project stores and every kit receives; the preset only fills the starter files, so nothing here limits a
project later. The settings themselves are in mckit_presets.py.

A wish is read in four steps: words() cuts it into clauses and swaps slang for the full word, tokens() joins words that belong
together, _refused() marks what stands behind "no", "without", "không có", "bỏ", and resolve() gives every remaining word one use.
What no step could use goes to preset["unused"]: the kit never claims a word it did nothing with.
"""
from __future__ import annotations

import functools
import re
import unicodedata
from pathlib import Path
from typing import NamedTuple

from mckit_presets import ARMS, COLOURS, CREATURES, ELSEWHERE, GENRE, HARBOUR, IN_PARTS, KINDS, LAYOUTS_OF, LAYOUTS_ON, MODIFIERS, MOON_SKY, NOT_THE_HOUR, ONE_THING, PLACE_LOOK, PLACES, PRESETS, ROOF_OF, SHOWN, SKY_GUIDE, SUMMER_WORDS, SWORDS

# Words for the kind of place. They work with every setting: "winter castle", "cyberpunk harbour market".
LANDMARK = {"temple": "temple pyramid ziggurat đền đền_cổ", "keep": "castle keep fortress stronghold palace prison jail lâu_đài ngục_tù pháo_đài cung_điện nhà_tù thành_cổ cổ_thành thành_trì", "tower": "tower observatory tháp", "lighthouse": "lighthouse ngọn_hải_đăng hải_đăng", "ruin": "ruin ruins graveyard crypt nghĩa_địa",
            "pagoda": "pagoda dojo chùa ngôi_chùa đền_chùa", "spire": "spire skyscraper reactor", "arena": "arena arenas colosseum coliseum stadium gym đấu_trường khu_pvp map_pvp sân_pvp pvp_arena pvp_map sàn_đấu", "longhouse": "longhouse", "saloon": "saloon", "covered bridge": "covered_bridge chùa_cầu", "volcano": "volcano volcanoes núi_lửa",
            "holiday tree": "holiday_tree christmas_tree xmas_tree cây_thông_noel cây_noel", "asylum": "asylum hospital bệnh_viện", "sky gate": "sky_gate"}
GROUND = {"harbour": "harbour harbor port dock docks marina pier bay cảng bến bến_thuyền bến_đò cảng_biển vịnh longship longships bến_cảng hải_cảng bến_tàu làng_chài chợ_nổi sông_nước miền_tây floating_market fishing_village river sông", "undersea": "atlantis underwater undersea submerged sunken aquarium thủy_cung dưới_biển đáy_biển", "mountain": "mountain mountains hill hills peak alps núi", "cave": "underground cave cavern caves hang mine hầm hầm_mỏ hang_động hang_rồng dragon_cave dragon_lair", "island": "island islands floating sky skyblock sky_block đảo đảo_hoang trên_trời đảo_trời đảo_bay"}
EXTRA = {"market": "market markets bazaar shop shops stall stalls chợ chợ_nổi chợ_đêm night_market street_food floating_market cửa_hàng quầy_hàng", "village": "village town city street làng làng_quê làng_quê_việt_nam nông_thôn phố phố_cổ thị_trấn ngôi_làng", "forest": "forest woods grove garden trees rừng vườn", "quests": "quest quests mission missions nhiệm_vụ nv"}
# How the map is laid out, see map_plan.LAYOUTS.
LAYOUT = {"plaza": "plaza town_square quảng_trường", "street": "street streets long_street lane alley alleys boulevard đường_phố con_đường_dài khu_phố phố phố_cổ ngõ hẻm hẻm_nhỏ con_hẻm", "terraces": "terrace terraces terraced hillside stairs stairway staircase bậc_thang ruộng_bậc_thang sườn_đồi sườn_núi",
          "ring": "ring lake lakeside crater lagoon hồ hồ_nước bờ_hồ miệng_núi_lửa", "harbour": "amphitheatre amphitheater", "canyon": "canyon gorge ravine valley hẻm_núi khe_núi thung_lũng vực",
          "courtyard": "courtyard compound walled cloister sân_trong tứ_hợp_viện tường_thành", "islets": "islets islands archipelago quần_đảo đảo_nhỏ"}
# Things that can be added to every setting, see mckit_places.FEATURES.
THINGS = {"lanterns": "lantern lanterns lantern_town paper_lanterns đèn_lồng lồng_đèn", "floating rocks": "floating_rocks floating_mountains đá_bay núi_bay", "clouds": "cloud clouds mây trên_mây",
          "floating market": "chợ_nổi floating_market", "railway": "railway railways train trains train_station tàu_hỏa xe_lửa đường_ray đường_sắt nhà_ga ga_tàu",
          "rice fields": "rice_field rice_fields rice_paddy ruộng ruộng_lúa đồng_lúa cánh_đồng_lúa lúa", "food stalls": "food_stall food_stalls street_food food_court quán_ăn quán_phở hàng_rong ẩm_thực đồ_ăn bán_đồ_ăn đồ_ăn_đường_phố"}
# Colours by name: (ramp of the kits, dye of blocks). Vietnamese ones count with "màu" or with their accents, because "den" is a temple.
PAINT = {"pink": ("petal", "pink"), "red": ("blood", "red"), "orange": ("autumn", "orange"), "yellow": ("gold", "yellow"), "gold": ("gold", "yellow"), "golden": ("gold", "yellow"), "green": ("leaf", "lime"), "blue": ("royal", "light_blue"), "teal": ("teal", "cyan"), "turquoise": ("teal", "cyan"),
         "purple": ("violet", "purple"), "violet": ("violet", "purple"), "white": ("snow", "white"), "black": ("ink", "black"), "silver": ("silver", "light_gray"), "brown": ("wood", "brown"), "grey": ("steel", "gray"), "gray": ("steel", "gray"),
         "màu_hồng": ("petal", "pink"), "màu_đỏ": ("blood", "red"), "màu_cam": ("autumn", "orange"), "màu_vàng": ("gold", "yellow"), "màu_xanh_lá": ("leaf", "lime"), "màu_xanh_lục": ("leaf", "lime"), "màu_xanh_dương": ("royal", "light_blue"), "màu_xanh_biển": ("royal", "light_blue"), "màu_xanh_lam": ("royal", "light_blue"), "màu_xanh_ngọc": ("teal", "cyan"), "màu_xanh": ("royal", "light_blue"),
         "màu_tím": ("violet", "purple"), "màu_trắng": ("snow", "white"), "màu_đen": ("ink", "black"), "màu_bạc": ("silver", "light_gray"), "màu_nâu": ("wood", "brown"), "màu_xám": ("steel", "gray"), "màu_tối": ("ink", "black"),
         "xanh_lá": ("leaf", "lime"), "xanh_dương": ("royal", "light_blue"), "xanh_ngọc": ("teal", "cyan"), "hồng": ("petal", "pink"), "đỏ": ("blood", "red"), "tím": ("violet", "purple"), "vàng": ("gold", "yellow"), "trắng": ("snow", "white"), "đen": ("ink", "black"), "nâu": ("wood", "brown"), "xám": ("steel", "gray")}
COLOUR_COMES = {"màu", "mau", "tông", "tong", "tone", "gam", "sắc", "sac"}                # after these a colour follows: "tông cam", "tone đen đỏ", "tông màu tím"
# Several words that mean one, as people type them without accents.
PHRASES = {"bang hoi": "bang_hội", "chua mot cot": "chùa", "san bay": "sân_bay", "duong bang": "đường_băng", "may bay": "máy_bay", "bang xep hang": "bảng_xếp_hạng", "bang chien": "bang_hội", "cong bang": "", "may tinh bang": "",  "sinh nhat": "sinh_nhật", "bua tiec": "bữa_tiệc", "chu nhat": "", "kieu nhat": "japan", "phong cach nhat": "japan",      # a guild is no ice, a birthday not Japan, a party no hammer
           "hang ngay": "", "moi toi": "", "moi dem": "", "hang toi": "", "hang dem": "", "toi nay": "", "toi mai": "", "toi qua": "", "dem nay": "", "dem qua": "", "every night": "", "do ruc": "màu_đỏ", "ruc ro": "", "trang tri": "", "di bo": "", "xung quanh": "", "binh thuong": "", "nhin chan": "", "co hon": "", "xay ho": "", "rong bang": "winter", "canh thien than": "wings", "canh cho": "wings", "cam sung": "súng",
           "chu tren man hinh": "title", "chu chay chay": "title", "duoi long dat": "underground", "long dat": "underground", "ngon hai dang": "lighthouse", "bang tuyet": "winter", "thanh pho": "city", "tren troi": "floating", "bay lo lung": "floating",
           "duoi bien": "underwater", "duoi day bien": "underwater", "duoi nuoc": "underwater", "long bien": "underwater", "under the sea": "underwater", "under water": "underwater", "under sea": "underwater", "sci fi": "scifi", **{f"{since} {season}": "" for since in ("since", "last", "this", "next") for season in ("spring", "summer", "autumn", "fall", "winter", "night", "christmas")}, "thanh pho bay": "floating", "dao bay": "floating", "dao troi": "floating", "duong dai": "street", "con duong dai": "street", "lang bay": "floating", "lau dai bay": "floating", "ngoi den": "đền", "ban do": "", "the gioi": "", "man hinh": "", "y chang": "", "bao nhieu": "", "chi phi": "", "khong lo": "", "vien tay": "western"}
# Words that say nothing about the look.
IDLE = set("""bấm nút team open o a an and the of in on with for to from by at or my me our your i it is that this im id u ur r us we they he she his her their them its these those here there where when who what which how why if as be been being am are was were has have had having
make made making build built building buildings create give gives put puts add added adding want wants wanted wish would like love need needs let lets help get gets got go goes going see sees show join joins joined come comes enter do does did done use used using can could should will may might must
new nice cool good better best great big small little pretty cute beautiful awesome epic amazing amazin sick fancy simple super quality very really old ancient lost hidden fun full whole complete entire setup set ready own custom special unique different other another every any some one two three all everything everyone everybody someone something anything
server spawn lobby hub map maps world minecraft theme themes themed style styles styled kind sort type look looks looking feel feels feeling vibe vibes mood atmosphere place places spot area zone section corner center centre middle side front back entrance house houses home people friends players player kids thing things stuff lots lot many more much most few bit kinda sorta so also too even still just only both than then now today already again please pls plz thx thanks thank gimme lol btw tho ok okay hey hello hi asap but you up down off ive thats hes shes once fine basically ai code coding tạo sang bầu trời mode
inside outside around under above near between into onto about over behind along next across through while because cause since play playing walk walking run running stand standing filled surrounded covered same match matching fit fits fitting called name named default normal usual enough maybe
và với cho của trong ngoài ven bờ ở trên dưới gần bên cạnh quanh giữa giua trước trước sau đầu đầu cuối cuối góc goc chỗ nơi khắp ra vào vô vo lên len xuống xuong qua về ve đến den-day tới từ tu-day một mot hai ba bốn vài mấy may-cai các cac những nhung mọi moi cả ca hết het nhiều nhieu ít it hơn hon thêm them nữa nua luôn luon cũng cung cx lại lai còn con vẫn van
cái cai con cây cay ngôi ngoi căn can tòa toà toa nhà nha dãy day chiếc chiec bộ tấm đứa dua thằng thang kiểu kieu loại loai dạng dang hình hinh kiến kien trúc truc bối boi cảnh canh-nen khu phong phong_cach cách cach chủ chu đề de theme nền nen màu mau giống giong hệt het tựa như nhu theo thuần
có co là la làm lam được duoc dc đc bị bi để de thì thi mà ma-thi rồi roi đang đã sẽ sắp mới moi vừa vua nên nen phải phai cần muốn muon thích thich xin lấy lay đặt dat xây xay dựng dung giúp giup giùm gium dùm dum hộ sửa sua đổi doi chỉnh chinh nâng nang cấp cap thay nhìn nhin trông trong thấy thay nghĩ biết biet nói noi gọi goi đi di chơi choi
mình minh tôi toi tao tui bạn ban em anh chị chi bác bac chú cô cậu tớ mn ae mng mik mk e t m người nguoi ng gia đình lớp bè be đám dam
máy may chủ sv sever svr server nhỏ nho to lớn lon bự đẹp dep cổ co xưa xua cũ cu xịn xin xỉn ngầu ngau xinh dễ de thương thuong chất lung linh huyền huyen ảo ao vui vẻ ve hay siêu sieu cực cuc quá qua rất rat lắm lam thật that thiệt khá hơi hoi xíu xiu chút chut tí ti đủ du riêng rieng toàn toan hoàn từng cùng nhau dài-dang ổn đỉnh mượt sẵn san
ạ à ơi oi nha nhá nhé nhe nhỉ nhi hả ha nè ne ấy ay này nay kia đó do đây day vậy vay thế the sao gì gi đâu dau nào nao thôi thoi khi lúc luc giờ gio hôm hom nay mai bây khoảng khoang tầm tam chừng vì vi nếu neu hoặc hoac k ko r h j z v bt nma oke okie lên phù hợp hop đúng dung phần phan thứ thu-tu đồ do-dac dự du-an án nó tên ten mở mo chỉ hiện hien tại tai đc ngay sẽ khác khac xóa xoá sảnh va da cao ngày chờ đầy treo lần vụ nhất nhat""".split())
NIGHT_SKY = "#131B31"
MISTAKEN = {"cat", "thu", "hang", "co", "dong", "port", "nam", "ham", "song", "may", "hue", "mua", "bao", "dem", "ban", "chu", "quat", "canh", "giao", "do", "den", "ngo", "vang", "bac", "tim", "hong", "nhac", "mob", "sac", "tong", "gam", "luc", "chat", "san", "lung", "nhat", "toi", "trang", "dua"}                 # without accents these mean something else in English or in Vietnamese


SLANG = {"w": "with", **dict.fromkeys(("ko", "k", "kh", "hông", "hok", "hem", "khum", "kg", "hổng"), "không"), **dict.fromkeys(("dc", "đc"), "được"), **dict.fromkeys(("vs", "zới", "dới"), "với"), **dict.fromkeys(("dont", "doesnt", "didnt", "isnt", "shouldnt", "cannot"), "not"), "wo": "without", "nite": "night", "xmass": "xmas"}
# Words that turn the wish round, longest first; what follows them is not wanted.
REFUSE = sorted((tuple(w.split()) for w in ("no", "not", "without", "never", "except", "minus", "excluding", "not want", "not need", "not like", "do not", "does not", "did not", "is not", "instead of", "rather than", "get rid of", "remove", "avoid", "skip",
                "không", "không có", "không cần", "không muốn", "không thích", "không phải", "không phải là", "không dùng", "không xài", "không được có", "không được", "không cho", "không làm", "không nên", "không nên có", "không còn", "đừng", "đừng có", "đừng cho", "đừng làm", "đừng để", "chẳng", "chả", "chẳng cần", "khỏi", "khỏi cần", "bỏ", "bỏ đi", "bỏ hết", "bỏ cái", "trừ", "ngoại trừ", "loại bỏ", "xóa", "xoá", "miễn là đừng")), key=len, reverse=True)
NOT_REFUSING = {("not", w) for w in ("only", "just", "sure", "bad", "much", "know", "care", "matter", "work", "drop", "code")} | {("no", w) for w in ("more", "less", "problem", "matter", "idea", "worries")} | {("không", w) for w in ("chỉ", "những", "gian", "khí", "sao", "biết", "lồ", "quân", "trung", "gì")} | {("bỏ", w) for w in ("hoang", "vô", "vào", "ra", "tiền", "thêm")} | {("đừng", "lo"), ("trừ", "ma"), ("khỏi", "lo")}
PLAIN_REFUSE = {"khong": "không", "khoi can": "khỏi cần", "dung co": "đừng có", "dung cho": "đừng cho", "dung lam": "đừng làm", "bo di": "bỏ đi", "bo het": "bỏ hết", "bo cai": "bỏ cái", "ngoai tru": "ngoại trừ"}     # "bo" and "dung" alone mean too much without accents
STOPS = set("but just only with having instead please pls plz because cause since so then want need make build add like where when nhưng nhung mà ma chỉ chi thay thêm them muốn muon cần can để de có co với voi nha nhé nhe thôi thoi vì vi nên nen còn con làm lam cho xin".split())
JOINS = {"and", "or", "nor", "hoặc", "hoac", "hay", "và", "va", "cũng", "lẫn"}
TALK = set("ạ à a vậy vay mn ae mng ta nhỉ nhi hả ha nè ne em e anh bác bạn ban mình minh mọi người nguoi bro shop b ad admin nhé nha thế the".split())
ONLY_WITH_ACCENTS = {"hom qua", "toi da", "mau toi"}                              # typed so they mean "yesterday", "I have" and "my colour" far more often
TONES = "\u0300\u0301\u0303\u0309\u0323"


class Word(NamedTuple):
    written: str          # as the person typed it
    text: str             # slang replaced
    clause: int           # commas, stops and new lines begin the next one


def words(text: str) -> list[Word]:
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"(?<=\w)['\u2019\u02bc](?=\w)", "", text)                         # don't, king's
    text = re.sub(r"\bw/o\b", "without", re.sub(r"\bw/(?!o\b)", "with ", text, flags=re.I), flags=re.I)
    text = re.sub(r"\b(giết|giet|kill|diệt|diet)\s+\d+\s+(con\s+)?\w+", " ", text, flags=re.I)        # "kill 20 zombies" is a task, not a setting
    out, clause = [], 0
    for found in re.finditer(r"\w+(?:-\w+)*|[,.;:!?()\[\]\n/|+&]", text):
        written = found.group()
        if not re.match(r"\w", written):
            clause += 1
            continue
        whole = written.lower()
        for part in [whole] if "-" not in whole or whole in _vocabulary() else whole.split("-"):
            out.append(Word(written if part == whole else part, SLANG.get(part, part), clause))
    return out


def plain(word: str) -> str:
    """Without accents: people type "den rung ram" for "đền rừng rậm"."""
    return "".join(c for c in unicodedata.normalize("NFD", word.replace("đ", "d")) if not unicodedata.combining(c))


@functools.lru_cache(maxsize=None)
def _spoken(word: str) -> str:
    """The same key for "thủy" and "thuỷ", "hòa" and "hoà": the tone mark counts, its place does not."""
    letters = unicodedata.normalize("NFD", word)
    return "".join(c for c in letters if c not in TONES) + "".join(c for c in letters if c in TONES)


def known_word(word: str, group) -> bool:
    if len(word) > 4 and word.endswith("s") and word[:-1] in group:            # ghosts, castles
        return True
    if word in group:
        return True
    if not word.isascii():
        return any(_spoken(g) == _spoken(word) for g in group if not g.isascii())
    return len(word) > 2 and word not in MISTAKEN and any(plain(g) == word for g in group if not g.isascii())


PLAIN_PAINT = {plain(w.removeprefix("màu_")): w for w in PAINT if w.startswith("màu_") and w.count("_") == 1 and w != "màu_tối"}


def _said(word: str, meant: str) -> bool:
    return word == meant or (plain(meant) == word if word.isascii() else _spoken(word) == _spoken(meant))


@functools.lru_cache(maxsize=None)
def _vocabulary() -> frozenset:
    """Every word that has a meaning somewhere in the tables."""
    tables = (LANDMARK, GROUND, EXTRA, THINGS, LAYOUT, PLACES, MODIFIERS, IN_PARTS, ARMS, KINDS, NOT_THE_HOUR, {k: v[0] for k, v in ELSEWHERE.items()})
    return frozenset(w for group in (*(p["words"] for p in PRESETS.values()), *(t.split() for table in tables for t in table.values()), PAINT, PRESETS) for w in group)


@functools.lru_cache(maxsize=None)
def _together() -> tuple:
    """Words that belong together, longest first: "hoàng gia" is a palace, "bỏ hoang" is not."""
    return tuple((w, tuple(w.split("_"))) for w in sorted((w for w in _vocabulary() if "_" in w), key=lambda w: (-w.count("_"), w)))


def _phrase(given: list[str], parts: tuple) -> bool:
    """All words as meant; in phrases one accent may be wrong: "lâu đai", "sà mạc"."""
    if len(given) != len(parts):
        return False
    right = [_said(g, p) for g, p in zip(given, parts)]
    if all(right):
        return " ".join(given) not in ONLY_WITH_ACCENTS
    return sum(right) == len(right) - 1 > 0 and any(not g.isascii() and plain(g) == plain(p) and len(g) > 1 and not _a_word(g) for g, p, ok in zip(given, parts, right) if not ok)


@functools.lru_cache(maxsize=4096)
def _a_word(word: str) -> bool:
    """Spelled right already, so no typing mistake: "hang rồng" is not "hàng rong", "đèn cổ" is not "đền cổ"."""
    return word == "đèn" or word in IDLE or word in _vocabulary()


# Words that are one letter away from a word of the tables and mean something else.
RIGHT_AS_THEY_ARE = set("story stories template temples string strings winner writer power powers flower crypto cattle private marker posts hills heaven heavens spaces parts stages caves sharks shark clown crown grown medal metal later water waters village villager villagers kings kinds candle candles handy sandy sands bands beast beach peach north forth fruit lamps camps pearl plant plants planet planets state station stations statue statues temper tempest forges forged change orange range moved street straight shrimp shrink castles marine marines spirit spirits scared sacred magnet magma music mystic garlic ranger danger hangar hunger".split())


def _near(a: str, b: str) -> int:
    """How many letters are wrong, missing, too many or swapped."""
    rows = [list(range(len(b) + 1))]
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            best = min(rows[-1][j] + 1, row[-1] + 1, rows[-1][j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and y == a[i - 2]:
                best = min(best, rows[-2][j - 2] + 1)
            row.append(best)
        rows.append(row)
    return rows[-1][-1]


@functools.lru_cache(maxsize=4096)
def _meant(word: str) -> str | None:
    """The English word somebody mistyped ("jungel", "medival"), only when one alone comes close."""
    if len(word) < 5 or not word.isascii() or not word.isalpha() or word in RIGHT_AS_THEY_ARE:
        return None
    most = 2 if len(word) > 8 else 1
    close = {}
    for known in _vocabulary():
        if "_" not in known and known.isascii() and len(known) > 4 and known[0] == word[0] and abs(len(known) - len(word)) <= most:
            wrong = _near(word, known)
            if wrong <= most and (len(word) > 5 or sorted(word) == sorted(known) or known.startswith(word)):
                close.setdefault(wrong, []).append(known)
    best = close.get(min(close, default=0), [])
    stems = {w.rstrip("s") for w in best}
    return min(best, key=len) if len(stems) == 1 else None


def _vietnamese(given: list[Word]) -> bool:
    if any(re.search("[ăâđêôơưàáảãạèéẻẽẹìíỉĩịòóỏõọùúủũụỳýỷỹỵ]", unicodedata.normalize("NFC", w.written.lower())) or plain(w.written.lower()) != w.written.lower() for w in given):
        return True
    return len({w.text for w in given} & {"thi", "ra", "luc", "cho", "co", "minh", "sv", "cai", "lam", "nha", "la", "nhu", "kieu", "voi", "dep", "duoc", "được", "không", "khong", "di", "nua", "xiu", "sao", "mot", "cua", "lai", "sua", "gi", "nay", "vao", "nhin", "vs", "dc", "cx", "nhau", "xay", "vui", "tren", "troi", "duoi", "muon", "toi", "gioi", "phim", "quanh", "nguoi", "choi", "mau", "rong", "nui", "trong", "ngoi", "bien"}) > 1


def _refused(given: list[Word]) -> list[bool]:
    """Which words stand behind a word like "no": [..., True, True, ...]. The refusing words themselves are marked too."""
    marks, i, vietnamese = [0] * len(given), 0, _vietnamese(given)
    same = lambda k: range(k, next((n for n in range(k, len(given)) if given[n].clause != given[k].clause), len(given)))
    while i < len(given):
        here = [given[n].text for n in same(i)]
        for size in (2, 1):                                                    # "khong co", "dung co mau me"
            full = PLAIN_REFUSE.get(" ".join(here[:size]))
            if full and len(here) >= size:
                here[:size] = full.split()
        size = next((len(r) for r in REFUSE if tuple(here[:len(r)]) == r), 0)
        if here[0] == "no" and (vietnamese or i and given[i - 1].text == "theres"):      # "cho no dep" is "cho nó đẹp"; "there's no menu" is a complaint
            size = 0
        if not size and here[:2] == ["not", "want"]:
            size = 2
        rest = here[size:]
        if size and rest and rest[0] in STARTS:                                # "trắng xóa không có nhà": the second one refuses
            size, rest = 0, here
        asks = here[0] == "không" and (all(w in TALK for w in rest) or size == 1 and rest[0] in TALK or i and given[i - 1].text in ("được", "duoc", "hay", "chưa", "có_thể"))      # "làm được không ạ" is a question
        idiom = len(here) > 1 and (tuple(here[:2]) in NOT_REFUSING or here[0] == "không" and plain(here[1]) in ("lo", "gian", "khi", "biet", "chi", "nhung", "sao"))
        if not size or not rest or asks or idiom:
            marks[i] = marks[i] or int(bool(size) and here[0] != "bỏ" or here[0] == "không" or here[0] == "no")      # "bỏ hoang" is one word
            if idiom and here[0] == "không" and plain(here[1]) in ("lo", "gian", "khi", "sao"):      # "không gian" is space, "không khí" is mood
                if i and plain(given[i - 1].text) in ("tram", "tau"):             # "trạm không gian" is a space station
                    marks[i] = 0
                    i += 2
                    continue
                marks[i + 1] = 1
            i += 1
            continue
        n, content, stop = i + size, 0, i + len(here)
        while n < stop:
            word = given[n].text
            following = next((given[k].text for k in range(n + 1, stop)), "")
            if word in JOINS and content:
                if not following or known_word(following, IDLE) or following in STOPS:
                    break
            elif content and (word in STOPS or word in IDLE and word not in MODIFIED or word in STARTS):
                break
            elif word not in IDLE:
                content += 1
            elif word in ("but", "nhưng", "with", "với"):
                break
            n += 1
        for k in range(i, i + size):
            marks[k] = 1
        for k in range(i + size, n):
            marks[k] = 2
        i = n
    return marks


STARTS = {r[0] for r in REFUSE}                                                  # "no ships no village"
MODIFIED = {"house", "houses", "nhà", "nha", "cây", "cay", "cảnh"}                 # "no village houses": these end a phrase, they do not stop it


class Token(NamedTuple):
    written: str
    meaning: str
    refused: bool
    at: int               # number of the first word
    end: int
    clause: int


ICE_BEHIND = set("tuyet gia lanh vinh nho be to lon dep mau co voi va cho o tren ma nha nhe thoi di kieu nay an vui xinh trang xanh trong giua cung nhung choi la minh em day duoc va".split())
NO_ICE_BEFORE = set("cong ngang thang can to lon choi lam xay dung lap may cao nhieu bang chung khong ve noi viet cai cac mot 1 tren".split())

ICE_PLACES = set("dai dao nui ho hang dong rung thanh quoc gioi song lang den thap dien vung xu cung dat".split())      # "lâu đài băng trời tối"
MADE_OF = set("go da gach dat vang kinh la tay may nua khoi sat thep bac tre rom giay".split())


def _is_ice(given: list[Word], i: int) -> bool:
    """"bang" without accents: băng is ice in "đảo băng nhỏ"; bằng is by, of or as in "chơi bằng đt", "bằng gỗ"; bảng is a list, bang a guild."""
    near = lambda k: plain(given[k].text) if 0 <= k < len(given) and given[k].clause == given[i].clause else ""
    before, after = near(i - 1), near(i + 1)
    return after in ("tuyet", "gia", "lanh", "vinh") or before in ICE_PLACES and after not in MADE_OF or bool(before) and before not in NO_ICE_BEFORE and (not after or after in ICE_BEHIND)


def tokens(text: str) -> list[Token]:
    """Phrases become one word, words without a meaning for the look are left out."""
    given = words(text)
    marks, texts, out, i, colour = _refused(given), [w.text for w in given], [], 0, False
    raw = [w.written.lower() for w in given]
    flies = _vietnamese(given)                                               # "bay" is to fly there, not water between two capes

    def put(size: int, meaning: str) -> None:
        out.append(Token(" ".join(w.written for w in given[i:i + size]), meaning, marks[i] == 2, i, i + size, given[i].clause))

    while i < len(given):
        if marks[i] == 1 or flies and raw[i] == "bay" and not (i and texts[i - 1] in ("đảo", "island", "long")):
            i, colour = i + 1, False
            continue
        if raw[i] == "bằng" or raw[i] == "bang" and not _is_ice(given, i) and not any(p in PHRASES for size in (4, 3, 2) for p in [" ".join(plain(w.text) for w in given[i:i + size])]):
            i, colour = i + 1, False
            continue
        room = next((n for n in range(i, len(given)) if given[n].clause != given[i].clause or marks[n] != marks[i]), len(given)) - i
        intro = texts[i] in COLOUR_COMES
        fits = [w for w, parts in _together() if len(parts) <= room and _phrase(texts[i:i + len(parts)], parts)]
        meant = max(fits, key=lambda w: (w.count("_"), all(map(_said, texts[i:], w.split("_")))), default=None)      # the longest, and of two the one without a mistake
        if meant:
            put(meant.count("_") + 1, meant)
            colour, i = meant in PAINT, i + meant.count("_") + 1
            continue
        for size in (4, 3, 2):
            meant = PHRASES.get(" ".join(map(plain, texts[i:i + size]))) if size <= room else None
            if meant is not None:
                if meant:
                    put(size, meant)
                i, colour = i + size, False
                break
        else:
            shade = f"màu_{texts[i]}" if f"màu_{texts[i]}" in PAINT else PLAIN_PAINT.get(texts[i])
            if intro:
                colour = True                                                 # what follows is a colour: "tông cam", "tone den do"
            elif colour and shade:
                put(1, shade)
            elif texts[i] == "cam" and out and out[-1].meaning in PAINT and out[-1].end == i:
                put(1, "màu_cam")
            else:
                near = None if known_word(texts[i], IDLE) or known_word(texts[i], _vocabulary()) or raw[i] in SLANG else _meant(texts[i])
                colour = (near or texts[i]) in PAINT
                if near or known_word(texts[i], _vocabulary()) and texts[i] not in IDLE or not known_word(texts[i], IDLE) and not texts[i].isdigit():
                    put(1, near or texts[i])
            i += 1
    return out


def find(meaning: str, table: dict[str, str]) -> str | None:
    return next((name for name, group in table.items() if meaning == name or known_word(meaning, group.split())), None)


FAINT = {"city", "kingdom", "vương_quốc", "lantern", "lanterns", "flower", "flowers", "chợ_đêm", "night_market", "street_food", "phố_cổ", "đèn_lồng", "lồng_đèn", "paper_lanterns"}      # they suit many settings


def _weight(word: str, name: str) -> float:
    """How much a word says about a setting: cyberpunk > sài gòn > jungle > snow > castle."""
    preset = PRESETS[name]
    if known_word(word, PLACES.get(name, "").split()):
        return 2.4
    if not (word == name or known_word(word, preset["words"])):
        return 0
    if name == "neutral":
        return .1
    if word in ("rồng", "dragon", "dragons"):                                # "lâu đài tuyết có rồng" is a snow castle with a dragon
        return .55
    if word in GENRE or any(_said(word, g) for g in GENRE):
        return 3
    if find(word, MODIFIERS):
        return .6
    if any(find(word, t) for t in (LANDMARK, GROUND, EXTRA, LAYOUT, THINGS)) or word in FAINT:       # "castle" says less about the setting than "ice" does
        return .5
    return 1.25 if "_" in word else 1


def pick(text: str) -> tuple[str, bool]:
    """(preset name, known). The setting with the heaviest words wins, the first word breaks a tie."""
    if text.lower().strip() in PRESETS:
        return text.lower().strip(), True
    said = tokens(text)
    wanted, refused = [t.meaning for t in said if not t.refused], {t.meaning for t in said if t.refused}
    score = {n: (0 if n in refused or any(_weight(w, n) >= 2.4 for w in refused) else round(sum(_weight(w, n) for w in wanted), 2), -min((i for i, w in enumerate(wanted) if _weight(w, n)), default=99)) for n in PRESETS}
    best = max(score, key=lambda n: score[n])
    return (best, True) if score[best][0] else ("neutral", False)


def menu() -> str:
    """The settings and places in a few lines, for an assistant that chooses them itself."""
    rows = [f"  {name:10} {p['title'][0]}: {p['land']['landmark']}" + "".join(f", {x}" for k in ("ground", "things") for x in p["land"][k]) for name, p in (*PRESETS.items(), ("harbour", HARBOUR))]
    return "\n".join([*rows, f"  plus       {', '.join(x.replace(' ', '_') for x in dict.fromkeys([*LANDMARK, *GROUND, *EXTRA, *THINGS]))}; layouts: {', '.join(LAYOUT)}; colours: {', '.join(w for w in PAINT if w.isascii())}"])


def of_project(theme: dict) -> dict:
    """The preset of a finished project, also when the assistant chose it with --as."""
    from mckit_wish import look_text                                       # it needs this module itself
    words = theme.get("as") or look_text(theme.get("name", ""))
    preset = resolve(words)[1]
    old = theme.get("base") == "pirate" and preset["name"] == "summer"       # until version 14 every harbour was one of pirates; such a project stays what it is
    return resolve(words, setting="pirate")[1] if old else preset


WATER = set("water nước nuoc sông river rivers lake lakes hồ biển sea ocean harbour harbor cảng".split())
WET = {"river": ("harbour", "ring", "canyon"), "water": ("harbour", "ring", "canyon", "terraces", "courtyard", "village")}      # layouts of map_plan with that in them


def _guide(name: str) -> str:
    return f" (see {name})" if name and (Path(__file__).resolve().parents[1] / name).is_file() else ""


def guides_for(text: str) -> list[dict[str, str]]:
    """[{"about": "minimap", "guide": "references/..."}] for what the words ask and a guide of the installed kit covers."""
    found = {}
    for t in tokens(text):
        about = find(t.meaning, {k: v[0] for k, v in ELSEWHERE.items()})
        guide = ELSEWHERE[about][1] if about else SKY_GUIDE if find(t.meaning, MODIFIERS) else ""
        if not t.refused and _guide(guide):
            found.setdefault(about or "sky and weather", guide)
    return [{"about": about, "guide": guide} for about, guide in found.items()]


def _leave_out(land: dict, words: list[str], name: str) -> None:
    """Take away what the setting would bring by itself although the wish refuses it."""
    for word in words:
        landmark, ground, extra, thing = (find(word, t) for t in (LANDMARK, GROUND, EXTRA, THINGS))
        if landmark == land["landmark"]:
            land["landmark"] = "tower" if landmark == "tree" or name in ("holiday", "winter") else "tree"
        land["extra"] = [x for x in land["extra"] if x != extra]
        land["things"] = [x for x in land["things"] if x != thing]
        land["usual"] = [x for x in land["usual"] if x != ground]
        if word in WATER or ground == "harbour":
            land["usual"] = [x for x in land["usual"] if x != "harbour"]
            land["dry"] = "river" if ground == "harbour" and word not in ("nước", "water") else "water"


def _phrases(said: list[Token], text: str) -> list[str]:
    """Unknown words that stood side by side stay one phrase: "bập bênh", not "bập", "bênh". English nouns are clear alone."""
    given, out, last = words(text), [], None
    joins = _vietnamese(given)
    for t in said:
        between = [w.text for w in given[last.end:t.at]] if last else []
        if last and joins and t.clause == last.clause and (not between or len(between) == 1 and between[0] in IDLE and between[0] not in STOPS | JOINS):
            out[-1] += "".join(f" {w.written}" for w in given[last.end:t.end])
        else:
            out.append(t.written)
        last = t
    return out


LISTED = {"có", "co", "với", "voi", "with", "has", "have", "having", "including", "gồm"}
ENDS = set("please pls plz but just only thanks nha nhé nhe nhưng thôi đi ạ".split())


def _not_wanted(text: str, said: list[Token]) -> list[str]:
    """What the wish refuses, in its own words."""
    given = words(text)
    marks, out, i = _refused(given), [], 0
    while i < len(given):
        if marks[i] != 2:
            i += 1
            continue
        end = next((n for n in range(i, len(given)) if marks[n] != 2), len(given))
        inside = [t for t in said if t.refused and i <= t.at < end]
        if inside and any(t.meaning in _vocabulary() for t in inside):
            first, last = inside[0].at, inside[-1].end
        else:                                                                  # nothing the kit knows: the whole sentence says it best
            first, last = i, next((n for n in range(i, len(given)) if given[n].clause != given[i].clause or marks[n] == 1 or given[n].text in ENDS), len(given))
        out.append(" ".join(w.written for w in given[first:last]))
        i = max(end, last)
    return list(dict.fromkeys(out))


def _is_harbour(name: str, meanings: set[str]) -> bool:
    """A harbour, and neither a beach holiday nor pirates: it has clothes of its own."""
    ships = "ship con_tàu tàu_buồm thuyền_buồm".split()
    return name == "summer" and any(find(m, {"x": GROUND["harbour"]}) or known_word(m, ships) for m in meanings) and not any(known_word(m, SUMMER_WORDS.split()) or m == "summer" for m in meanings)


def resolve(text: str = "", style: str | None = None, palette: list[str] | None = None, setting: str | None = None) -> tuple[dict, dict, bool]:
    """(theme block for mckit.json, preset, known). What became of the words: preset["heard"], preset["unused"] (nothing was done for
    them), preset["refused"] (not wanted), preset["mood"] (night, rain ...) and preset["kinds"] (survival, PvP ...)."""
    name, known = (setting, True) if setting else pick(text or "neutral")
    said = tokens(text)
    wanted = [t for t in said if not t.refused]
    meanings = {t.meaning for t in wanted}
    called = "harbour" if not setting and _is_harbour(name, meanings) else name
    preset = {**(HARBOUR if called == "harbour" else PRESETS[name]), "name": name}
    land = {**preset["land"], "ground": [], "extra": list(preset["land"]["extra"]), "things": list(preset["land"]["things"]), "usual": list(preset["land"]["ground"])}
    paints, mood, kinds, nights, moons = [], [], [], [], []
    heard, unused, elsewhere = {}, [], {}
    look = {}
    for t in wanted:                                                           # a real place has a shape of its own, unless the wish says another
        if _weight(t.meaning, name) == 2.4 or name == "vietnam":
            for keys, change in PLACE_LOOK:
                if known_word(t.meaning, keys.split()):
                    look = {**change, **look}
    if "things" in look:
        land["things"] += [x for x in look["things"] if x not in land["things"]]
    land.update({k: look[k] for k in ("landmark", "tree") if k in look})
    land["usual"] = list(look.get("ground", land["usual"]))
    _leave_out(land, [t.meaning for t in said if t.refused], name)
    refused = _not_wanted(text, said)
    for row in refused:                                                        # what the kit cannot keep out by itself is said as well
        inside = [t.meaning for t in said if t.refused and t.written in row]
        sure = any(m in WATER or any(known_word(m, p["words"]) for n, p in PRESETS.items() if n != name) and m not in ("flower", "flowers", "hoa", "ship", "ships") or m in PRESETS or m in PAINT or find(m, MODIFIERS) or any(find(m, table) for table in (LANDMARK, GROUND, EXTRA, THINGS, LAYOUT, KINDS)) or find(m, {k: v[0] for k, v in ELSEWHERE.items()}) for m in inside)
        heard.setdefault("you do not want" if sure else "you do not want, so look for it in the pictures", []).append(row)

    def hear(what: str, t: Token) -> bool:
        heard.setdefault(what, []).append(t.written)
        return True

    has_kill_effect = any(find(m, {"x": ELSEWHERE["kill effect"][0]}) for m in meanings)
    for t in wanted:
        word, used = t.meaning, False
        if word == name or known_word(word, PRESETS[name]["words"] if called != name else preset["words"]) and not find(word, MODIFIERS) and not (name == "neutral" and find(word, KINDS)) or known_word(word, PLACES.get(name, "").split()):
            used = hear(f"{called} setting", t)
        landmark, ground, extra, thing, layout = (find(word, table) for table in (LANDMARK, GROUND, EXTRA, THINGS, LAYOUT))
        if word == "pvp" and not has_kill_effect and name == "neutral":        # "pvp" alone is a place to fight; beside a setting it is only the kind of server
            landmark = "arena"
        if ground and set(land["ground"]) - {"island", ground} and {ground, *land["ground"]} & {"cave", "undersea"}:       # one cave or open land, not both
            unused.append(t)
            continue
        paint, weather = PAINT.get(word), find(word, MODIFIERS)
        if word == "cây_thông" and name == "holiday":
            used = hear("landmark holiday tree", t)
        if paint:
            paints.append(paint)
            used = hear("colours", t)
        if thing == "railway" and {"cave", "undersea"} & {find(m, GROUND) for m in meanings}:      # no room for rails in there
            thing = None
        if thing:
            land["things"] += [thing] * (thing not in land["things"])
            used = hear(f"{thing} on the map", t)
        if layout and land.get("layout") in (None, layout):
            land["layout"] = layout
            used = hear(f"layout {layout}", t)
        if landmark and land.get("asked") in (None, landmark):
            land["landmark"] = land["asked"] = landmark
            used = hear(f"landmark {landmark}", t)
        if ground:
            land["ground"] += [ground] * (ground not in land["ground"])
            used = hear(f"{ground} as the ground", t)
        if extra:
            land["extra"] += [extra] * (extra not in land["extra"])
            used = hear("quests" if extra == "quests" else f"{extra} on the map", t)
        if weather == "snow":
            if name in ("winter", "holiday") or land["top"] in ("grass_block", "podzol", "coarse_dirt", "snow_block"):
                used = hear("winter setting" if name == "winter" else "snow on the ground", t)
                land.update(top="snow_block", biome="snowy_plains", tree={"palm": "fir", "cherry": "cherry"}.get(land["tree"], land["tree"]))
        elif weather in ("moon", "fine sky"):                                  # a moon stands in a night; "trời đẹp" alone may be a day
            moons.append(t)
            if weather == "moon":
                mood.append("night")
                nights.append(t)
            if known_word(word, preset["words"]):                                # "trung thu" names the setting as well
                hear(f"{name} setting", t)
            continue
        elif weather:
            mood.append(weather)
            if weather == "night":
                nights.append(t)
                continue
            elsewhere[t.written] = SKY_GUIDE
            continue
        if word in ("chợ_đêm", "night_market", "night_city"):
            mood.append("night")
        if kind := find(word, KINDS):
            kinds.append(kind)
            used = used and not known_word(word, PRESETS["neutral"]["words"]) or hear(f"{kind} as the kind of server" + (", which adds nothing to the starter yet" if kind != "survival" else ""), t)
        if part := find(word, IN_PARTS):
            used = hear(part, t)
        if arm := find(word, ARMS):
            has = [a[1] for a in preset["arms"]]
            if arm in has or arm == "sword" and set(SWORDS) & set(has):
                used = hear("two weapons in the part pack", t)
            elif not used:
                elsewhere[t.written] = f"references/{'weapons-in-hand-and-crates' if arm in ('pistol', 'crossbow') else 'resource-and-data-packs'}.md"
                continue
        if not used and (other := find(word, {k: v[0] for k, v in ELSEWHERE.items()})):
            elsewhere[t.written] = ELSEWHERE[other][1]
            continue
        if not used and not (word in ("fantasy", "adventure") or word in IDLE):
            unused.append(t)
    if not land["ground"]:
        land["ground"] = ["undersea"] if name == "undersea" else land["usual"]
    suits = {"harbour": ("harbour", "ring"), "undersea": ("plaza", "ring")}       # a bay and a dome have a shape of their own
    if land.get("layout") and any(g in suits and land["layout"] not in suits[g] for g in land["ground"]):
        gone = heard.pop(f"layout {land['layout']}")
        unused += [t for t in wanted if t.written in gone and not any(t.written in ws for ws in heard.values())]
        del land["layout"]
    if not land.get("layout"):
        fits = next((v for k, v in LAYOUTS_ON.items() if k in land["ground"]), None)
        if look.get("layout") and (not fits or look["layout"] in fits):
            land["layout"] = look["layout"]
        dry = [x for x in fits or (*LAYOUTS_OF[name], "plaza") if x not in WET.get(land.get("dry"), ())]
        if land.get("dry") and land.get("layout") not in dry and dry and set(dry) != set(fits or LAYOUTS_OF[name]):
            land["layout"] = dry[0]
    if "night" in mood and not {"cave", "undersea"} & set(land["ground"]):
        land["sky"] = NIGHT_SKY                                                # mckit_build keeps the clock of a map with a dark sky at midnight
        for t in nights:
            hear("night on the map", t)
        for t in moons:
            if set(mood) & {"stars", "aurora", "storm", "rain", "fog", "blood moon"}:      # the wish names a sky of its own
                elsewhere[t.written] = SKY_GUIDE
            else:
                hear(f"the living sky {MOON_SKY}, which the starter cannot build: see {SKY_GUIDE}", t)
    else:
        for t in (*nights, *moons):
            elsewhere[t.written] = SKY_GUIDE
    land["market"] = "market" in land["extra"]
    del land["usual"]
    land.pop("dry", None)
    preset["land"] = land
    named = _phrases(sorted(unused, key=lambda t: t.at), text)                  # then what the kit has a guide for, and which one
    named += [f"{written}{_guide(guide)}" for written, guide in elsewhere.items()]
    preset.update(heard=heard, unused=[w for w in dict.fromkeys(named) if not any(w in str(r) for r in refused)], refused=refused, mood=list(dict.fromkeys(mood)), kinds=list(dict.fromkeys(kinds)))
    mine = dict(preset["colours"])
    if ("ink", "black") in paints:
        mine["deep"], land["wool"] = "ink", (land["wool"][0], "black")
    bright = [p for p in dict.fromkeys(paints) if p[0] != "ink"]
    for part, (ramp, dye) in zip(("accent", "glow"), bright):                    # "a pink lobby": the wish beats the setting
        mine[part] = ramp
        if part == "accent":
            glass = dye if dye not in ("brown", "gray") else "orange"
            land["glow"], land["wool"] = glass, (dye, land["wool"][1] if land["wool"][1] != dye else "white")
            land["dress"] = {"roof": ROOF_OF[dye], "color": dye}                 # roofs and curtains are the largest coloured surfaces
    mine.update(zip(("accent", "deep", "frame", "glow", "page"), palette or []))
    given = words(text)
    beside = [t for t in unused if any(w.clause == t.clause and w.written.lower() in LISTED for w in given[:t.at])]      # "núi cao có thác nước": what stands behind "có" is no setting
    known = known or bool(land.get("asked") or preset["land"]["ground"] or paints or land.get("layout") or len(land["extra"]) > len(PRESETS[name]["land"]["extra"]) or len(land["things"]) > len(PRESETS[name]["land"]["things"])) and len(beside) == len(unused)      # "an orange lobby" needs no setting
    theme = {"name": text.strip() or name, "base": preset["base"], "style": style or preset["style"], "emblem": preset["emblem"], "colors": mine}
    return theme, preset, known


# -- a wish for one thing, which needs a guide and no server look

LOOK_WORDS = set("spawn spawns lobby lobbies hub sảnh sanh map maps bản_đồ server servers sever sv svr world worlds plugin plugins mod mods".split())
OWNED = set("my our the mình minh của cua em tui tôi toi tao tớ này nay nhà anh đang dang".split())                   # "my server", "sv của em": it is there already
HAVE = set("have has got run running có co chạy chay".split())                    # "I have a server"
TOWARDS = set("for in into on onto at over around across through above inside behind near from to of by under during when where who that which whose cho vào vao trong trên tren ở o quanh qua khắp khap của cua từ tu tới toi đến den gần gan khi lúc luc với voi like style kiểu kieu như nhu canh giữ guarding guards".split())
JOINING = {"and", "plus", "và", "va", "cùng", "kèm", "rồi", "then", "also", "with"}
LEADS = {"a", "an", "my", "one", "con", "pet"}


def _finished(names) -> tuple[str, str, str]:
    """The first of these pieces that stands in the table of the guide, what it is, and what a project does with it."""
    from mckit_finished import table
    return next(((file, about, use) for name in names for file, (_, about, use) in table().items() if file == name or file.startswith(name + "-")), ("", "", ""))


def _topic(word: str) -> str | None:
    """Which row of ONE_THING a word belongs to."""
    about = find(word, {k: f"{v[0]} {ELSEWHERE.get(k, ('',))[0]}" for k, v in ONE_THING.items()})
    return about or ("sky and weather" if find(word, {"sky": f"{MODIFIERS['fine sky']} sky skies skybox"}) else None)


def one_thing(text: str) -> dict | None:
    """What a wish asks for when it is one thing and no server look, else None:
    "làm con boss rồng lửa cho sv mình" -> {"thing": "boss", "words": ["con boss"], "guide": "references/boss-craft.md", "piece": "BossStage-1.1.0.jar",
    "shows": "plugin with five boss fights ...", "in_project": "extra/plugins; also needs ...", "also": []}.

    piece, shows and in_project are a row of the table in references/project-workflow.md, or "" when nothing finished shows that thing; also holds a second thing in the same form.
    A place or a part named first ("sv có boss", "a lobby with wings") is a look; named after the thing it only says where that goes.
    """
    given = words(text)
    marks = _refused(given)
    raw = [w.text for w in given]
    vietnamese = _vietnamese(given)
    said = [t for t in tokens(text) if not t.refused]
    things = [(t.at, t.end, about, t.written) for t in said if (about := _topic(t.meaning))]
    for i in range(1, len(given)):                                            # "con rồng", "a small dragon"
        lead = next((k for k in (i - 1, i - 2) if k >= 0 and raw[k] in LEADS and given[k].clause == given[i].clause), None)
        if lead is not None and not marks[i] and known_word(raw[i], CREATURES.split()) and (lead == i - 1 or not vietnamese) and not any(a <= i < b for a, b, *_ in things):
            things.append((lead, i + 1, "pets and mobs", " ".join(w.written for w in given[lead:i + 1])))
    things.sort()
    animals = [x for x in things if x[2] == "pets and mobs" and (x[1] - x[0] > 1 and raw[x[0]] in LEADS or known_word(raw[x[0]], CREATURES.split()))]
    if len(animals) < len(things):                                            # "con boss rồng", "npc mèo": what it looks like is no second thing
        things = [x for x in things if x not in animals]
    if len(things) > 1 and any(x[2] != "sky and weather" for x in things):     # a cutscene under a fine sky is a cutscene
        things = [x for x in things if x[2] != "sky and weather"]
    topics = list(dict.fromkeys(x[2] for x in things))
    if not things or len(topics) > 2:
        return None
    begin, end = things[0][:2]

    def context(at: int, stop: int) -> bool:
        """Does this place or part only say where the thing goes, whose it is or how it looks?"""
        if at > end and raw[at] in ("spawn", "lobby", "sảnh", "sanh") and raw[at - 1] in ("với", "voi", "và", "va", "and", "plus"):      # "minimap với spawn đền thờ": two wishes
            return False
        owned = any(w in OWNED for w in raw[max(0, at - 1):at] + raw[stop:stop + 2])
        if raw[at] in LOOK_WORDS and (owned or any(w in HAVE for w in raw[max(0, at - 2):at])):
            return True
        before = raw[max(0, at - 4):at]
        if at == end and not vietnamese and given[at].clause == given[begin].clause:      # "boss arena", "boss map": the last noun is what they want
            return False
        if at < begin:
            straight = not vietnamese and raw[at] not in ("map", "maps", "server", "sv", "svr") and given[at].clause == given[begin].clause and stop == begin      # "volcano boss", "castle furniture"
            return straight or raw[at] in LOOK_WORDS and before[-1:] in (["for"], ["cho"])
        if given[at].clause != given[begin].clause and not set(before) & TOWARDS:
            return False
        joined = next((w for w in reversed(raw[end:at]) if w in JOINING | TOWARDS), "")
        return joined not in JOINING or joined == "with" and raw[at] not in LOOK_WORDS

    places = [(t.at, t.end) for t in said if not _topic(t.meaning) and any(find(t.meaning, table) for table in (LANDMARK, GROUND, EXTRA, LAYOUT, THINGS, IN_PARTS, ARMS, KINDS, PLACES))]
    places += [(i, i + 1) for i, w in enumerate(raw) if w in LOOK_WORDS and not marks[i]]
    inside = [(a, b) for a, b in places if not any(x[0] <= a < x[1] for x in things)]
    if not all(context(a, b) for a, b in inside):
        return None

    def row(about: str) -> dict:
        _, guide, pieces = ONE_THING[about]
        named = [x[3] for x in things if x[2] == about]
        shown = [file for file, kinds in SHOWN.items() if set(" ".join(named).lower().split()) & set(f"{kinds} {plain(kinds)}".split())]
        piece, shows, use = _finished(pieces or shown)
        return {"thing": about, "words": named, "guide": guide, "piece": piece, "shows": shows, "in_project": use}
    return {**row(topics[0]), "also": [row(x) for x in topics[1:]]}

