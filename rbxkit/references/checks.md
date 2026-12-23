# What rbx check says, and the repair

`rbx check` is the one command that says whether a game may be called good. Run it after every change that you want to show, and before every "done". It takes a few seconds.

| Command | What it does |
|---|---|
| `rbx check` | everything. Exit code 0 only when nothing has to be repaired and nothing was left out; 1 = something is bad; 2 = something could not be checked |
| `rbx check --fast` | code, safety and texts, after each small change. Never enough for "done" |
| `rbx check --only parts,phone` | some rows, or whole groups: code, safety, place, looks, phone, rules, english, cards |
| `rbx check FILE.rbxm` | a model or place of somebody else, before it comes into the game |
| `rbx check FILE.rbxl --mine` | the person's own game, made in Studio without the kit: what to repair, and in which order. The first line says which of the two readings was used |
| `rbx check --about ParticleEmitter.Rate` | looks a name of the engine up: does it exist, which kind, which default, what is the new name |
| `rbx check --renew` | fetches the newest list of the engine from Roblox, at most once a week |
| `rbx check --json` | the same as one JSON object; `out/report.json` keeps the last result with all places of each finding |

**States.** `ok`: looked at, nothing found. `bad`: repair it, the game is not good before. `look`: it may be meant so; look at it once, then repair it or say why it is right. `skipped`: it did not run. Skipped never counts as ok: the last line then says that the game may not be called good. The name of a folder is never the reason: blanks and letters as in `Nguyễn An` are fine, on Windows too.

**Saying that something is right.** Only after you have looked. Behind the line, or on the line above: `-- check: degrees is fine, the wheel counts in whole turns`. For the whole game in `rbxkit.json`: `"accepted": { "silence": "the owner wants a silent museum" }`; one kind of the world check alone: `"world-check:flicker": "..."`. Without a reason it does not count. Findings about keys and foreign code (`bad` in secrets and foreign) cannot be accepted, only repaired. Settings for lute in a `.config.luau` do not count here. Never accept something to make the row green: the person reads the list too.

**What the check cannot see.** Whether the game is fun, whether it is beautiful, whether a rule of the game is fair, how fast it runs on a real phone. For that: `rbx play`, `rbx look`, and ten minutes on the oldest phone in the house.

Find a message: `grep "loose-part" references/checks.md`. The name of the rule stands in `out/report.json` as `rule`.

## Code

Row `types`: luau-lsp with the types of Roblox. Row `names`: the rules of Roblox itself (Lute), or selene where Lute has no version. Row `habits`: what no other checker sees. Row `wiring`: names that must fit together. Row `tests`: the game's own tests in `tests`, run by Lune. Row `dates`: things that end on a fixed day.

