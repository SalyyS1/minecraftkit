# Without Studio: the game is made here, a key brings it to Roblox

Read this on Linux, on a weak computer, or when Studio cannot be installed. With Studio: `studio.md`. The files are the same, so the road can change at any time.

## What works without anything

No account, no Studio, no key:

| Wish | Command |
|---|---|
| See the world | `rbx look`: pictures of the first view, of all marked views, from above |
| Walk through it | `rbx walk`: the world in the browser |
| Have it played | `rbx play`: newcomers with a clock, a cheater, somebody who comes back |
| Know whether it is good | `rbx check` |
| Pictures for the store | `rbx ship pictures` |

Not possible this way, and this must be said: how it feels in the hand, how it runs on a real phone, how it looks to the last detail in the real engine.

## With a key: Roblox itself runs the game

Two things are needed: an account (`account.md`, from Vietnam `vietnam.md`) and one empty private game on Roblox.

### Step 1: the empty game

Best, once, on any Windows or Mac computer, also a borrowed one: Studio > Baseplate > File > Save to Roblox. Afterwards Studio is not needed any more.
Without any such computer: `rbx cloud new "Name"`, after step 2 with a key that has the right "new". Roblox marks this call as experimental (`cloud.new-game`), and nobody at the kit has tried it with a real key.

### Step 2: the key

A key is a kind of password for programs. It can only do what was ticked when it was made.

`rbx cloud key --open` prints the address of the form with the right boxes ticked, makes an empty file and opens it. The person:

1. opens the address, signs in, sees the form. Every box can be read there. The kit asks for no box that it does not need, and it spends no Robux.
2. chooses **only this one game** where the form asks for an experience. "Restrict by Experience" stays on.
3. gives it a name, for example RBXKit, presses "Save & Generate key", then the copy button. It is shown only this once.
4. pastes it into the file that is open (`roblox-key.txt` in the folder `.rbxkit` of the user, outside of every project), saves, closes.
5. says "done". **Never pastes it into the chat.**

`rbx cloud` then says whether Roblox accepts the key and what it may do. It changes nothing.

The kit never prints the key, never takes it from the command line, and looks whether it has slipped into the project. If it was seen by anybody: press Regenerate in the form.
A key that is not used for 60 days expires (`key.unused-days`).

### Step 3: tell the kit which game

Creator Hub (https://create.roblox.com/dashboard/creations): point at the game, three dots, Copy Universe ID. Then `rbx cloud game NUMBER`. The address of the page of the place works, too.
This one is the **test game**. It stays private for ever. The real game comes later: `rbx cloud game NUMBER --live`.

### Step 4: save, run, play

| Command | What happens | Who sees it |
|---|---|---|
| `rbx cloud save` | Sends `out/NAME.rbxl` as a saved version | nobody (`cloud.save-is-private`) |
| `rbx cloud run` | Loads this version in the real engine, loads all shared modules, looks for ground under the start, prints the log | nobody |
| `rbx cloud run tests/mine.luau` | Runs an own script there | nobody |
| `rbx publish --test` | Puts it into the private test game, after a yes | only the owner of the game |

A version that is only saved cannot be played. To play it in the Roblox app it has to be published into the **private** game: `rbx publish --test`. That opens it to nobody.

The person then opens the page of the game (Creator Hub, three dots, Copy URL), signed in with the same account, and presses play, on the computer or on the phone.
From Vietnam that page did not open on 23 December 2026 (`vietnam.pages-tried`).

## What the real engine tells, and what not

In the cloud nothing falls, no script of the game starts by itself, there is no player and no picture (`cloud.run-no-physics`). It proves that the place loads and the code is accepted by the real engine. It does not prove that the game is fun.

| Limit | |
|---|---|
| New scripts a minute | 5 (`cloud.run-per-minute`) |
| Length of one run | 5 minutes (`cloud.run-minutes`) |
| Size of a place | 100 MB (`cloud.place-mb`) |
| Uploads a minute | 120 (`cloud.save-per-minute`) |

When Roblox says "too many requests", the kit waits as long as the answer asks for (`cloud.wait`).

Five kinds of objects are not renewed by an upload, among them unions and SurfaceAppearance (`cloud.not-updated`). The worlds of this kit do not use them. `rbx publish` warns when a foreign model brought one in.

## When something does not work

| The kit says | What it means |
|---|---|
| "Roblox does not accept the key" | Wrong, switched off or expired. Look at the form, make a new one |
| "The key may not do this here" | A box is missing, or another game was chosen. The sentence names the right |
| "Roblox does not find the game" | It was the number of the place, not of the game: Copy **Universe** ID |
| "something else holds the place" | It is open in Studio with Team Create. Close it there |
| "There is no connection to Roblox" | The assistant may sit in a closed room without internet. Ask the person to allow it |
| "Scripts there work with their real saved data" | This game is open to players. Use the private one |

## Back to an older version

`rbx cloud versions` lists them, `rbx cloud back 7` makes version 7 the newest again. It is not live by that (`release.restore-is-not-live`). For the real game use `rbx publish --copy NUMBER`: it brings back a copy from this computer.
