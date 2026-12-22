"""The staff notice board: a plain vanilla form for operators, without a skin. Free text goes through /data, never a macro."""


def text(value, color="#FFF8EC", **style):
    return {"text": value, "color": color, **style}


def pages():
    out = {}
    for vi, lang in enumerate(("en", "vi")):
        t = lambda en, vn: vn if vi else en
        close = {"type": "minecraft:run_command", "command": "trigger seasons.ui set 1"}  # 1 is always seasons:ui/close
        colors = [("#F29BB2", t("Spring pink", "Hồng xuân")), ("#3CC9C1", t("Summer teal", "Lam hạ")), ("#F2B134", t("Autumn gold", "Vàng thu")), ("#9CCBF0", t("Winter blue", "Xanh đông"))]
        out[f"{lang}/staff/board"] = {
            "type": "minecraft:confirmation", "title": text(t("Notice board", "Bảng tin"), "#F2B134", bold=True), "pause": False, "after_action": "none", "inputs": [
                {"type": "minecraft:text", "key": "headline", "label": text(t("Headline", "Tiêu đề")), "width": 240, "max_length": 24, "initial": t("Blossom week", "Tuần lễ hoa")},
                {"type": "minecraft:single_option", "key": "color", "label": text(t("Colour", "Màu")), "width": 240, "options": [{"id": c, "display": text(n, c), "initial": i == 0} for i, (c, n) in enumerate(colors)]},
                {"type": "minecraft:boolean", "key": "shadow", "label": text(t("Text shadow", "Đổ bóng chữ")), "initial": True},
                {"type": "minecraft:number_range", "key": "scale", "label": text(t("Size", "Cỡ chữ")), "width": 240, "start": 1, "end": 2, "initial": 1.5, "step": 0.25},
                # last on purpose: the character counter is drawn below the box, over whatever follows
                {"type": "minecraft:text", "key": "message", "label": text(t("Message", "Nội dung")), "width": 240, "max_length": 80, "multiline": {"max_lines": 2}}],
            "yes": {"label": text(t("Publish", "Đăng"), "#A5D07F"), "action": {"type": "minecraft:dynamic/run_command", "template":
                'data modify storage seasons:staff in set value {headline:"$(headline)",message:"$(message)",color:"$(color)",shadow:$(shadow),scale:$(scale)}'}},
            "no": {"label": text(t("Cancel", "Hủy")), "action": close}}
        out[f"{lang}/staff/done"] = {
            "type": "minecraft:notice", "title": text(t("Board updated", "Đã cập nhật bảng tin"), "#A5D07F", bold=True), "pause": False,
            "body": [{"type": "minecraft:plain_message", "contents": text(t("Everyone at the garden gate can read it now.", "Mọi người ở cổng vườn đã đọc được rồi.")), "width": 300}],
            "action": {"label": text(t("Close", "Đóng"))}}
    return out