| Rule | What it means | Repair |
|---|---|---|
| `syntax` | Roblox cannot read the file, so nothing in it runs | Look at the line and the one before: a missing `end`, `)`, `,` or quote. `pcall(...) :: (boolean, any)` is no Luau: write the type behind each name. "BOM" or "UTF-16": Windows PowerShell wrote the file; save it as UTF-8 without BOM |
| `type` | The value has another kind than this line needs. "Can be missing here" means nil | `local root = character:FindFirstChild("HumanoidRootPart")` then `if root then ... end`. Never hide it with `:: any` |
| `strict` | The file is not checked strictly, so most mistakes stay silent | `{ "languageMode": "strict" }` in `.luaurc`; take `--!nocheck` and `--!nonstrict` out |
| `lint` | Legal, but nearly always a slip: code after `return`, a condition that stands twice | Read the line again and say what is meant |
| `engine-name` | The engine has no such class, property, method, event or enum item | Take the word after "is meant"; else `rbx check --about ClassName`. Never guess |
| `engine-use` | The engine refuses the call or gives nonsense: `Color3.new(255, 0, 0)`, `UDim2.new(0.5, 0.5)`, `part.Destroy()` | `Color3.fromRGB(255, 0, 0)`, `UDim2.fromScale(0.5, 0.5)`, `part:Destroy()` |
| `engine-old` | Roblox marks it as old | Take the new name in the message, for example `LoadCharacterAsync` |
| `engine-hint` | It works, Roblox advises another way, for example a connection that is made inside a loop | Follow it when you touch the line anyway |
| `tween-name` | A tween names a property that the thing does not have, or one that cannot be moved. It stops with an error in the running game | Correct the word. A Model cannot be tweened: tween a `CFrameValue` and call `model:PivotTo(value.Value)` on its change |
| `property-name` | `UI.make("Frame", { BackgroundColour3 = ... })`: the engine refuses the word when the thing is made | Correct the word |
| `degrees` | `CFrame.Angles`, `math.sin` and their like count in radians. 90 is fourteen turns | `CFrame.Angles(0, math.rad(90), 0)` |
| `radians` | `Orientation`, `Rotation`, `FieldOfView` and their like count in degrees | `part.Orientation = Vector3.new(0, 90, 0)` |
| `saved-position` | A world script writes `Position` or `Orientation` into a file. The engine never reads them there: the part lands at 0, 0, 0 | `part.CFrame = CFrame.new(x, y, z) * CFrame.Angles(0, math.rad(turn), 0)` |
| `old-wait` | `wait`, `spawn`, `delay` are old, late, and swallow errors | `task.wait`, `task.spawn`, `task.delay` |
| `place-only` | Scripts may not write this property, the line stops with an error | Set it in `default.project.json`, then `rbx make` |
| `old-input` | `ContextActionService` is being replaced | `Controls.bind(name, keys, button, handler)` of the kit, or an `InputAction` with one `InputBinding` for keyboard, gamepad and touch |
| `touch-guess` | `TouchEnabled` and its sisters say what is built in, not what is in use | `UserInputService.PreferredInput == Enum.PreferredInput.Touch`, and listen to its change |
| `avatar-joint` | From 18 February 2027 avatars have no `Motor6D` any more | Pose with `AnimationConstraint.Transform`, look and point with `IKControl`. Own rigs may keep `Motor6D` |
| `old-mover` | `BodyVelocity` and its family are old | `LinearVelocity`, `AlignPosition`, `AlignOrientation`, `VectorForce`, `AngularVelocity`, each with an `Attachment` |
| `old-sound` | `Sound` is discouraged for new games | `Sounds.play(name, where)` of the kit, or `AudioPlayer`, `Wire`, `AudioEmitter` |
| `wrong-place` | The script lies where it never runs, or where players can read it | Server: `src/ServerScriptService`. Players' side: `src/ReplicatedStorage/Client`, named `.client.luau` |
| `runs-twice` | A client script in StarterPlayer, StarterGui or StarterPack runs in the folder and in the copy | One `Main.client.luau` in `ReplicatedStorage/Client`; everything else is a module with `start()` |
| `server-tween` | Every step of a tween on the server is sent to every player | Set an attribute or send a message; the players' side tweens. Lifts that carry players may stay: say so in the line |
| `freeze` | `while true do` without any waiting stops the whole game | `task.wait(1)` in the loop, or an event |
| `endless-wait` | `repeat task.wait() until player.Character` waits for ever when the player leaves | `until player.Character or not player.Parent`, or count the seconds |
| `always-same` | `a and false or b` is always `b` | `if a then false else b` |
| `double-key` | The same key stands twice in a table, the later one wins | Keep one |
| `late-players` | Players who came before the line ran are never greeted | `for _, player in Players:GetPlayers() do greet(player) end` after the connection |
| `no-pcall` | A call to a server of Roblox fails now and then and takes the whole function with it | `local ok, answer = pcall(function() return store:GetAsync(key) end)`; for saves use `PlayerData` |
| `save-by-name` | Names change: the save is lost or goes to somebody else | `"User_" .. player.UserId` |
| `failed-load` | Roblox did not answer while the player joined, the script took 0, and this 0 is saved over the real number when the player leaves. The usual reason for "I lost my coins" | Remember who was loaded and save only those: `if ok then loaded[player] = true end`, later `if loaded[player] then ... end`. `PlayerData` does it. More: `saving.md` |
| `no-last-save` | Players are saved by hand, but only when they leave. When the server closes, nobody has time for that | `game:BindToClose(function() ... end)` that saves everybody who is still there. `PlayerData` does it |
| `kit-changed` | A file copied from the kit was changed by hand and will be replaced | Move the change into a file of your own; what the kit lacks, wrap it |
| `message-unknown` | The list of messages has no such name | Add it to `Shared/Messages.luau`, or correct the word |
| `message-direction` | `from = "client"` is sent by players and heard by the server, `from = "server"` the other way | Turn it round, or make a second message |
| `message-count` | More or fewer values than `args` allows: the message is thrown away without a word for the player | Make `args` and the line fit |
| `message-deaf` | Sent, but nobody listens | `Messages.name:listen(...)` on the other side |
| `message-idle` | In the list, but never used | Remove it |
| `name-nowhere` | `WaitForChild("Buton")` waits for ever: nothing in the place and no script makes a thing of that name | Correct the word, or make the thing. A thing that may be missing: `WaitForChild(name, 5)` and look at the answer |
| `feel-name` | The kit has no effect, sound, figure or movement of this name | The word after "Did you mean"; all names: `rbx effects`, `rbx sounds` |
| `tag-nowhere` | A script asks for things with a tag that nothing carries | `w:mark("Coin", { ... })` in the world script, or correct the tag |
| `mark-deaf` | A coin, checkpoint, trap, bounce pad, belt, goal or stall stands in the world, and nothing that runs listens to its tag | Start its module (`Touch.on`, `Touch.traps`, `Checkpoints.start`, `Movers.start`), or take the mark out of the world. Ready arrangements bring such marks along |
| `attribute-nowhere` | A script waits for an attribute that nobody writes; big and small letters count | Correct the word on one of the two sides |
| `own-test` | A test of the game fails: a rule gives another result than its author wrote down | Repair the rule. Change the test only when the rule was changed on purpose, and say so |
| `ending` | Roblox has announced a day for the end of this | Repair it before that day; the message has the new way, `out/report.json` the link |
| `ended` | That day is over | Repair it now |

