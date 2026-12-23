# The website of RBXKit

`node site/make.mjs OUT` writes the whole site into OUT in less than a second: English at the root, Vietnamese under `vi/`. It needs Node and nothing else, no internet. The folder is served at `https://salyys1.github.io/minecraftkit/roblox/` beside the site of MCKit. This folder is not part of the npm package.

| Where | What |
|---|---|
| `pages/` | the words of every page, English and Vietnamese side by side; `_shows.mjs` holds the working pieces |
| `lists.mjs` | everything that is listed, read out of the files of the kit. Nothing is typed in twice |
| `words/vi/` | Vietnamese for these lists. Each sentence knows the English one it was written for: `node site/words/strings.mjs` says what is missing or old |
| `live/` | what runs in the browser: the island, the effects, the turntable, search. It uses the kit's own renderer and synthesiser |
| `worlds/` | makes the live worlds. They hold only shapes of our own (`shapes.mjs`), because free packs may only be used on Roblox |
| `ready/` | what needs Lune or a browser to be made: worlds, pictures, the walk of a newcomer. Copied as it is |
| `learn/` | films and open works, taken out of the research notes by `take.mjs` |
| `work/` | tools for the pictures (Python with Pillow and Playwright), by hand |

Something new in the kit? Pieces: `node site/prepare.mjs WORK pieces`, then `things` and `camera`, then `python3 site/work/pictures.py WORK things`. Then write the Vietnamese (`node site/words/strings.mjs --todo FOLDER`, `--take FOLDER`). `node tests/run.mjs site` says what is still missing.

`index.html?still` does not run by itself: tests step the island with `island.step(seconds)` and `island.draw()`. `?detail=0` to `2` chooses how fine it is drawn.
