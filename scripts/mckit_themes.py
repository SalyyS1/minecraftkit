"""What the words of a wish mean: resolve("jungle temple") -> (theme for mckit.json, preset, known).

The theme is what the project stores and every kit receives; the preset only fills the starter files, so nothing here limits a
project later. The settings themselves are in mckit_presets.py.
"""
from __future__ import annotations

import re
import unicodedata

from mckit_presets import COLOURS, PRESETS

# Words for the kind of place. They work with every setting: "winter castle", "cyberpunk harbour market".
LANDMARK = {"temple": "temple pyramid ziggurat đền", "keep": "castle keep fortress stronghold palace prison jail lâu_đài ngục_tù pháo_đài cung_điện nhà_tù", "tower": "tower lighthouse observatory tháp ngọn_hải_đăng hải_đăng", "ruin": "ruin ruins graveyard crypt nghĩa_địa",
            "pagoda": "pagoda dojo chùa", "spire": "spire skyscraper reactor", "arena": "arena colosseum coliseum pvp stadium gym đấu_trường", "longhouse": "longhouse", "saloon": "saloon", "covered bridge": "covered_bridge chùa_cầu",
            "holiday tree": "holiday_tree christmas_tree cây_thông_noel", "asylum": "asylum hospital bệnh_viện", "sky gate": "sky_gate"}
GROUND = {"harbour": "harbour harbor port dock docks marina pier bay cảng bến vịnh longship longships bến_cảng hải_cảng bến_tàu làng_chài chợ_nổi sông_nước miền_tây floating_market river sông", "undersea": "atlantis underwater undersea submerged sunken aquarium thủy_cung dưới_biển đáy_biển", "mountain": "mountain mountains hill hills peak alps núi", "cave": "underground cave cavern caves hang mine hầm hầm_mỏ hang_động", "island": "island islands floating sky skyblock đảo trên_trời"}
EXTRA = {"market": "market bazaar shop shops chợ chợ_nổi floating_market cửa_hàng", "village": "village town city street làng làng_quê phố phố_cổ thị_trấn", "forest": "forest woods grove garden trees rừng vườn", "quests": "quest quests mission missions nhiệm_vụ"}
# How the map is laid out, see map_plan.LAYOUTS.
LAYOUT = {"plaza": "plaza town_square quảng_trường", "street": "street streets lane alley alleys boulevard đường_phố khu_phố phố phố_cổ ngõ con_hẻm", "terraces": "terrace terraces terraced hillside stairs stairway bậc_thang ruộng_bậc_thang sườn_đồi sườn_núi",
          "ring": "ring lake lakeside crater lagoon hồ hồ_nước bờ_hồ miệng_núi_lửa", "harbour": "amphitheatre amphitheater", "canyon": "canyon gorge ravine valley hẻm_núi khe_núi thung_lũng vực",
          "courtyard": "courtyard compound walled cloister sân_trong tứ_hợp_viện tường_thành", "islets": "islets islands archipelago quần_đảo đảo_nhỏ"}
# Things that can be added to every setting, see mckit_places.FEATURES.
THINGS = {"lanterns": "lantern lanterns lantern_town paper_lanterns đèn_lồng lồng_đèn", "floating rocks": "floating_rocks floating_mountains đá_bay núi_bay", "clouds": "cloud clouds mây trên_mây",
          "floating market": "chợ_nổi floating_market"}
# Colours by name: (ramp of the kits, dye of blocks). Vietnamese ones count with "màu" or with their accents, because "den" is a temple.
PAINT = {"pink": ("petal", "pink"), "red": ("blood", "red"), "orange": ("autumn", "orange"), "yellow": ("gold", "yellow"), "gold": ("gold", "yellow"), "golden": ("gold", "yellow"), "green": ("leaf", "lime"), "blue": ("royal", "light_blue"), "teal": ("teal", "cyan"), "turquoise": ("teal", "cyan"), "purple": ("violet", "purple"), "violet": ("violet", "purple"), "white": ("snow", "white"), "black": ("ink", "black"), "silver": ("silver", "light_gray"),
         "màu_hồng": ("petal", "pink"), "màu_đỏ": ("blood", "red"), "màu_cam": ("autumn", "orange"), "màu_vàng": ("gold", "yellow"), "màu_xanh_lá": ("leaf", "lime"), "màu_xanh_dương": ("royal", "light_blue"), "màu_xanh_biển": ("royal", "light_blue"), "màu_xanh": ("royal", "light_blue"), "màu_tím": ("violet", "purple"), "màu_trắng": ("snow", "white"), "màu_đen": ("ink", "black"), "xanh_lá": ("leaf", "lime"), "xanh_dương": ("royal", "light_blue"), "hồng": ("petal", "pink"), "đỏ": ("blood", "red"), "tím": ("violet", "purple")}