## Safety

Everything that comes from a player's device can be forged. The kit's `Net` checks kind, number, speed and sender's presence; it cannot know whether this player may do this now.

| Rule | Why it is dangerous | Repair |
|---|---|---|
| `raw-remote` | A `RemoteEvent` made by hand has no check and no limit | A line in `Shared/Messages.luau`, then `Messages.name:listen(function(player, ...) ... end)` |
| `sender-ignored` | The function never looks at `player`: one player can act for all | Use the first value; check that the thing belongs to him and that he stands near it |
| `player-says-price` | A price, reward or damage arrives from the player | He sends an id; the server looks up the number: `local price = Goods[id].price` |
| `player-picks-code` | `local act = Actions[name]` and then `act(player)`: he chooses which function runs | `Net.oneOf("jump", "wave")` in the list, or `if name == "jump" then ... end` |
| `player-loads-code` | A value from a player goes into `require` | Never. Choose from a table of modules on the server |
| `passed-on` | What one player sends arrives at all others as it came | Send an id and look the text or thing up on the server |
| `unchecked-number` | The number may be a fraction, negative, endless or NaN | `Net.whole(1, 99)`; without Net: `typeof(n) == "number" and n % 1 == 0 and n >= 1 and n <= 99` |
| `no-rate` | More than 60 messages a second and player are allowed | `rate = 4` for buttons, 20 for aiming |
| `no-args` | `Net.any()` lets a player send anything | Name the kind: `Net.id(24)`, `Net.whole(1, 99)`, `Net.object("Part")` |
| `client-invoke` | The server waits for an answer that a cheater never gives | Send a message, go on, let the player send one back |
| `wide-search` | A name from the player is searched in the whole game | Search in the one folder that holds the allowed things |
| `secret` | A key stands in a file. Counts as stolen | Delete it, make a new one on the page of the service, keep it in Creator Hub, Secrets, and read it with `HttpService:GetSecret(name)` |
| `webhook` | Anybody who reads the address can write into the channel; players' data may not leave Roblox | Delete the webhook there, make a new one, keep it in the Secrets |
| `login-cookie` | It is the login of a Roblox account | Delete it, log out of all other sessions, change the password. The kit never needs it |
| `load-by-number` | `require` with a number runs code that its owner can change tonight | Read the module and copy what you need into an own file, or drop it |
| `hidden-code` | Text in number codes, backwards or with unreadable names: the dress of back doors | Do not run it. Delete the script, take another model |
| `code-from-text` | `loadstring` and `getfenv` run or change code out of sight | Write a module |
| `odd-letters` | Letters that cannot be seen or that turn the line around | Write the line again by hand |
| `far-code` | Code behind 150 blanks or 60 empty lines, where nobody looks | Read it. Delete it when it is not yours |
| `foreign-address` | The game talks to a computer outside of Roblox | Name the owner and the reason in the line, or remove it |
| `plugin-code` | Code for Studio inside a game. This is how viruses arrive | Delete it |
| `script-in-model` | A script came with a model and stands in none of your files | Read it. Delete it when the model works without it, else write it anew as an own file |
| `extra-admin` | Admin modules of others write to all players and often load code by number | `Commands` of the kit, for the owner only |

