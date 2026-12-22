# Dialogs And Client Actions

Use this file with `mc:dialog`. It covers native dialogs (Minecraft 1.21.6 and later) in datapacks and through Paper.
Facts were read from the 1.21.11 game code, and most were checked with a real 1.21.11 client on Paper 1.21.11. Read
from code but not clicked: `server_links`, lists with several entries, `open_url`, and dialogs before joining. Check your files with
`scripts/dialog_validator.py`.

**Dialogs that look like a game, with a resource pack, and the ESC menu: [dialog-skins.md](dialog-skins.md) and `scripts/dialog_kit.py`.**
The kit also writes the trigger, storage and paging functions described below, so use it for plain-looking menus with live values too.

## Pick an approach

| You need | Use |
|---|---|
| Windows, cards, portraits, progress bars, own ESC menu | `dialog_kit.py` (datapack plus resource pack, plain look as fallback) |
| Fixed menu, rules page, links | Datapack JSON in `data/<ns>/dialog/`, opened with `/dialog show` or a tag |
| Menu with live numbers, no plugin | Dialog in command storage, patched, opened with a one-line macro |
| Choices, sliders, checkboxes from normal players, no plugin | `/trigger` buttons; pack all fields into one integer |
| Free text from normal players | Paper plugin with `dynamic/custom`. A datapack cannot receive it |
| Free text from operators | `dynamic/run_command` with `data modify storage ... "$(text)"` |
| A form before the player joins | Paper, configuration phase (`AsyncPlayerConnectionConfigureEvent`) |
| Moving items, live updating contents | A chest or custom menu. Dialogs have no slots and do not refresh |
| Clients older than 1.21.6 | Chat, book or chest fallback. Say that it is a different interface |

## Where files go

- `data/<namespace>/dialog/<path>.json` (singular `dialog`). Id: `<namespace>:<path>`.
- `pack.mcmeta` for 1.21.11: `"min_format": [94, 1], "max_format": 94`.
- **Dialogs load when the world starts.** `/reload` keeps the old version, and new files stay unknown until a restart.
  While you design, use `/dialog show @s {inline}` or storage pages, which `/reload` does refresh.
- Tag `minecraft:pause_screen_additions`: adds one button to the pause screen. One entry: the button shows that
  dialog's `external_title` and opens it. Several entries: the button "Custom Options..." opens a list.
- Tag `minecraft:quick_actions`: the Quick Actions key (G by default). One entry opens directly, several open a list.
- The client opens tag dialogs by itself. The server is not asked, so they cannot depend on the player. Make them a
  language-neutral entry page whose first button triggers the server.
- Commands (operator level 2): `/dialog show <players> <id or inline>` and `/dialog clear <players>`.

## Schema

Required fields are bold. Unknown fields are ignored without a message, so a typo fails silently: run the validator.

### Every dialog

| Field | Type, default | Notes |
|---|---|---|
| **type** | see next table | |
| **title** | text component | Header, one line |
| external_title | text component, `title` | Label on buttons that open this dialog |
| body | one element or list | `plain_message`, `item` |
| inputs | list | Shown under the body |
| can_close_with_escape | bool, true | |
| pause | bool, **true** | Pauses singleplayer only. Paused means no ticks, so tick functions do not run |
| after_action | `close` (default), `none`, `wait_for_response` | `none` with `pause: true` is rejected at load |

| Type | Own fields | Escape runs |
|---|---|---|
| `notice` | action (button; default "OK") | action |
| `confirmation` | **yes**, **no** (buttons) | no |
| `multi_action` | **actions** (1 or more buttons), columns (2), exit_action (button) | exit_action |
| `dialog_list` | **dialogs** (id, list, `#tag` or inline), columns (2), button_width (150), exit_action | exit_action |
| `server_links` | columns (2), button_width (150), exit_action. Links come from the server | exit_action |

Button: **label**, tooltip, width (1-1024, default 150), action. Item icons on buttons: put a sprite in the label,
`{"object":"atlas","atlas":"minecraft:items","sprite":"minecraft:item/book"}`; block textures use the atlas
`minecraft:blocks` and `block/<name>`. A face: `{"object":"player","player":{"name":"Notch"}}`.

### Body

| Type | Fields |
|---|---|
| `plain_message` | **contents** (text component, `click_event` works), width (1-1024, default 200) |
| `item` | **item** (`{"id","count","components"}`), description (text, or `{contents, width}`), show_decorations (true), show_tooltip (true), width and height (1-256, default 16) |