# Several words that mean one, as people type them without accents.
PHRASES = {"duoi long dat": "underground", "long dat": "underground", "ngon hai dang": "lighthouse", "bang tuyet": "winter", "thanh pho": "city", "tren troi": "floating", "bay lo lung": "floating",
           "duoi bien": "underwater", "duoi day bien": "underwater", "duoi nuoc": "underwater", "long bien": "underwater", "under the sea": "underwater", "under water": "underwater", "under sea": "underwater", "sci fi": "scifi", "sinh ton": "", "thanh pho bay": "floating", "dao bay": "floating", "lang bay": "floating", "lau dai bay": "floating", "ngoi den": "đền", "khong lo": "", "vien tay": "western"}
# Words that say nothing about the look.
IDLE = set("""pretty cute beautiful awesome epic amazing amazin sick fancy simple super quality thing things stuff lots lot many more few bit so also too be have has had can u ur r pls plz gimme im i'm id me people friends players kids play playing fun full whole where when who there inside around under above near between
xíu chút tí dưới trên trong ngoài gần bên có sẵn thêm nữa luôn với cùng và hoặc nhiều ít hết cả mọi nào này kia đó đây ấy ạ nhá giúp hộ xin ơi bác anh chị em tớ cậu chủ đề phong nền giống hệt siêu cực ngầu xịn xinh dễ thương chất lung linh huyền ảo vui vẻ mấy đứa người chơi game mới cũ hay hơn cho thật sự lắm quá thì mà để được không ko k dc đc vs r rồi
a an and the of in on with for to from by at or my me our your make made build create new nice cool good big small little server spawn lobby hub map world minecraft theme themed style like kind some please want need i it is that this very really old ancient lost hidden
và với cho của trong ở một cái kiểu có như là làm mình tôi tao bạn máy chủ sv khu cảnh nhỏ to lớn đẹp cổ xưa nha nhé đi thật rất phong cách màu mau ven duoi tren trong ngoai them nua xiu chut nhieu co the voi va vui ve xinh ngau xin chu de giong tao mk minh ban be nguoi choi moi dep deo hoac cung voi cho cua mot cai kieu co nhu la lam minh may chu nho dep nha nhe rat khu""".split())
MISTAKEN = {"cat", "thu", "hang", "co", "dong", "port", "nam", "ham", "song", "may"}                 # without accents these mean something else in English or in Vietnamese


def words_of(text: str) -> list[str]:
    return re.findall(r"\w+(?:-\w+)*", unicodedata.normalize("NFC", text).lower())


def plain(word: str) -> str:
    """Without accents: people type "den rung ram" for "đền rừng rậm"."""
    return "".join(c for c in unicodedata.normalize("NFD", word.replace("đ", "d")) if not unicodedata.combining(c))


def known_word(word: str, group) -> bool:
    if len(word) > 4 and word.endswith("s") and word[:-1] in group:            # ghosts, castles
        return True
    return word in group or len(word) > 2 and word.isascii() and word not in MISTAKEN and any(plain(g) == word for g in group if not g.isascii())


PLAIN_PAINT = {plain(w.removeprefix("màu_")): w for w in PAINT if w.startswith("màu_") and w.count("_") == 1}


def _said(word: str, meant: str) -> bool:
    return word == meant or word.isascii() and plain(meant) == word


# Words that belong together, longest first: "hoàng gia" is a palace, "bỏ hoang" is not.
TOGETHER = sorted({w for group in (*(p["words"] for p in PRESETS.values()), *(t.split() for table in (LANDMARK, GROUND, EXTRA, THINGS, LAYOUT) for t in table.values()), PAINT) for w in group if "_" in w}, key=lambda w: (-w.count("_"), w))


def tokens(text: str) -> list[tuple[str, str]]:
    """[(as written, meaning), ...]: phrases become one word, words without a meaning for the look are left out."""
    words, out, i = words_of(text), [], 0
    while i < len(words):
        meant = next((w for w in TOGETHER if len(parts := w.split("_")) <= len(words) - i and all(map(_said, words[i:i + len(parts)], parts))), None)
        if meant:
            size = meant.count("_") + 1
            out.append((" ".join(words[i:i + size]), meant))
            i += size
            continue
        for size in (4, 3, 2):
            meant = PHRASES.get(" ".join(map(plain, words[i:i + size]))) if i + size <= len(words) else None
            if meant == "":
                i += size
                break
            if meant:
                out.append((" ".join(words[i:i + size]), meant))
                i += size
                break
        else:
            if out and out[-1][1] in PAINT and f"màu_{words[i]}" not in PAINT and words[i] in PLAIN_PAINT:
                out.append((words[i], PLAIN_PAINT[words[i]]))                 # "mau tim den": after a colour, "den" is one too
            elif not known_word(words[i], IDLE):
                out.append((words[i], words[i]))
            i += 1
    return out


def find(meaning: str, table: dict[str, str]) -> str | None:
    return next((name for name, group in table.items() if meaning == name or known_word(meaning, group.split())), None)


