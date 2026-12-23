# Luau and the engine as they are today (engine 0.751, December 2026)

What you remember about Roblox is probably older than this page. Three habits keep the code right:

1. **Look a name up before you write it.** `rbx check --about ParticleEmitter` lists what it has, `rbx check --about Part.Colour` says which word is meant. The list is the engine's own (`data/api/engine.json`).
2. **Let the check read it.** `rbx check --fast` after each small change.
3. **Trust the page, not the memory.** Every official page can be read as text: put `.md` behind the address, for example `https://create.roblox.com/docs/effects/particle-emitters.md`.

## The language

| Now | Before |
|---|---|
| `--!strict` in line 1; types behind names: `function buy(player: Player, id: string): boolean` | no types |
| `if ready then "Go" else "Wait"` as a value | `ready and "Go" or "Wait"`, which is wrong as soon as the middle is `false` or `nil` |
| `` `{name} has {coins} coins` `` | `name .. " has " .. coins .. " coins"` |
| `for id, item in Items do` | `for id, item in pairs(Items) do` still works |
| `count += 1`, `continue`, `7 // 2` | `count = count + 1` |
| `task.wait`, `task.spawn`, `task.delay`, `task.defer` | `wait`, `spawn`, `delay` |
| `require("@game/ReplicatedStorage/Shared/Config/Coins")`, beside it `require("./Coins")` | `require(game.ReplicatedStorage.Shared.Config.Coins)` still works, but not in tests outside of Roblox |
| `table.freeze({ ... })` for lists nobody may change | |
| `@native` above a function that calculates much | |

`if local root = character:FindFirstChild("HumanoidRootPart") then` and `while local` work on Roblox since 6 October 2026. **Not in this project**: Lune 0.11.2, which makes the world and runs the tests, cannot read them. Write the two lines: `local root = ...` and `if root then`.

A cast takes one type: `x :: number`. For two values write the types behind the names: `local ok: boolean, answer: any = pcall(ask)`.

## What changed in the engine

| Do not write | Write | Since, page |
|---|---|---|
| `ContextActionService:BindAction` | `Controls.bind` of the kit, or `InputAction` with one `InputBinding` for each device in an `InputContext` | 11 June 2026, [input action system](https://create.roblox.com/docs/input/input-action-system) |
| `UserInputService.TouchEnabled` to guess the device | `UserInputService.PreferredInput`, `GuiService.ViewportDisplaySize` | [reference](https://create.roblox.com/docs/reference/engine/classes/UserInputService) |
| `Instance.new("Sound")` in new games | `Sounds.play` of the kit, or `AudioPlayer`, `Wire`, `AudioEmitter` or `AudioDeviceOutput`, heard by an `AudioListener` | [audio objects](https://create.roblox.com/docs/audio/objects) |
| `Motor6D` and `C0` of a player's avatar | `AnimationConstraint.Transform`, `IKControl` | the old way ends on 18 February 2027, [post](https://devforum.roblox.com/t/5011479) |
| `BodyVelocity`, `BodyPosition`, `BodyGyro` | `LinearVelocity`, `AlignPosition`, `AlignOrientation` | [physics](https://create.roblox.com/docs/physics) |
| `Player:LoadCharacter()`, `BadgeService:AwardBadge()`, `MarketplaceService:GetProductInfo()` | the same names with `Async` at the end | 14 January 2026, [post](https://devforum.roblox.com/t/4257585) |
| `MarketplaceService.ProcessReceipt` in new games | `Purchases.start` of the kit, which stands on `MarketplaceService:BindReceiptHandler` | [reference](https://create.roblox.com/docs/reference/engine/classes/MarketplaceService) |
| `Player.Chatted`, `TextChatMessage.Text` | `TextChatCommand` for commands (`Commands` of the kit) | from 1 May 2027 the text is empty, [platform chat](https://create.roblox.com/docs/chat/platform-integrated-chat) |
| the field `ProductId` in the answer of `GetProductInfoAsync` | the number you asked with | from 21 January 2027 it is 0 for assets and passes, [post](https://devforum.roblox.com/t/5027794) |
| starting a round on `Players.PlayerAdded` alone | `Arrivals` of the kit, or `Player.Presence`: `Connected` means he can really play | 14 December 2026, [post](https://devforum.roblox.com/t/5032249) |
| `Lighting.Technology` | `Lighting.LightingStyle` = `Realistic` or `Soft` | [lighting](https://create.roblox.com/docs/environment/lighting) |
| LocalScripts in many places | one `.client.luau` in `ReplicatedStorage/Client`, one `.server.luau` in `ServerScriptService`, everything else modules with `start()` | [script locations](https://create.roblox.com/docs/scripting/locations) |
| `InvokeClient` | a message, and one back | [remote events](https://create.roblox.com/docs/scripting/events/remote) |

## In files, not in Studio

- `Position` and `Orientation` are never read from a file. Write `CFrame`, always.
- `StreamingEnabled`, `SignalBehavior`, `LightingStyle`, `ChatVersion`, `Use2022Materials` and their like cannot be set by a script. They stand in `default.project.json`; a file without them gets the oldest default of the engine. `rbx check --only settings` names what is missing.
- Rojo makes unknown classes without a word; `rbx check --only file` finds them.
- `Player` belongs to the server and the device alike, but attributes that the server sets are seen by everybody. Never put a secret there.

## Mistakes assistants make, measured by Roblox

Roblox tests assistants on small tasks in real places ([OpenGameEval](https://github.com/Roblox/open-game-eval)). The best model of October 2026 solves about half of them at the first try. Why the others fail, and what to do:

| Mistake | Do this |
|---|---|
| Gives up after an empty search | List everything two levels deep, then search again with other words |
| Repairs one door of six | Count first, change all, count again, say the number |
| Changes a thing without looking at it | Read every object and file you are going to change |
| Changes the running game | Change the files, `rbx make`, then look again |
| Moves or renames what others look for | Search for the name in all files first; `rbx check` finds the rest (`name-nowhere`) |
| Takes a clever road | The simple pattern that is tested: the parts of the kit (`rbx parts`) |
| Believes that somebody else does the rest | Play the whole effect: `rbx play` |

## Libraries: names from old texts

| Not any more | Why | Instead |
|---|---|---|
| Knit, AeroGameFramework | archived, hides types | modules with `start()`, `Start.run` |
| ProfileService, DataStore2, Lapis | replaced, or given up | `PlayerData` of the kit (ProfileStore inside) |
| Roact, Rodux, TestEZ, `jsdotlua/react` | archived | `UI` of the kit; `rbx play` and tests in `tests/` |
| BridgeNet2, Red, ByteNet | archived or still | `Net` |
| ZonePlus, RaycastHitbox, FastCast | no care for years | `Zones` of the kit, own short code |
| ReplicaService | replaced | `PlayerData`, `MyData` |
| `require` with a number, modules from the Toolbox | their owner can change them at any time | copy the source, with licence, into `CREDITS.md` and `Libraries/` |

Many copies with famous names lie on GitHub and Wally, some of them with a virus behind the download button. Take nothing from a search result; ask the person first.