## The place

These rows read the finished file as it lies on the disk. Studio and Rojo stay silent about most of it.

| Rule | What it means | Repair |
|---|---|---|
| `unknown-class` | Studio drops the class with everything inside | Correct `$className` or the world script |
| `unknown-property` | The setting is ignored | Correct the word, `rbx check --about Class` |
| `never-read` | `Position` or `Orientation` without `CFrame` in a file: the part lands at 0, 0, 0 | Write `CFrame`. In a project file it is a list of 12 numbers |
| `wrong-item` | The number belongs to no item of the enum | Write the name of the item |
| `stale-place` | Files were changed after the last `rbx make`: you look at an old game | `rbx make` |
| `broken-place` | The file cannot be read | `rbx make`, and look at what it says |
| `too-large` | Above 100 MB Roblox refuses the place | Take uploaded data, big meshes and unions out of it |
| `setting` | A file without this setting gets the oldest default of the engine | Copy the JSON of the message into `default.project.json`; the template of the kit has all of them |
| `setting-advice` | New places made in Studio have it | The same, or say why not |
| `loose-part` | Neither anchored nor joined: it falls when the game starts | `Anchored = true`, or a `WeldConstraint`. Meant to roll: attribute `Loose = true` on the part |
| `huge-part` | Longer than 2,048 studs: Roblox cuts it | Several parts, or terrain |
| `no-frame` | The part has no place in the file | Give it a `CFrame` |
| `same-place` | Two equal parts in one place flicker | Remove one |
| `same-plane` | Two faces of different looks lie in one plane and flicker | Move one by 0.05 studs, or make one a little smaller |
| `below-floor` | Below `FallenPartsDestroyHeight` (-500) players die | Move it up, or set the height lower |
| `no-spawn` | No `SpawnLocation` | `w:spawn{ x = 3, z = 92, turn = 180 }` |
| `blocked-spawn` | A part stands where players appear | Keep 6 studs free above the spawn |
| `never-runs` | A LocalScript outside of the players' folders, a server script outside of ServerScriptService | Move it as the message says |
| `public-server-code` | A module that uses the data store lies where players can read it | Move it to `ServerScriptService` |
| `script-on-part` | Scripts on parts run once for each copy and nobody finds them again | A tag on the part, one service that serves the tag |
| `empty-script` | Empty or switched off | Remove it |
| `asset-uncredited` | An upload that stands neither in `CREDITS.md` nor in `assets.json`. It shows only in games of its owner, or when he opened it for all | Write number, maker, licence, date; or use `rbxasset://`, built-in materials and fonts |
| `mesh-nowhere` | A file that no Roblox has (`rbxasset://rbxkit/...`): the piece is there and nobody sees it | Take a piece with a number, or leave it to the kit: it then stands there made of parts |
| `silent-sound` | Sounds of the kit that exist only as a recipe until somebody uploads them | `rbx sounds --files`, upload with the account that owns the game, write the numbers where the message says |
| `unheard-sound` | Free sounds of the Creator Store were chosen by name and length; nobody has heard them in this game | Ask the person to play once in Studio with the sound on. Fits: `"accepted": { "unheard-sound": "heard on ..." }` |
| `asset-list` | An entry of `assets.json` that will not work or may not be used: no number yet, no owner, no licence, a licence that forbids games that earn money, an author who is not named | What the message says. Upload with the account that owns the game; "own" for own work |

## Looks

These rows count signs that players know from cheap games. The limits come from finished official templates and stand in `data/cheap-signs.json`. A green row proves no beauty. Look at the pictures.

