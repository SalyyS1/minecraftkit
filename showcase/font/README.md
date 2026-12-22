# Moc, a pixel font

Original letters for Minecraft and for everything around it: Latin with all 134 Vietnamese letters, signs and arrows, 338 characters in all. Four cuts: `text` (7 pixels high), `bold`, `display` (14 pixels) and `heavy` for one big word.

Accents are built, not stretched. A mark never makes a letter wider, so words stay together, and the hat and the tone never touch.

## In the game (Java 1.21.11, no mod)

- `moc-everywhere.zip`: a resource pack that changes the normal font: chat, menus, signs, scoreboard. Characters that Moc does not have still come from the game.
- `moc-extra.zip`: the normal font stays. Use the cuts where you want them:

```
/tellraw @a {text:"Chào mừng đến Phố Đèn Lồng",font:"moc:text",color:"gold"}
/title @a title {text:"ĐẤU TRƯỜNG",font:"moc:bold"}
```

The game draws a title four times and a subtitle twice as large as chat. `bold` is enough there; `display` and `heavy` are for dialogs, holograms (text displays) and signs of a menu.

Both packs hold the four fonts. To put them into your own pack, copy the folder `assets/moc`.

## In other programs

`fonts/*.ttf` for picture editors, Figma or a website. One pixel is a 16th of the size for `text` and `bold`, a 32nd for `display` and `heavy`. Use 16, 32, 48 ... and switch smoothing off, then every edge is sharp.

## Change it

The drawings are in `data/pixel-font/moc.json` of the repository, one line per letter. `python3 scripts/pixel_font.py sheet all.png` shows all of them.

Licence: CC BY-NC 4.0 with an additional permission for servers, see LICENSE-ASSETS. Servers with a shop may use it. Do not sell the files.
