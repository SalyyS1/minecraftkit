# The Roblox account: making it, protecting it, using it to release a game

Read this when the person has no account yet, when something about the account is in the way, or before the first release.
From Vietnam read `vietnam.md` as well, before anybody signs in anywhere.

Words in `backticks` with a point are facts in `data/platform-rules.json`: value, page, day read, how sure. `rbx ship rules account` shows them.
Rules change every month. This page was written on 23 December 2026 and is no legal advice.

## Say this first

**Nobody needs an account to build a game.** `rbx new`, `rbx make`, `rbx check`, `rbx play`, `rbx look` and `rbx walk` work without one, and without Studio.
The account is needed for three things only: opening the game in Studio, trying it in the Roblox app, letting others play.

Never ask for a password, a birthday, a document, a code from an SMS or a key in the chat. If the person writes one of these into the chat, say so at once: "Please change it now, a chat is kept."

## Four questions, one after the other

Ask them in the language of the person. "I do not know" is a good answer: then look together.

1. Do you have a Roblox account already? Since when?
2. In which country do you live, and in which country was the account made?
3. Are you 18 or older? (Yes or no is enough.)
4. Did the account pass an age check, by face or with a document?

| Answer | What follows |
|---|---|
| No account | Next part, "Making the account" |
| Lives in Vietnam, or the account was used in the app "Roblox VN" | `vietnam.md` first |
| Below 13 | Building and playing alone is fine. The check with a document starts at 13 (`account.id-age`). Parents decide the rest |
| 13 to 17 | The check by face is enough for a release, also for all ages (`account.adult-needs-id`) |
| 18 or older | The check by face or with a document for players of 16 and older. For players of all ages an identity document is required (`account.adult-needs-id`) |

## Making the account

The official way (`vietnam.sign-up-page`): the person opens https://www.roblox.com/CreateAccount in a browser, on his own computer, with his own connection.

- The true birthday. A false one comes back at the age check, and the payout form takes only the real legal name (`money.payout-real-name`).
- An e-mail address that will still exist in five years. Not one of a school or a company.
- A user name without the real name and without the year of birth. It can be seen by everybody.
- A password that is used nowhere else, kept in a password manager.
- One account for one person. Never a bought, borrowed or shared one. Whoever sold it can take it back, and the game goes with it.

Then, on the same day:

1. Confirm the e-mail address.
2. Two-step login, in the settings of the account under Security, best with an authenticator app (help page for the browser: https://en.help.roblox.com/hc/en-us/articles/212459863). Write the recovery codes on paper. It is required for a game open to all ages (`account.two-step`) and is the best protection for everybody else.
3. Settings > Account Info: look whether an age check is offered below the birthday (`account.id-where`). Take it when it is there. Without it no game can be released (`account.age-check`).
4. Wait two days. A younger account cannot release anything (`account.age-days`).
5. Open https://create.roblox.com/settings/eligibility/publishing-permissions (`account.eligibility-page`) and read out what stands there.

`rbx ship` keeps the answers as yes or no: `rbx ship age --done`, `rbx ship twostep --done`. Nothing personal is written down.

## Thieves

Makers of games lose their accounts every day, mostly in one of these ways:

| How it runs | What the person does |
|---|---|
| "I want to buy your game. Transfer it first, the money comes afterwards" | Never transfer first. Roblox does not undo it |
| "Somebody sells your game, look here", a link to a chat server that asks for a "verification" | Close it. Sign in only on roblox.com and create.roblox.com, typed by hand |
| "Look at my picture, try my game", a file from a stranger | Do not open it. Place files of strangers are no exception |
| "Paste this into the browser console" | It hands over the login. Never |
| "Give me the cookie, then the tool works" | The login cookie (`.ROBLOSECURITY`) is the account. No honest tool wants it. RBXKit refuses it in every form |
| Free Robux, visits, likes, votes | Always false, and against the rules |

Extensions of the browser that promise something for Roblox see everything in the browser. Best is none at all.

## The key for programs

A key (API key) lets the kit do a few chosen things without the password: save versions, run tests, publish after a yes. How it is made: `without-studio.md`.

- It belongs to a person, not to a group (`key.user-not-group`), and is as good as a password (`key.is-password`).
- It lies in one file outside of the project, or in the variable `ROBLOX_API_KEY`. Never in the project, never in the chat.
- Unused for 60 days it expires by itself (`key.unused-days`).
- Lost, or seen by somebody? Open the form, press Regenerate. The old one is dead at once.

## A game together: a group

- A group costs 100 Robux (`group.price`). Its owner must meet all conditions for the release himself (`group.owner-conditions`).
- Give each member only the rights he needs. Everybody who may publish can also destroy.
- When partners quarrel, Roblox does not help (`group.no-help-in-conflict`). Write down beforehand, in two sentences: who owns the game, how is the money shared.
- A game can be moved to a group later. That closes it to the public until it is released again (`group.transfer-closes`), and it cannot move again for 30 days (`group.transfer-wait`). So decide it before the release.

## Money, in one honest paragraph

The smallest payout is 30,000 earned Robux (`money.payout-least`), worth about 114 dollars (`money.payout-rate`), at 13 years or older (`money.payout-age`), once a month (`money.payout-month`), under the real legal name. A first game is not an income. Tax is a question for a tax adviser in the person's country.