| Rule | What players see | Repair |
|---|---|---|
| `default-light` | The grey noon of a new empty place | `w:mood("golden")`, then change OutdoorAmbient, ColorShift_Top and the sky |
| `brown-air` | Dirty glass in front of the world | `Atmosphere` with own `Color` and `Decay`, close to the sky |
| `no-air` | A big world that looks like a small toy | `Atmosphere` with `Density` 0.3 to 0.4 |
| `world-check` | What the world kit found while it walked around every piece: things that float or sink, bare walls, faces that flicker | The message has the line for the world script; all of them stand in the file world-check.json in `gen` |
| `npc-nobody` | A mark with the tag `Npc` whose Id is in no list: the place stays empty without a word | An Id from `People.names()`, or give `People.start` the new person |
| `baseplate` | The grey plate | Remove it; end the world with water, hills or walls |
| `too-much-glow` | Neon everywhere, so nothing is important | Only lamps, danger and goals glow |
| `grey-left` | Grey plastic, the colour of untouched parts | A colour of the style and a material for each part |
| `too-many-colours` | Six and more families of colour | One main colour, a second one, one strong one for things one plays with |
| `invented-names` | Every board has a name of its own, names like `TrimNorth`, rows like `Plank_0` to `Plank_39`, one prefix before everything, words of programmers or of the kit. In most finished games 30 to 100 of 100 plain parts are simply called Part | Leave pieces nobody looks for at `Part`, `Wedge`, `MeshPart`. A plain word only for what a script or a person needs: `Door`, `Handle`, `Light`; models: `House`, `Old Tree`. More in [names.md](names.md) |
| `all-straight` | Everything at 0 or 90 degrees | Turn nature freely, loose things by 3 to 12 degrees |
| `same-copies` | The same tree seventy times | Size 5 to 15 % different, turned, another shade |
| `lamp-without-lamp` | Light out of nowhere | A small Neon part, a flame or a window beside each light |
| `default-sparkles` | The white stars of an untouched emitter | `Effects.play(...)` of the kit; else own picture, fade in and out, a burst in place of a stream |
| `linear-motion` | Even movements that feel dead | `TweenInfo.new(0.2, Enum.EasingStyle.Quint, Enum.EasingDirection.Out)`; Back for rewards |
| `silence` | No sound at all | A sound for pressing, winning, losing, doors, and a quiet one of the place |
| `default-interface` | Windows in the first font with the old border | `UI.window`, `UI.button` of the kit; else one font, one corner size, one set of colours, `BorderSizePixel = 0` |
| `violet-and-emoji` | The mark of generated pages | Colours out of the world of the game, real icons |
| `small-text` | Nobody can read it on a phone | `TextSize` 14 or more; `TextScaled` with a `UITextSizeConstraint` of 12 to 40 |
| `small-button` | A thumb misses it | 44 pixels or more in both directions |
| `common-title` | `[UPD]`, Simulator, Tycoon | Two to four words that say what one does |
| `window-fault` | In a window of the game something is cut off, too small, hidden, uneven, or two things are green | `rbx screens NAME` shows it. The row names window, size of the glass and place |
| `window-question` | Numbers cannot decide it: a note ends in dots, a word stands off its middle | Look at the picture, then decide |

## Phone

| Rule | What it means | Repair |
|---|---|---|
| `budget` | An estimate from the file: draw calls and triangles in the fullest view, shadows, particle streams, pictures, figures, size. The row names the three best savings | [performance.md](performance.md) |

## Rules of Roblox

Words, dates and links stand in `data/limits.json`, conditions for publishing and prices in `data/platform-rules.json`. When a rule matters for money or for the account, open the link and read the page as it is today.

| Rule | What Roblox says | Repair |
|---|---|---|
| `title` | Not the name Roblox nor one that sounds like it in a title | Another title |
| `brand` | Names and figures of others need their permission, also in free games | An own name with a place, a person or a habit in it |
| `chance` | Chance for Robux, also for coins that are sold for Robux: every outcome with its percentage before the purchase, and PolicyService for each player | `chance = true` in the product, `paid = true` in the set of `Loot`; show the lines of `Loot.show(player, name)` before the button |
| `trade` | Some players may not trade what was paid for | `Trade.start({ paid = true, ... })`: then the kit asks for both |
| `no-receipt` | A product is offered and nobody hands it out | `Purchases.start({ products = ..., give = ... })` |
| `two-receipts` | Only one place may handle receipts | Keep `Purchases` of the kit |
| `price-text` | Prices differ by country and for Plus members | The price that `GetProductInfoAsync` gives, or no number |
| `likes` | "5,000 likes for a code": a script cannot see it | Codes without a condition |
| `gambling` | Playable gambling is forbidden, also with play money | Take it out |
| `own-chat` | Talk between players only through TextChatService | A `TextChannel` in `TextChatService`: Roblox filters and shows it. For fixed calls such as "help" send ids |
| `unfiltered-text` | Text of a player that others see: filtered, once a minute | `local shown = TextFilter.shareAsync(player, text)` and show only `shown` |
| `outside-link` | Links to Discord, YouTube and the like only on the page of the game | Remove it |
| `age` | It raises the age, or the questionnaire asks for it: blood, casino, alcohol, frights, places to hang out, free drawing, AI figures | Decide it with the owner, then answer the questionnaire truthfully |
| `never-allowed` | Drugs, tobacco, swearing, real tragedies and politicians, collecting for charity | Take it out |