`width` and `height` of an item only reserve room. The icon is drawn at 16x16 in the top left corner. Only an item definition of a resource
pack with `"oversized_in_gui": true` may draw larger (display scale 4 = 64 px), and may move the picture by up to 80 px.

Text in a body can be clicked: `click_event` and `hover_event` work on every piece, with any static action (not with inputs). `after_action`
applies as for a button. Tab and arrow keys do not reach such text, and a click on an empty spot draws a white frame around the message.

### Inputs

All need **type**, **key** (letters, digits, `_`) and **label**.

| Type | Fields | In a template | In `dynamic/custom` |
|---|---|---|---|
| `text` | width (200), label_visible (true), initial (""), max_length (32), multiline `{max_lines, height 1-512}` | text with `"`, `'`, `\` and line breaks escaped | string |
| `boolean` | initial (false), on_true ("true"), on_false ("false") | on_true / on_false | byte 0 or 1 |
| `single_option` | **options** (strings or `{id, display, initial}`, one initial at most), width (200), label_visible (true) | the id | string |
| `number_range` | **start**, **end**, initial (middle), step (none), width (200), label_format | `120` or `1.25` | float |

- Steps count from `initial`, not from `start`. Without `initial` they count from the middle.
- `label_format` is a translation key that gets label and value. An unknown key is used as the pattern itself, so
  `"%s: %s%%"` prints "Speed: 120%" without a resource pack.

### Actions

| Type | Fields | What happens |
|---|---|---|
| `run_command` | **command** | Runs as the player, with the player's rights. See the next section |
| `dynamic/run_command` | **template** with at least one `$(key)` | Same, after filling in the inputs. An unknown key becomes empty |
| `show_dialog` | **dialog** (id or inline) | Opens at once on the client, no server involved |
| `custom` | **id**, payload | Packet to the server. Vanilla only logs it; plugins can read it |
| `dynamic/custom` | **id**, additions | Same with all inputs added to the payload |
| `open_url` | **url** (http, https) | Client asks before it opens the link, unless the player turned that off |
| `copy_to_clipboard` | **value** | |
| `suggest_command`, `change_page` | command, page | Load fine, do nothing useful in a dialog |
| `open_file` | | Rejected |

## What a click may do

The client sorts a command before it sends it:

| Command | Result |
|---|---|
| Free for everyone (`/trigger`, `/help`, a plugin command without a permission) | Runs silently |
| Needs operator rights, and the player has them | "Confirm Command Execution" screen first |
| Unknown to this client: no rights, typo, letters where a number belongs | Same screen with "unrecognized or invalid command"; the server refuses it anyway |
| Signed chat (`/msg`, `/me`, `/say`, `/teammsg`) | Never runs from a button; the screen only offers to copy it |

Buttons also work for players who set chat to Hidden: the server applies that option to messages, not to commands (read from the code). Paper answers "Chat
disabled in client options" when the player is dead, so do not open menus on the death screen.

Therefore a public datapack menu uses triggers:

```mcfunction
# load
scoreboard objectives add shop.do trigger
# tick
execute as @a[scores={shop.do=1..}] at @s run function shop:do
scoreboard players enable @a shop.do
```

Rules for the handler:

1. Copy the score, set it to 0, then act.
2. Any player can type `/trigger shop.do set 34` without seeing the dialog. Check money, quest state, distance and
   cooldown again. The price lives in the function, never in the dialog.
3. End unknown codes with `dialog clear @s`.
4. `/trigger` prints a line in the player's chat. `gamerule minecraft:send_command_feedback false` hides it, along with
   the feedback of all other commands. Vanilla has one value for the whole server; **Paper keeps game rules per world**, so set it in each
   world: `execute in minecraft:the_nether run gamerule ...`, or `execute at @a run gamerule ...` for every world with a player.
   `dialog_kit.py` does that with `"quiet_chat": true`.

### Several inputs through one trigger

A click sends one command and `/trigger set` takes one integer (up to 2147483647). Join fields as digits:

`"template": "trigger card.save set $(season)$(trail)$(speed)$(badge)"`

- Options use one-digit ids, the first field never starts with 0, booleans use `"on_true": "1", "on_false": "0"`.
- A slider must always have the same number of digits: 100-150 works, 80-120 does not.
- One field of variable length may stand last. Find its length from the size of the number.
- Split with `/=` and `%=`, then check every range.

## Live values

Dialogs are sent as written. `score`, `nbt` and `selector` components are **not** filled in (empty, or a literal `@s`).

```mcfunction
# load: JSON is valid SNBT
data modify storage shop:pages menu set value {"type":"minecraft:notice","title":"Shop","body":[{"type":"minecraft:plain_message","contents":{"text":"","extra":["Coins: ",{"text":"0"}]}}]}
# open
data modify storage shop:tmp page set from storage shop:pages menu
execute store result storage shop:tmp n int 1 run scoreboard players get @s coins
data modify storage shop:tmp page.body[0].contents.extra[1].text set string storage shop:tmp n
function shop:show with storage shop:tmp
# show.mcfunction, the only macro line
$dialog show @s $(page)
```

- `set string` turns the number into the string that `text` requires.
- Patch `initial` the same way, so a settings form opens with the saved values.
- Never write a dialog with a template inside a `$` line: the macro would replace `$(speed)` before the dialog exists.
  Passing the whole dialog as one macro value avoids that.
- Free text: store it as data (`data modify storage a:b in set value {name:"$(name)"}`) and copy it with `set from`.
  Macros insert strings raw, so a quote in a name can change the command.

## Closing, waiting and going back

| after_action | After a click | Use when |
|---|---|---|
| `close` | Back to the game for a moment, then the next page: flicker, mouse jumps to the middle | The click ends the conversation |
| `none` + `pause: false` | Page stays until the server sends another or runs `dialog clear` | Default choice for menus |
| `wait_for_response` | "Waiting for Server"; a Back button works after 5 seconds | Every button always gets a new dialog |

- **`/dialog clear` does not close the waiting screen.** Only a new dialog does.
- `after_action` applies to every button of the page, also to one without an action. With `wait_for_response` such a
  Close button traps the player for 5 seconds; with `none` it does nothing. Give it a trigger that runs `dialog clear`.
- Escape always closes, whatever `after_action` says, and also runs the button in the "Escape runs" column. So a
  "Back" button there makes Escape go back.
- Dialogs do not stack. A new one replaces the old one. "Back" must open the previous page itself.
- Opened from the pause screen, a dialog returns to the pause screen when it closes, also after a teleport.
- The warning sign beside the title is always there. It lets players leave the server; do not try to hide it.

## Layout

Sizes are GUI pixels: window size divided by GUI scale. 1280x720 at scale 3 gives 427x240. The smallest GUI is 320x240.

- Header and footer take 33 each (footer 5 without `exit_action`). That leaves 174 for content at 240; more scrolls.
- Body, inputs and the buttons of list types are all in the scrolling part. Footer: `yes`/`no`, `action`, `exit_action`.
  Put the button that must be visible in the footer, or keep the page short.
- Heights: text line 9 plus 8 per message, button 20 (rows 2 apart), checkbox 17, slider and option 20, text field 20
  (plus 13 for its label), multiline 9 per line + 8. Elements are 10 apart.
- Keep widths at 310 or less, and a row of buttons (`columns * width + 2 * (columns - 1)`) at 320 or less.
- The character counter of a multiline field is drawn below it, over the next element. Put that field last.
- The body starts at y 63 when it is 172 px high or less (144 with a footer). Taller pages start higher, depending on the window.
- Without a skin, text sits on the blurred world without a panel. Use light colours and few of them.
- Longer languages wrap earlier. Check each language in the game.

## Paper Dialog API

Available since 1.21.7, still marked experimental: isolate it in one class.
[Official guide](https://docs.papermc.io/paper/dev/dialogs/). Compiled against `paper-api:1.21.11-R0.1-SNAPSHOT` and used by a player
without rights. A form without a skin:

```java
Dialog form = Dialog.create(f -> f.empty()
    .base(DialogBase.builder(Component.text("Garden name"))
        .pause(false).afterAction(DialogBase.DialogAfterAction.NONE)
        .inputs(List.of(DialogInput.text("name", Component.text("Name")).maxLength(16).build()))
        .build())
    .type(DialogType.multiAction(List.of(
        ActionButton.builder(Component.text("Save")).action(DialogAction.customClick(Key.key("garden", "save"), null)).build(),
        ActionButton.builder(Component.text("Cancel")).action(DialogAction.customClick(Key.key("garden", "cancel"), null)).build()), null, 2)));
