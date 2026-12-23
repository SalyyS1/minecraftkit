# The page in the store: name, text, icon, pictures, film

Read this when the page is made or changed. Commands: `rbx ship page`, `rbx ship pictures`, `rbx ship film`. Rules and words lie in `data/store-page.json`, numbers in `data/platform-rules.json`.

**The one question behind everything:** would somebody who saw only this be disappointed after one minute? People who leave in the first minute count against the game (`found.leave-soon`). A true, plain page beats a loud one.

## Name

- Two to four words that say what one does or where one is: "Lantern Keepers", "Tiny Fishing Town". Easy to say to a friend, easy to type.
- Not: Roblox or Blox, names of games, films, brands and figures, promises of Robux or gifts (`page.no-gifts`), the word hangout (`rating.hangout-word`), a tag in brackets without a real event, `+1`.
- Repeating words can lower a game (`page.name-no-repeat`), and renaming makes it harder to find (`page.name-steady`). So decide it before the release.
- Say it aloud to somebody who grew up with English. Has it a second meaning?

`rbx ship page` checks all of this. What it cannot know: whether another game has this name already. The person types it into the search of Roblox once.

## Text

1,000 characters fit (`page.text-characters`); only the first 160 are shown in search and on phones (`page.text-first`).

1. One sentence: what one does. "Light the lanterns of a sunken town before the tide comes back."
2. One sentence: what is different here.
3. Three short lines: a thing to do, a thing to reach, alone or with friends.

No praise, no list of keys, no hashtags, no "welcome to". Write it from the words of the person in GAME.md, then let him say what is not true. English first; Roblox translates the texts of a game between 18 languages (`page.languages`).

## Icon and four pictures

`rbx ship pictures` makes them from the game itself, in about a minute, without Studio: it looks for landmark, start, coins, shop and goal, puts figures into the world, finds a camera with a free view and light on the faces.

| Picture | What it promises | What is in it |
|---|---|---|
| icon, 512 x 512 | the feeling | one face, large, with the thing of the game, on a calm ground |
| place | here I want to be | the landmark and the way to it, one small figure from behind |
| action | this is what I will do | the main action, near, a little from below |
| friends | we will laugh here | three figures close together |
| reward | this I want to reach | the best thing, somebody looks up at it |

Then work like a photographer, three rounds:

1. `rbx ship pictures --quick`. Open `release/pictures/sheet.jpg` **with your own eyes**: all pictures large, small and in grey.
2. Name the weakest one and why. Change only that in `release/shots.json`:
   - `eye`, `look`: places in the world (the numbers of `rbx look` and of the marks). `fov` 40 to 65: smaller is calmer and flatter.
   - `people`: `at`, `turn` (0 looks along -z), `pose` (stand, walk, run, jump, reach, cheer, wave, laugh, point, hold, show, wonder, sit, sneak, swing), `look` (sun, sea, berry, leaf, plum, night), `face` (smile, laugh, wow, brave, scared), `mirror`.
   - `hold`: `{ "tag": "Coin", "size": 1.7 }` or `{ "name": "Lantern" }`: a thing of the game in the hand.
   - `blur` 0 to 1 for what lies far behind, `exposure` in steps of light, `lamps` false when the photo light at night is not wanted.
   - For the icon also `back`, `glow` and `line` (colours) and `far` (how near).
3. `rbx ship pictures --quick --only action`, look again. At the end once without `--quick` in full size.

A picture from Studio or from a real round: `rbx ship pictures --from FILE.png --as action`. It is cut to 16:9, measured, and laid beside the others.

**Look for these things yourself**, no program sees them: is the face the brightest or the darkest spot? Can one say in three words what happens? Is there something in the lowest part, which the number of players covers (`page.bottom-covered`)? Is everything in the picture really in the game (`page.true`)?

**Never** (`page.never-shown`): weapons pointed at anybody, a crosshair, much blood, wounds and organs, toilets, gambling, weapons in schools, "50 % off", "free UGC". Also for a horror game: fear shows in a face and a light, not in a wound.

`rbx ship pictures --send` uploads them after a yes and sets icon and thumbnails. Without a key: Creator Hub > the game > Configurations > Places > the start place > Icon, and Thumbnails. Then the person switches 2 to 5 of them to Active on the tab Home Page (`page.pictures-active`): several different ones brought 8.5 % more real plays in tests of Roblox (`page.pictures-gain`). Without an own thumbnail the home page does not recommend a game at all (`page.picture-needed`).

## Film

`rbx ship film` writes the list of shots: 20 seconds, the best moment first. The person records it during a test in Studio (Left Shift + P frees the camera) or on the phone. Three uploads a month are free (`page.video-month`). Real play only, no voice, no song with words (`page.video-no-voice`), no advertising words (`page.video-no-claims`).

## Genre

`release/page.json` names the genre for this kind of game; the person sets it in Creator Hub > the game > Publish settings > Game details. It can be changed once in 30 days (`page.genre-days`). A wrong genre brings the wrong people, who leave.

## When to change something

Not every week. Change pictures together with an update, and only one thing at a time, so that `rbx numbers` can say what helped. A better picture on a game that people leave only brings more people who leave.