## English

The texts of the game: on screens, signs, prompts, in tables of items. `rbx check --only english` reads them all in a moment.

| Rule | What it means | Repair |
|---|---|---|
| `placeholder` | "Button", "Label", "TODO", lorem ipsum | Write the real text |
| `typo` | A spelling mistake, or `a` before a vowel | The word in the message |
| `double-word` | "the the" | Remove one |
| `mixed-language` | A text in Vietnamese or another language in a game that speaks English | Translate it. Other languages belong into the translation table; when the game really speaks more, name them in `rbxkit.json`: `"languages": ["en", "vi"]` |
| `dash` | Long dashes and stars are read as machine-written | Comma, full stop or a new line |
| `generic-name` | "Epic Sword", "Zone 2" | A name that could only be in this game |
| `long-number` | 1250000 digit by digit | `Format.short(coins)` gives 1.25M; `UI.counter` does it by itself |
| `long-text` | More than 32 words at once | One verb and one arrow; at most 12 words |
| `shouting` | "NEW BOATS!!!" | One exclamation mark is enough |

## Cards

Only for a game with a folder `cards`; an older game hears nothing of it. The way with cards stands in `factory.md`, the same findings come from `rbx cards`. It counts and compares. Whether a reason is good, eyes must say.

| Rule | What it means | Repair |
|---|---|---|
| `card-unreadable` | A card is not valid JSON | A comma or a bracket too many or too few |
| `heart-open` | The rule has no answer yet, or place, owner or trouble is missing | The three answers of the rule first; `rbx games KIND` helps to find them |
| `noun-nowhere` | The sentence of the game speaks of a thing that has no card and does not stand in the place. Before the action was played this is only a `look` | Make the card, or say in the sentence what is really there |
| `card-empty` | A field nobody has answered | Answer it, or drop the thing |
| `card-extra` | A field nobody reads: a biography, a grade, a reason beside a number that does not exist | Take it out. A number a script needs belongs into the table of the card |
| `card-needs` | A need without a card, more than three, or two cards that only hold each other | Needs go one way, down to the rule. `rule` and `friend` are always there |
| `says-nothing` | "Without it the game would feel less alive" | What does the player lose: a decision, a way, or something he has to know? |
| `same-loss` | Two things of one kind do one job | Drop one, or give it a job of its own |
| `foe-open` | The opponent lacks what its kind needs: a hunter for example senses, reach, speed, what stops it, what happens to who is caught | Fill the field; `rbx cards new foe NAME --as hunter` shows the questions |
| `ability-open` | It costs nothing, nothing is seen or heard when it works or fails, or players cannot get out of the way in time | A price one can see in the world is better than a waiting time |
| `player-text` | Too long for a phone, a number typed by hand, or "studs", "percent", "cooldown" | Numbers from the table: `{cost.0.seconds}` |
| `needs-friend` | The wish says "with my friends", and one can do everything alone | One thing that takes two, with `friend` in its needs |
| `no-reward` | The first set has no action, or gives nothing for it | `pays` or `gives` in the table of a foe or a thing |
| `too-early` | A second set was written before anybody said "again" to the action | Let the person play it. Then `- action: ...` under Shown in PROGRESS.md |
| `rule-untried` | Nobody has let a test player ignore the rule, or numbers have changed since | `rbx cards rule` |
| `rule-not-needed` | Whoever ignores the rule comes more than two thirds of the way | Less of what is scarce, or a punishment that comes earlier |
| `card-nowhere` | A person, thing or place is called finished, and nothing in the game has this name | Make it with this name, or write into `make` what is missing |
| `thing-no-card` | Somebody or something in the place can be used and has no card | Give it one, or take it out |
| `stand-in` | Cards with something in `make` | Finish it. A release waits for it |
