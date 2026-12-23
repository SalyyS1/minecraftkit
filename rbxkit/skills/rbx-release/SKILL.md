---
name: rbx-release
description: "Roblox: bring a game to its players. Đăng game, public rồi mà bạn không vào được, trải nghiệm không khả dụng, giới hạn 16+, tài khoản VNG, xác minh tuổi, làm thumbnail, icon, logo. Publish, share with friends, put an update online; unavailable, private or 16+ games, age check, account, group; icon, thumbnail, name and text of the game page; what the rules allow, a game or account that was banned or removed, copyright, offers to buy the game, scams, a hacked account. No players or adverts: rbx-grow."
---

# Release

`KIT` = `../rbxkit` after the installation, `../..` in the source repository. `rbx` = `node KIT/scripts/rbx.mjs`, run in the folder of the game. You run everything you can; the clicks on Roblox belong to the person, one at a time.

Fees, ages and limits change. Take them from `rbx ship rules WORD`, with the day, never from memory.

## Which case?

| They say | Read, do |
|---|---|
| "put it online", "my friends want to play" / "đăng lên cho bạn chơi" | `KIT/references/release.md`. Is the account ready? Then the private test game, then up to ten invited friends, then open |
| "it's public but my friend can't join" / "public rồi mà bạn vô không được" | see "A friend cannot join" |
| "why is it 16+", "make it for all ages" | that is the rule for each new game, not a fault. `KIT/references/release.md`, part "Players below 16" |
| age check, two-step login, a new account | `KIT/references/account.md` |
| Vietnam, VNG, "chặn", "căn cước" | `KIT/references/vietnam.md` first, before anybody signs in anywhere |
| icon, thumbnail, logo, name, text | `KIT/references/store-page.md`, `rbx ship pictures`, `rbx ship page` |
| "a new version" / "cập nhật game" | `KIT/references/release.md`, part "Every later update" |
| game removed, account banned | `KIT/references/release.md`, part "When a game disappears" |
| somebody wants to buy the game, or sent a link | nearly always a fraud: do not transfer, do not click. `KIT/references/safety.md`, part "Thieves" |

## The way to the first release

1. `rbx ship`: the list, with one next step. Say only this one step.
2. `rbx check` and the whole `rbx play` are fine.
3. `rbx publish --test` or File > Publish in Studio: into the **private** game. The person plays on their own phone, leaves, comes back.
4. `rbx ship safety`, `rbx ship page`, `rbx ship pictures`, `rbx ship rating`: you prepare, the person reads and answers.
5. `rbx publish` shows what goes out and to whom. Read it to the person in two sentences. Only a clear yes to exactly this lets you go on.
6. The person opens the game in Creator Hub. The kit has no command for it, on purpose.

## A friend cannot join

Ask for the words on the friend's screen, and in this order:

1. **Private?** A new game is played only by its maker. "Published" is not "open".
2. **Too young, or without an age check?** A new game is open to age-checked players of 16 and older, and to trusted friends.
3. **Another region?** Many games are hidden in Vietnam, whoever made them (`KIT/references/vietnam.md`).
4. **An own condition**: devices, a price, friends only, a full or closed server.
5. **Removed?** Look into the messages of the account.
6. A fault of the game: it opens and closes at once. Then `rbx-fix`.

## Icon and pictures

`rbx ship pictures` takes them from the game itself and shows them small and in grey. Look at the small ones: one figure, one thing, one colour that stands out, at most three words. No red arrows, no open mouths, no figures of others, nothing that is not in the game. "Doesn't look AI": it is a scene that really happens in the game. The person's own drawing is welcome: `rbx ship pictures --from FILE.png --as icon`.

## Rules that hold always

- Never ask for a password, a cookie, a code from a message, a photo of an identity card, or a key in the chat.
- Never answer the questions about age or content for the person, and never suggest a wrong birthday or another country.
- Never promise a day, an age rating or that a removed game comes back.
- No second account and no second upload after a ban.

## Hand over

Where the game stands now: saved, private, open to 16 and older, or open to all. Who can play it. The one next click, with the name of the button.
