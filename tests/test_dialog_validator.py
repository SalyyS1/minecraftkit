from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from dialog_validator import DialogChecker, Snbt, main, validate_datapack, validate_path  # noqa: E402

LOAD = "scoreboard objectives add shop trigger\nscoreboard players enable @a shop\n"


def codes(findings: list[dict], level: str | None = None) -> set[str]:
    return {f["code"] for f in findings if level in (None, f["level"])}


def check(dialog: dict, level: str | None = None) -> set[str]:
    checker = DialogChecker("probe.json")
    checker.dialog(dialog)
    return codes(checker.findings, level)


def notice(**fields) -> dict:
    return {"type": "minecraft:notice", "title": "Hi", **fields}


def form(*inputs: dict, template: str = "trigger shop set $(n)") -> dict:
    return {"type": "confirmation", "title": "Form", "inputs": list(inputs), "no": {"label": "No"},
            "yes": {"label": "Yes", "action": {"type": "dynamic/run_command", "template": template}}}


NUMBER = {"type": "number_range", "key": "n", "label": "N", "start": 1, "end": 5, "initial": 1, "step": 1}


class SchemaTests(unittest.TestCase):
    def test_smallest_valid_dialogs(self) -> None:
        for dialog in (notice(), form(NUMBER), {"type": "server_links", "title": "Links"},
                       {"type": "dialog_list", "title": "All", "dialogs": "#minecraft:quick_actions"},
                       {"type": "multi_action", "title": "Go", "actions": [{"label": "A"}]}):
            self.assertEqual(check(dialog), set(), dialog["type"])

    def test_required_and_unknown_fields(self) -> None:
        self.assertIn("missing-field", check({"type": "notice"}, "error"))
        self.assertIn("missing-field", check({"type": "confirmation", "title": "x", "yes": {"label": "y"}}, "error"))
        self.assertIn("bad-type", check({"type": "menu", "title": "x"}, "error"))
        self.assertIn("unknown-field", check(notice(can_close_with_esc=False), "warning"))

    def test_pausing_dialog_cannot_stay_open(self) -> None:
        button = {"label": "ok", "action": {"type": "run_command", "command": "trigger shop"}}
        self.assertIn("pause-none", check(notice(after_action="none", action=button), "error"))
        self.assertNotIn("pause-none", check(notice(after_action="none", pause=False, action=button)))

    def test_buttons_without_action(self) -> None:
        self.assertIn("stuck-button", check(notice(after_action="wait_for_response", action={"label": "Close"})))
        self.assertIn("dead-button", check(notice(after_action="none", pause=False, action={"label": "Close"})))

    def test_ranges_and_types(self) -> None:
        self.assertIn("out-of-range", check(notice(action={"label": "x", "width": 1025}), "error"))
        self.assertIn("out-of-range", check(form({**NUMBER, "initial": 9}), "error"))
        self.assertIn("out-of-range", check(form({**NUMBER, "step": 0}), "error"))
        self.assertIn("wrong-type", check(notice(pause="yes"), "error"))
        self.assertIn("too-long", check(form({"type": "text", "key": "n", "label": "N", "initial": "x" * 33}), "error"))
        self.assertIn("bad-key", check(form({**NUMBER, "key": "my-key"}), "error"))
        two = {"type": "single_option", "key": "n", "label": "N", "options": [{"id": "a", "initial": True}, {"id": "b", "initial": True}]}
        self.assertIn("multiple-initial", check(form(two), "error"))

    def test_descending_range_is_valid(self) -> None:
        self.assertEqual(check(form({**NUMBER, "start": 5, "end": 1})), set())

    def test_text_components(self) -> None:
        self.assertIn("bad-text", check(notice(title={"text": 5}), "error"))
        self.assertIn("old-field", check(notice(title={"text": "x", "clickEvent": {}}), "error"))
        self.assertIn("unresolved-text", check(notice(title={"score": {"name": "@s", "objective": "x"}}), "warning"))
        self.assertEqual(check(notice(title={"object": "atlas", "sprite": "minecraft:block/stone"})), set())

    def test_actions(self) -> None:
        act = lambda **a: check(notice(action={"label": "x", "action": a}))
        self.assertIn("bad-action", act(type="open_file", path="x"))
        self.assertIn("bad-url", act(type="open_url", url="file:///etc/passwd"))
        self.assertIn("operator-command", act(type="run_command", command="/give @s apple"))
        self.assertIn("signed-command", act(type="run_command", command="msg Mira hi"))
        self.assertEqual(act(type="run_command", command="trigger shop set 3"), set())

    def test_templates(self) -> None:
        text = {"type": "text", "key": "n", "label": "N"}
        self.assertIn("bad-template", check(form(NUMBER, template="trigger shop"), "error"))
        self.assertIn("bad-template", check(form(NUMBER, template="trigger shop set $(n"), "error"))
        self.assertIn("unknown-input", check(form(NUMBER, template="trigger shop set $(m)$(n)"), "warning"))
        self.assertIn("bare-text", check(form(text), "note"))
        self.assertIn("macro-injection", check(form(text, template='function a:b {n:"$(n)"}'), "warning"))
        self.assertNotIn("macro-injection", check(form(text, template='data modify storage a:b n set value "$(n)"')))

    def test_layout(self) -> None:
        wide = {"type": "multi_action", "title": "x", "columns": 4, "actions": [{"label": "a", "width": 100}] * 4}
        self.assertIn("too-wide", check(wide, "warning"))
        self.assertIn("scrolls", check(notice(body=[{"type": "plain_message", "contents": "line\n" * 30}]), "note"))


