"""Brings the screens of Carry Keep into the site:  python3 site/work/take-screens.py FOLDER-WITH-THE-PICTURES
FOLDER holds NAME-phone/render.png and NAME-desktop/render.png. The upper strip with the buttons of the platform is cut off: the site shows only our own work.
Needs Pillow. Run again when the pictures have changed, then node site/make.mjs."""
import json, os, sys
from PIL import Image
SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = SITE + "/ready/img/screens/"; os.makedirs(OUT, exist_ok=True)
SHOTS = [
    ("play", {"en": "While you play", "vi": "Trong lúc chơi"}, {"en": "Only what counts now: bread, spoons, which lamp burns, who comes, and one large button.", "vi": "Chỉ hiện những gì đang cần: bánh mì, thìa, ngọn đèn nào đang cháy, ai đang kéo tới, và một nút thật to."}, [
        ("hud-calm", "phone", "A quiet moment: a tower on the back, two buttons", "Lúc yên ắng: tháp trên lưng, hai cái nút"), ("hud-danger", "phone", "Danger: three loaves are left", "Nguy cấp: chỉ còn ba ổ bánh"),
        ("hud-lamp", "phone", "A new lamp: a sign says what comes", "Ngọn đèn mới: tấm biển báo kẻ sắp đến"), ("hud-calm", "desktop", "The same on a monitor, with the keys on the buttons", "Cũng màn đó trên màn hình lớn, nút có ghi phím")]),
    ("things", {"en": "Windows", "vi": "Cửa sổ"}, {"en": "Made like things of the village: a bench, a rack, a shelf. Too expensive says how much is missing.", "vi": "Làm giống đồ vật trong làng: cái ghế thợ, cái giá treo, cái kệ. Món nào chưa đủ tiền thì ghi rõ còn thiếu bao nhiêu."}, [
        ("bench-choose", "phone", "Ruk's Bench: choose a tower and compare", "Bàn thợ của Ruk: chọn tháp và so sánh"), ("rack-many", "phone", "The rack with patterns for the carrying frame", "Giá treo hoa văn cho cái gùi"),
        ("talk-first", "phone", "Bram the baker speaks, three answers", "Ông thợ bánh Bram nói chuyện, ba câu trả lời"), ("quiet-given", "phone", "Settings: sound, shaking, name tags", "Cài đặt: âm thanh, rung màn hình, bảng tên")]),
    ("begin", {"en": "Beginning and end", "vi": "Bắt đầu và kết thúc"}, {"en": "The first picture says what one does. The last one shows what everybody did.", "vi": "Hình đầu tiên nói bạn phải làm gì. Hình cuối cho thấy mỗi người đã làm được gì."}, [
        ("start-first", "phone", "The start: one sentence, one button", "Màn mở đầu: một câu, một nút"), ("morning-won", "phone", "The morning after a won night", "Buổi sáng sau một đêm thắng"),
        ("morning-lost", "phone", "The morning after a lost night", "Buổi sáng sau một đêm thua"), ("ask-leave", "phone", "Leaving while a friend still plays", "Rời đi khi bạn mình còn đang chơi")]),
]
HOME = ["bench-choose-phone", "talk-first-phone", "morning-won-phone", "hud-calm-phone"]
folder, groups, every = sys.argv[1], [], {}
for gid, title, say, shots in SHOTS:
    own = []
    for name, size, en, vi in shots:
        src = f"{folder}/{name}-{size}/render.png"
        if not os.path.exists(src): print("not there:", src); continue
        i = Image.open(src).convert("RGB"); w, h = i.size; i = i.crop((0, round(h * (0.151 if size == "phone" else 0.052)), w, h)); i = i.resize((1400, round(i.height * 1400 / i.width)), Image.LANCZOS); key = f"{name}-{size}"
        i.save(f"{OUT}{key}.webp", quality=84, method=6); i.resize((700, i.height // 2), Image.LANCZOS).save(f"{OUT}{key}-s.webp", quality=80, method=6)
        every[key] = {"file": f"img/screens/{key}.webp", "say": {"en": en, "vi": vi}}; own.append(every[key])
    if own: groups.append({"id": gid, "title": title, "say": say, "pictures": own})
json.dump({"home": [every[k] for k in HOME if k in every], "groups": groups}, open(SITE + "/ready/screens.json", "w"), ensure_ascii=False, indent=1); print(len(every), "screens")