player.showDialog(form);

@EventHandler
public void onClick(PlayerCustomClickEvent event) {
    if (!(event.getCommonConnection() instanceof PlayerGameConnection game)) return;
    Player player = game.getPlayer();
    if (!event.getIdentifier().equals(Key.key("garden", "save")) || !open.remove(player.getUniqueId())) return;   // open: who has the form
    DialogResponseView view = event.getDialogResponseView();
    String name = view == null ? null : view.getText("name"); // also getBoolean, getFloat; null when missing
    // check the value, apply, then showDialog(...) or closeDialog()
}
```

A skinned page from `dialog_kit.py`: put `paper/<lang>/<page>.json` into the plugin's resources, set the live texts, build with the same API.

```java
JsonObject file = JsonParser.parseReader(reader).getAsJsonObject(), page = file.getAsJsonObject("dialog").deepCopy();
for (var live : file.getAsJsonObject("live").entrySet())            // element id -> {"skin": path, "plain": path}
    for (JsonElement path : live.getValue().getAsJsonObject().asMap().values())
        find(page, path.getAsString()).addProperty("text", values.getOrDefault(live.getKey(), ""));   // plain text: player input is safe
Component title = GsonComponentSerializer.gson().deserializeFromTree(page.get("title"));

static JsonObject find(JsonElement at, String path) {               // body[0].contents.with[1].extra[3]
    for (String step : path.split("\\.")) {
        int bracket = step.indexOf('[');
        at = at.getAsJsonObject().get(bracket < 0 ? step : step.substring(0, bracket));
        if (bracket >= 0) at = at.getAsJsonArray().get(Integer.parseInt(step.substring(bracket + 1, step.length() - 1)));
    }
    return at.getAsJsonObject();
}
```

Then `DialogBody.plainMessage(text, width)` per body entry (keep the width: the layout depends on it), `ActionButton.builder(label).width(w)` per
button with `customClick(Key.key(id), null)`, inputs through `DialogInput`. Component fields `fallback`, `font` and `shadow_color` survive the
serializer. Item bodies need an `ItemStack` with the `custom_model_data` component from the JSON.

- JSON to API: `dynamic/custom` = `customClick(key, additions)`, `dynamic/run_command` = `commandTemplate`,
  any click event = `staticAction(ClickEvent)`.
- A client can send any id and payload (up to about 32 KB) at any time. Remember who has the form open, drop everything
  else, and check length, characters and ranges. Build text with `Component.text`, never by parsing player input.
- `closeDialog()` is `/dialog clear`: it cannot close the waiting screen.
- Callbacks (`customClick(callback, options)`) expire and have a use limit; fixed keys do not.
- Registering in the bootstrap phase (`RegistryEvents.DIALOG`) gives a dialog an id that tags and commands can use.

## 26.x

Read from the 26.4.1 client, not played: the same five types, inputs, actions, fields, defaults and limits, and the
waiting screen still ignores `dialog clear`. The data format is 129, so `pack.mcmeta` needs a wider range.

## Pitfalls that happened

| Symptom | Cause and fix |
|---|---|
| Edited dialog looks the same after `/reload` | Restart the world, or design with inline or storage pages |
| Click seems to hang for 5 seconds | `wait_for_response` without a new dialog |
| "Coins: " with no number | Unresolved score component; patch the text |
| Buy buttons below the edge | More than 174 px of content; shorten rows, move the details to tooltips |
| Right click on the NPC does nothing | Survival and adventure players reach entities at 3 blocks. Tested from 4.2 |
| Player asked to confirm every click | The button runs an operator command |
| Settings page scrambles its command | Template inside a macro line |
| Server does not start after an edit | One dialog with a missing or wrong field; read the registry error in the log |
| Letters typed into a digits-only field | The client shows the "invalid command" screen; name the rule in the label |

NPC click without a plugin: an `interaction` entity plus an advancement with the trigger
`minecraft:player_interacted_with_entity` and entity `nbt` `{Tags:["my.npc"]}`. The reward function revokes the
advancement and opens the page. A `mannequin` with `profile: {texture: "minecraft:entity/player/slim/efe", model: "slim"}`
gives the NPC a body from a skin that every client has.

## Test recipe

1. `python3 scripts/dialog_validator.py <pack folder, zip or dialog.json>`: 0 errors, and explain every warning.
2. Start the server and read the log. One broken dialog file stops the whole server: "Errors in registry minecraft:dialog"
   names the file and the missing field.
3. Remove your operator rights and use adventure mode. Click every button with the mouse, then press Escape on every page.
4. Open the menu by command, from the pause screen, with G and from the NPC.
5. Type the triggers by hand: too early, too far away, without money, with numbers out of range, twice.
6. Fill every input with its smallest and largest value; put quotes, `$(x)`, `\` and a line break in text fields.
7. Look at every page in every language at 1280x720 with GUI scale 3.