class SnbtTests(unittest.TestCase):
    def test_reads_json_and_snbt(self) -> None:
        value = {"a": [1, 2.5, True], "b": {"c": "q\"uote \u1ec7"}}
        self.assertEqual(Snbt(json.dumps(value)).value(), value)
        self.assertEqual(Snbt("{pause:0b,n:3s,s:'it\\'s',l:[I;1,2]}").value(), {"pause": False, "n": 3, "s": "it's", "l": [1, 2]})

    def test_macro_values_are_not_judged(self) -> None:
        checker = DialogChecker("x")
        checker.dialog(Snbt("{type:notice,title:$(title),pause:$(p),action:{label:'a',width:$(w)}}").value())
        self.assertEqual(checker.findings, [])


class DatapackTests(unittest.TestCase):
    def pack(self, **extra: str) -> dict[str, str]:
        menu = {"type": "multi_action", "title": "Menu", "actions": [
            {"label": "Info", "action": {"type": "show_dialog", "dialog": "demo:info"}},
            {"label": "Buy", "action": {"type": "run_command", "command": "trigger shop set 1"}}]}
        files = {"data/demo/dialog/menu.json": json.dumps(menu), "data/demo/dialog/info.json": json.dumps(notice()),
                 "data/demo/function/load.mcfunction": LOAD + "dialog show @s demo:menu\n",
                 "data/minecraft/tags/dialog/quick_actions.json": '{"values":["demo:menu"]}'}
        files.update({k.replace("__", "/"): v for k, v in extra.items()})
        return files

    def test_clean_pack(self) -> None:
        self.assertEqual(validate_datapack(self.pack()), [])

    def test_broken_references(self) -> None:
        files = self.pack()
        del files["data/demo/dialog/info.json"]
        self.assertIn("missing-dialog", codes(validate_datapack(files), "error"))
        files = self.pack()
        files["data/minecraft/tags/dialog/quick_actions.json"] = '{"values":["demo:gone"]}'
        self.assertIn("missing-dialog", codes(validate_datapack(files), "error"))
        files = self.pack()
        files["data/demo/function/load.mcfunction"] = "say hi"
        self.assertIn("missing-trigger", codes(validate_datapack(files), "error"))
        files = self.pack()
        files["data/demo/function/x.mcfunction"] = "$dialog show @s demo:$(page)\n$dialog show @s demo:sub/$(page)\ndialog show @a[tag=x, limit=1] demo:nope"
        found = [f["where"] for f in validate_datapack(files) if f["code"] == "missing-dialog"]
        self.assertEqual(found, ["line 2", "line 3"])

    def test_plural_folder_and_bad_json(self) -> None:
        files = self.pack()
        files["data/demo/dialogs/old.json"] = "{}"
        files["data/demo/dialog/bad.json"] = "{"
        self.assertLessEqual({"wrong-folder", "bad-json"}, codes(validate_datapack(files), "error"))

    def test_inline_dialogs(self) -> None:
        files = self.pack()
        files["data/demo/function/x.mcfunction"] = (
            "dialog show @s {type:notice}\n"
            'data modify storage demo:p page set value {type:"notice",title:"x",pause:3}\n'
            'data modify storage demo:p other set value {type:"apple"}\n'
            "dialog show @s {type:notice,title:\n")
        found = {(f["where"].split("/")[0], f["code"]) for f in validate_datapack(files)}
        self.assertEqual(found, {("line 1", "missing-field"), ("line 2", "wrong-type"), ("line 4", "bad-snbt")})

    def test_macro_line_eats_the_template(self) -> None:
        dialog = json.dumps(form(NUMBER))
        files = self.pack()
        files["data/demo/function/x.mcfunction"] = f"$dialog show @s {dialog}\n"
        self.assertIn("macro-eats-template", codes(validate_datapack(files), "error"))
        files["data/demo/function/x.mcfunction"] = f"dialog show @s {dialog}\n"
        self.assertNotIn("macro-eats-template", codes(validate_datapack(files)))

    def test_macro_values_are_no_text_to_measure(self) -> None:
        from dialog_validator import without_macros
        page = {"title": {"text": "a$(m21)b", "color": "#$(h0)$(h1)"}, "actions": [{"label": "$(name)", "width": 20}]}
        self.assertEqual(without_macros(page), {"title": {"text": "ab"}, "actions": [{"label": "", "width": 20}]})

    def test_empty_picture_tiles_are_no_dead_buttons(self) -> None:
        tile = {"label": {"text": "\ue900$(m1)", "font": "mck:wardrobe", "color": "#FFFFFF"}, "width": 20}
        self.assertNotIn("dead-button", check(notice(after_action="none", pause=False, action=tile)))
        for wrong in ({**tile, "tooltip": "Hat"}, {**tile, "label": {"text": "Close", "font": "mck:wardrobe"}}):
            self.assertIn("dead-button", check(notice(after_action="none", pause=False, action=wrong)))

    def test_folder_zip_and_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root, archive = Path(folder) / "pack", Path(folder) / "pack.zip"
            with zipfile.ZipFile(archive, "w") as out:
                for name, body in self.pack().items():
                    (root / name).parent.mkdir(parents=True, exist_ok=True)
                    (root / name).write_text(body, encoding="utf-8")
                    out.writestr(name, body)
            self.assertEqual(validate_path(root), [])
            self.assertEqual(validate_path(archive), [])
            single = Path(folder) / "one.json"
            single.write_text('{"type":"notice"}', encoding="utf-8")
            with redirect_stdout(io.StringIO()) as text:
                self.assertEqual(main([str(root)]), 0)
                self.assertEqual(main([str(single)]), 1)
            self.assertIn("missing-field", text.getvalue())
            run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/dialog_validator.py"), str(Path(folder) / "none")], capture_output=True)
            self.assertEqual(run.returncode, 2)

    @unittest.skipUnless((ROOT / "showcase/dialog/build.py").is_file(), "showcase source not present")
    def test_showcase_pack_has_no_errors(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run([sys.executable, "-B", str(ROOT / "showcase/dialog/build.py"), folder], check=True, capture_output=True)
            findings = validate_path(Path(folder) / "four-seasons-dialogs.zip")
        self.assertEqual([f for f in findings if f["level"] == "error"], [])
        self.assertEqual({f["code"] for f in findings if f["level"] == "warning"}, {"operator-command"})


if __name__ == "__main__":
    unittest.main()
