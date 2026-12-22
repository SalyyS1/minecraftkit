# Craft Check: made with care, not generated

Read this before you show or publish anything people look at: textures, menus, models, maps, a store page, a readme.
Players and buyers rarely object to a tool. They object to work nobody looked at. The list below is what they name, most often first.

## Before you start

- Choose one light, one pixel size, one outline rule and three to five ramps for the whole job. Write them down and pass them to every part.
- Take names, signs and stories from this server and its players. If a sentence would fit any other server, it says nothing.
- Leave quiet areas. Detail works only next to something plain.

## Pixels

| Rule | Value | Tool |
|---|---|---|
| One pixel size | the picture shrinks to its drawn size without loss; interface art is drawn 1:1 with interface pixels | `pixel_lint.py`: scaled, mixed, density |
| Few colours | icon of 9 px: 3 to 6; item of 16 px: 6 to 16; no two that nobody can tell apart | colours |
| Clear steps | six steps per material at most, dark ones turn towards blue or purple, light ones towards yellow | smooth, dull |
| Clusters | under 10% lone pixels; each one is an eye, a rivet or a glint | noise |
| One light | items and interface from the top left, creatures from the top and front; never bright in the middle and dark all round | pillow |
| Hard rims | alpha is 0 or 255, except glass, glow and shadow | soft |
| Readable words | 4.5 to 1 against the ground in every state, hover too: `pack_art.contrast`, `pack_art.readable` | eye |
| Shadows on words | only for light words on dark ground; on paper they double every letter | eye |
| Letters | two styles per screen: one for titles, one for text; Vietnamese through `pixel_font.py`, whose marks keep the word together | eye |
| Large words | a font drawn large (`--cut display`, `heavy`), never a small one enlarged | mixed |

```bash
python3 scripts/pixel_lint.py PACK --sheet worst.png      # then open worst.png and look
```

The numbers ask for a second look. Sand may be noisy, glass may be soft.

## Interface

- Text keeps two pixels from frames, rivets and other text. Test with the longest Vietnamese label and a six-digit price.
- No number or word inside a slot the cursor can cover.
- First line: the name. Last line: what a click does. The same corner closes every window.
- Health, food and mana can be read in half a second, with sun behind them and at night. Ornament stays at the rim.
- An effect on the screen or on the ground takes less than a fifth of the view. A floor warning has a strong edge and a faint fill.

## Models and motion

- Fewest parts that give the shape. No faces inside each other, no light painted against the light of the game.
- Squint: one main shape must remain. If gold lines, cracks and moss shout everywhere, remove two of them.
- Motion has a start, a hit and an exit. Hold before the hit, move fast through it, settle after it. Even speed looks like a machine.
- The creature must not vanish into its background: check it on light, dark and its own arena.

## Maps

- Houses stand on the ground, never overlap, and a path leads to each door.
- No two neighbours are copies. One material family per quarter, one to three landmarks that people remember.
- No empty or sealed rooms where players can go. A hint in a story leads to something.
- Step back 25 blocks: door, windows and roof still read. If not, remove detail.
- Mirror only a formal building. Towns grow unevenly.

## Pages, readmes, store listings

- The cover is a picture of the thing itself, from the game or rendered from the real files. Never a picture from an image model: Modrinth, BuiltByBit and Planet Minecraft restrict or refuse them, and buyers take one as proof that the rest is careless.
- Every feature and number on the page was seen working. Say what was not tested and what does not work.
- No emoji on headings, no row of badges, no "powerful, seamless, stunning", no invented reviews or player counts.
- A trailer shows captured game footage within the first ten seconds.

**Say how it was made.** Sites have rules on work made with an assistant: some want a label, some refuse kinds of content, and they change. Read the page of the site on the day you publish, tell the user what it asks, and fill it in truthfully. Never write "no AI" on work you made, and never make up sketches or history as proof.
[Modrinth](https://modrinth.com/legal/rules), [BuiltByBit](https://builtbybit.com/help/users/policies/acceptable-use/), [Planet Minecraft](https://www.planetminecraft.com/rules/).

## The last look

1. Open the real picture at real size, not the code.
2. Ask of any pixel, block or sentence: why is this here? Remove what has no answer.
3. Name the three weakest spots. Repair them. Look again.
4. Show the user the picture, and say in one line what you would still improve.
