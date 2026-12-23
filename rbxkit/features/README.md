# Ready features

`rbx add ID` puts one of these folders into a game: it copies the files, hangs them into the start order, the messages and the save, and names every new file and line. `rbx undo` takes the whole step back. `shop/` is the example to copy from.

```
features/ID/
  feature.json      what it is, and where it is hung in
  files/            lies exactly as in a project: files/src/ServerScriptService/Services/Shop.luau ...
```

A feature is complete: rules as plain functions in `Shared/Rules`, numbers in `Shared/Config`, things and texts in `Shared/Content`, a service with `start()`, a screen or controller with `start()`, and a test in `tests/` that plays the rules without Roblox. It uses the modules of the core (`rbx parts` lists them) instead of writing money, saving or windows again.

## feature.json

| Field | What it does | Example |
|---|---|---|
| `title`, `say` | name and one sentence for the list | `"Shop"`, `"a stall where players buy boots ..."` |
| `needs` | ids of core modules it uses; a project with an older kit gets a clear sentence instead of a broken game | `["wallet", "shop"]` |
| `server` | services, in this order behind the others in `Main.server.luau` | `["Shop"]` |
| `client` | screens and controllers for `Main.client.luau` | `["Screens/Shop"]` |
| `messages` | entries of `Shared/Messages.luau`: the text of the entry, and a remark | `{ "buy": ["{ from = \"client\", rate = 4, args = { Net.id(24) } }", "..."] }` |
| `data` | fields of the save in `Data/Template.luau`: start value and a remark | `{ "things": ["{} :: { [string]: boolean }", "what was bought"] }` |
| `money` | money the server knows, in `Services/Data.luau`, with the most a player can hold | `{ "coins": "1_000_000_000" }` |
| `shares` | fields of `data` and `money` it may share with others when they exist already | `["coins"]` |
| `buttons` | buttons of the HUD: the name of the window, and the rest of the entry | `{ "Shop": "icon = \"shop\", key = \"B\"" }` |
| `after` | what a machine cannot decide, one sentence each | `["World: put a stall where people pass. ..."]` |

## Rules

- Nothing is overwritten. When a file, a message, a service or a field of that name exists, `rbx add` stops before the first change and says what is in the way.
- The device of a player sends wishes, never results: an id, never a price or an amount he got. Everything is looked up on the server.
- `{{title}}` in a file becomes the name of the game. Nothing else is filled in.
- Texts for players in English, in `Shared/Content`, short enough for a phone.

## Try a new one

```
rbx new "Try" --folder try-shop
cd try-shop
rbx add shop --dry        what would happen
rbx add shop
rbx make
rbx check
rbx play --fast
rbx add shop              has to refuse the second time
rbx undo                  has to leave nothing behind
```

`node tests/run.mjs tools-new` does the same for `shop` and stops when a line is missing.