def pick(text: str) -> tuple[str, bool]:
    """(preset name, known). The setting with the most matching words wins, the first word breaks a tie."""
    if text.lower().strip() in PRESETS:
        return text.lower().strip(), True
    words = [w for _, w in tokens(text)]
    place = {w for w in words if any(find(w, t) for t in (LANDMARK, GROUND, EXTRA, LAYOUT))}     # "castle" says less about the setting than "ice" does
    fits = lambda w, n: w == n or known_word(w, PRESETS[n]["words"])
    score = {n: ((.1 if n == "neutral" else 1) * sum(fits(w, n) * (.5 if w in place else 1.25 if "_" in w else 1) for w in words), -min((i for i, w in enumerate(words) if fits(w, n)), default=99)) for n in PRESETS}
    best = max(score, key=lambda n: score[n])
    return (best, True) if score[best][0] else ("neutral", False)


def menu() -> str:
    """The settings and places in a few lines, for an assistant that chooses them itself."""
    rows = [f"  {name:10} {p['title'][0]}: {p['land']['landmark']}" + "".join(f", {x}" for k in ("ground", "things") for x in p["land"][k]) for name, p in PRESETS.items()]
    return "\n".join([*rows, f"  plus       {', '.join(x.replace(' ', '_') for x in dict.fromkeys([*LANDMARK, *GROUND, *EXTRA, *THINGS]))}; layouts: {', '.join(LAYOUT)}; colours: {', '.join(w for w in PAINT if w.isascii())}"])


def of_project(theme: dict) -> dict:
    """The preset of a finished project, also when the assistant chose it with --as."""
    return resolve(theme.get("as") or theme.get("name", ""))[1]


def resolve(text: str = "", style: str | None = None, palette: list[str] | None = None) -> tuple[dict, dict, bool]:
    """(theme block for mckit.json, preset, known). preset["heard"] and preset["unused"] say what became of the words."""
    name, known = pick(text or "neutral")
    preset = {**PRESETS[name], "name": name}
    land = {**preset["land"], "ground": [], "extra": list(preset["land"]["extra"]), "things": list(preset["land"]["things"])}
    paints = []
    heard, unused = {}, []
    for written, word in tokens(text):
        used = word == name or known_word(word, preset["words"])
        if used:
            heard.setdefault(f"{name} setting", []).append(written)
        landmark, ground, extra, thing, layout = (find(word, t) for t in (LANDMARK, GROUND, EXTRA, THINGS, LAYOUT))
        paint = PAINT.get(word)
        if paint:
            paints.append(paint)
            heard.setdefault("colours", []).append(written)
        if thing:
            land["things"] += [thing] * (thing not in land["things"])
            heard.setdefault(f"{thing} on the map", []).append(written)
        if layout and land.get("layout") in (None, layout):
            land["layout"] = layout
            heard.setdefault(f"layout {layout}", []).append(written)
        elif layout and not (used or ground or extra):
            unused.append(written)
        if landmark and (land.get("asked") in (None, landmark)):
            land["landmark"] = land["asked"] = landmark
            heard.setdefault(f"landmark {landmark}", []).append(written)
        elif landmark and not used:
            unused.append(written)
        for kind, found in (("ground", ground), ("extra", extra)):
            if found and found not in land[kind]:
                if kind == "ground" and set(land[kind]) - {"island"} and {found, *land[kind]} & {"cave", "undersea"}:
                    unused.append(written)                              # one cave or open land, not both
                    continue
                land[kind].append(found)
                heard.setdefault({"ground": f"{found} as the ground", "extra": "quests" if found == "quests" else f"{found} on the map"}[kind], []).append(written)
        if not (used or landmark or ground or extra or thing or layout or paint or known_word(word, PRESETS["neutral"]["words"])):
            unused.append(written)
    if not land["ground"]:
        land["ground"] = ["undersea"] if name == "undersea" else list(preset["land"]["ground"])
    suits = {"harbour": ("harbour", "ring"), "undersea": ("plaza", "ring")}       # a bay and a dome have a shape of their own
    if land.get("layout") and any(g in suits and land["layout"] not in suits[g] for g in land["ground"]):
        unused += heard.pop(f"layout {land['layout']}")
        del land["layout"]
    land["market"] = "market" in land["extra"]
    preset["land"] = land
    preset["heard"], preset["unused"] = heard, list(dict.fromkeys(unused))
    mine = dict(preset["colours"])
    if ("ink", "black") in paints:
        mine["deep"], land["wool"] = "ink", (land["wool"][0], "black")
    for part, (ramp, dye) in zip(("accent", "glow"), [p for p in paints if p[0] != "ink"]):        # "a pink lobby": the wish beats the setting
        mine[part] = ramp
        if part == "accent":
            land["glow"], land["wool"] = dye, (dye, land["wool"][1] if land["wool"][1] != dye else "white")
    mine.update(zip(("accent", "deep", "frame", "glow", "page"), palette or []))
    theme = {"name": text.strip() or name, "base": preset["base"], "style": style or preset["style"], "emblem": preset["emblem"], "colors": mine}
    return theme, preset, known
