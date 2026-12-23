// Every rule of rbx check: where it belongs, how hard it is, why it matters and what to do.
//   state  bad   it will not work, or it is dangerous, or Roblox forbids it: the game is not good before it is repaired
//          look  it may be meant so: look at it once, repair it or say why it is right
// references/checks.md explains the same rules in a table; a test compares both lists.

// The rows of the report, in this order. group: what --only takes.
export const CHECKS = [
  ["types", "code"], ["names", "code"], ["habits", "code"], ["wiring", "code"], ["tests", "code"], ["dates", "code"],
  ["messages", "safety"], ["secrets", "safety"], ["foreign", "safety"],
  ["file", "place"], ["settings", "place"], ["parts", "place"], ["scripts", "place"], ["assets", "place"],
  ["light", "looks"], ["world", "looks"], ["screens", "looks"], ["windows", "looks"],
  ["phone", "phone"],
  ["brands", "rules"], ["money", "rules"], ["chat", "rules"], ["age", "rules"],
  ["english", "english"],
  ["cards", "cards"],
].map(([name, group]) => ({ name, group }));

export const GROUPS = [...new Set(CHECKS.map((check) => check.group))];
export const FAST = ["code", "safety", "english", "cards"];

const rule = (check, state, why, todo) => ({ check, state, why, do: todo });

export const RULES = {
  // code: types and names, found by luau-lsp, lute lint and selene
  "syntax": rule("types", "bad", "A file that Roblox cannot read does not run at all.", "Repair the line."),
  "type": rule("types", "bad", "The value has not the kind this line needs, so it stops with an error or does the wrong thing.", "Repair the line so that both kinds fit; do not hide it with \":: any\"."),
  "strict": rule("types", "bad", "Without --!strict the type check stays silent about most mistakes of this file.", "Write --!strict into the first line and repair what appears."),
  "lint": rule("types", "look", "This is legal, but nearly always a slip.", "Read the line again and say what is meant."),
  "engine-name": rule("names", "bad", "The engine does not know this name, so the line stops with an error.", "Take the name from the engine list, never from memory."),
  "engine-use": rule("names", "bad", "The engine refuses this call or gives a wrong result.", "Follow the hint of the message."),
  "engine-old": rule("names", "look", "Roblox marks this as old: it gets no care any more and may be gone one day.", "Take the new name."),
  "engine-hint": rule("names", "look", "It works, but Roblox advises another way.", "Follow the hint when you touch the line anyway."),

  // code: habits that the other tools do not see
  "tween-name": rule("habits", "bad", "TweenService stops with an error at this line when the game runs; no other checker sees it.", "Write a property that this thing has and that is a number, colour, size, place or yes/no."),
  "property-name": rule("habits", "bad", "The thing is made at run time, and there the engine refuses the name.", "Take the name from the engine list."),
  "degrees": rule("habits", "bad", "This function counts in radians: 90 means more than fourteen turns.", "Write math.rad(90)."),
  "radians": rule("habits", "bad", "This property counts in degrees: math.rad(90) is only one and a half degrees.", "Write the plain degrees."),
  "saved-position": rule("habits", "bad", "Position and Orientation are never read from a file: the part lands at 0, 0, 0.", "Write CFrame = CFrame.new(x, y, z)."),
  "old-wait": rule("habits", "look", "wait, spawn and delay are old, late by up to a frame or more, and hide errors.", "Write task.wait, task.spawn or task.delay."),
  "place-only": rule("habits", "bad", "Scripts of a game may read this property but not write it; the line stops with an error.", "Set it in default.project.json."),
  "old-input": rule("habits", "look", "ContextActionService is being replaced and does not reach all devices.", "Use Controls.bind of the kit, or an InputAction with one InputBinding for each device."),
  "touch-guess": rule("habits", "look", "Laptops have touch screens and phones have gamepads: the guess shows the wrong buttons.", "Read UserInputService.PreferredInput and listen to its change."),
  "avatar-joint": rule("habits", "bad", "From 18 February 2027 avatars with 15 parts have no Motor6D any more; this code then finds nothing.", "Use AnimationConstraint.Transform, or IKControl for looking and pointing."),
  "old-mover": rule("habits", "look", "This mover is old and behaves differently with today's network rules.", "Use the new mover named in the message."),
  "old-sound": rule("habits", "look", "Roblox advises against Sound for new games: no rooms, no effects, no microphones.", "Use Sounds.play of the kit, or AudioPlayer, Wire and AudioEmitter."),
  "wrong-place": rule("habits", "bad", "A script in this place never runs, or runs where it must not.", "Move the file to the folder named in the message."),
  "runs-twice": rule("habits", "bad", "Roblox copies this folder to every player: the original runs and the copy runs too.", "Keep one client script in ReplicatedStorage/Client."),
  "server-tween": rule("habits", "look", "The server sends every step of the movement to every player: it costs the net and jerks.", "Start the tween on the players' side: an attribute or a message says when."),
  "freeze": rule("habits", "bad", "A loop that never waits stops the whole game.", "Put task.wait() into the loop, or listen to an event."),
  "endless-wait": rule("habits", "look", "When the thing never comes, for example because the player left, this waits for ever.", "Give it an end: count the seconds, or listen to an event."),
  "always-same": rule("habits", "bad", "\"x and false or y\" is always y in Luau.", "Write if x then false else y."),
  "double-key": rule("habits", "bad", "The later one wins without a word, the first one has no effect.", "Keep one."),
  "late-players": rule("habits", "look", "Players who joined before this line ran are never greeted: they have no data, no money, no character.", "Also go through Players:GetPlayers() once."),
  "no-pcall": rule("habits", "look", "This call asks a server of Roblox and fails now and then; without pcall the whole function stops.", "Wrap it in pcall, look at the answer, try again later."),
  "save-by-name": rule("habits", "bad", "Players can change their name: the save is lost, or somebody else gets it.", "Use the number: \"User_\" .. player.UserId."),
  "failed-load": rule("habits", "bad", "One silent moment of Roblox while a player joins, and all he had is gone for good.", "Remember who was loaded (loaded[player] = true only after a load that worked), and save only those. Better: PlayerData of the kit; references/saving.md."),
  "no-last-save": rule("habits", "bad", "When the last player leaves, or Roblox restarts the server, there is no time left for PlayerRemoving: the last minutes are lost.", "game:BindToClose(function() ... end) that saves everybody who is still there and waits for it. PlayerData of the kit does it by itself."),
  "kit-changed": rule("habits", "look", "This file was copied from the kit and changed by hand; the next rbx make or update throws the change away.", "Move the change into a file of your own."),

  // code: things that must fit together
  "message-unknown": rule("wiring", "bad", "The list of messages does not hold this name, so the line stops with an error.", "Add it to Messages.luau or correct the name."),
  "message-direction": rule("wiring", "bad", "This message goes the other way: it is never heard.", "Look at \"from\" in Messages.luau."),
  "message-count": rule("wiring", "bad", "The list allows fewer values than this line uses: the message is dropped, or a value is always empty.", "Make args in Messages.luau and this line fit together."),
  "message-deaf": rule("wiring", "bad", "The message is sent, but nobody listens.", "Listen to it, or remove it."),
  "message-idle": rule("wiring", "look", "Nobody uses this message.", "Remove it from Messages.luau."),
  "name-nowhere": rule("wiring", "bad", "Nothing in the game has this name, so the script waits for ever or finds nothing.", "Correct the name, or make the thing."),
  "feel-name": rule("wiring", "bad", "The kit has no effect, sound or movement of this name, so nothing is seen or heard.", "Take a name from the lists: rbx effects, rbx sounds."),
  "tag-nowhere": rule("wiring", "look", "No part carries this tag and no script gives it: the behaviour never starts.", "Correct the tag, or place a mark that carries it."),
  "mark-deaf": rule("wiring", "bad", "Somebody placed a mark that does something in every game, and this game does nothing with it.", "Start the module that listens to it, or take the mark away."),
  "attribute-nowhere": rule("wiring", "look", "Nobody ever writes this attribute, so it is always empty.", "Correct the name, or set it."),

  // code: the own tests of the game (tests/*.test.luau, run by Lune)
  "own-test": rule("tests", "bad", "A rule of the game gives another result than its author wrote down.", "Repair the rule; only when it was changed on purpose, change the test."),

  // code: things with an end date
  "ending": rule("dates", "look", "Roblox has announced the end of this with a date.", "Change it before the date."),
  "ended": rule("dates", "bad", "Roblox has switched this off.", "Use the way named in the message."),

  // safety: messages from players
  "raw-remote": rule("messages", "bad", "A remote outside of Net has no check and no speed limit: every cheater may send anything, thousands of times.", "Put the message into Messages.luau with Net.define and listen with Messages.name:listen."),
  "sender-ignored": rule("messages", "bad", "Nobody asks who sent this: one player can act for all others.", "Use the first value, the player, and check that the thing belongs to him."),
  "player-says-price": rule("messages", "bad", "A cheater writes his own number here.", "Let the player send only an id; look up price, reward and damage on the server."),
  "player-picks-code": rule("messages", "bad", "The player chooses which function runs.", "Compare the text with a fixed list of allowed names."),
  "player-loads-code": rule("messages", "bad", "The player chooses which code is loaded.", "Never pass a value from a player to require."),
  "passed-on": rule("messages", "look", "What one player sends arrives at all others unchecked: a cheater can make them see or hear anything.", "Send on only what the server knows itself, for example an id from a list."),
  "unchecked-number": rule("messages", "look", "The number can be a fraction, negative, endless or no number at all.", "Take it through Net.whole(1, 99), or check all four."),
  "no-rate": rule("messages", "look", "So many messages a second no human sends; a cheater can keep the server busy with them.", "rate = 4 is enough for buttons, 20 for aiming."),
  "no-args": rule("messages", "bad", "The handler takes values that the list does not check.", "Name a check for each value in args."),
  "client-invoke": rule("messages", "bad", "The server waits for an answer of a player's device, and a cheater never answers.", "Send a message and go on; let the player send a message back."),
  "wide-search": rule("messages", "look", "A name from the player is searched in the whole game: he can reach any object.", "Search only in the folder that holds the allowed things, and check the class."),

  // safety: secrets and foreign code
  "secret": rule("secrets", "bad", "Whoever sees the file can use the key. A key that stood in a file counts as stolen.", "Delete it, make a new key on the page of the service, and keep it in the Secrets of the game (HttpService:GetSecret)."),
  "webhook": rule("secrets", "bad", "Everybody who sees the address can write into that channel, and Roblox forbids sending players' data out.", "Delete the webhook, make a new one, keep it in the Secrets of the game."),
  "login-cookie": rule("secrets", "bad", "This is the login of a Roblox account. Whoever has it owns the account.", "Delete it, log out everywhere, change the password. The kit never needs it."),
  "load-by-number": rule("foreign", "bad", "Whoever owns that number can change the code of your game at any time.", "Read the module, copy what you need into a file of your own, or drop it."),
  "hidden-code": rule("foreign", "bad", "This is how back doors in free models are hidden.", "Do not run it. Delete the script; when it belongs to a model, take another model."),
  "code-from-text": rule("foreign", "bad", "It runs text as code: the usual tool of a back door. Roblox forbids hidden code.", "Write the code as a module."),
  "odd-letters": rule("foreign", "bad", "Letters that look alike or cannot be seen make a line do something else than it shows.", "Write the line again with plain letters."),
  "far-code": rule("foreign", "bad", "Code stands far right or far below, where nobody looks: a hiding place of back doors.", "Read what stands there; delete it when you did not write it."),
  "foreign-address": rule("foreign", "look", "The game sends data to this address or takes orders from it.", "Name who owns it and why the game needs it, or remove it."),
  "plugin-code": rule("foreign", "bad", "Code for a plugin has rights over your whole Studio; in a game it has no use. Viruses arrive this way.", "Delete it."),
  "script-in-model": rule("foreign", "bad", "This script came with a model and stands in none of your files. Free models carry back doors.", "Read it. Delete it when the model works without it; else write it anew as a file of your own."),
  "extra-admin": rule("foreign", "look", "Admin modules of others can write to all players and often load code by number.", "Use Commands of the kit, for the owner only."),

  // place: what the file really holds
  "unknown-class": rule("file", "bad", "Studio drops a class it does not know, with everything inside.", "Correct $className in the project file or the world script."),
  "unknown-property": rule("file", "look", "The engine ignores a setting it does not know.", "Correct the name."),
  "never-read": rule("file", "bad", "The engine never reads this from a file: the value is lost.", "Write CFrame instead of Position and Orientation; set other values from a script."),
  "wrong-item": rule("file", "bad", "The list of the engine has no such item: it falls back to the first one.", "Take a name from the engine list."),
  "stale-place": rule("file", "bad", "You test an old game: the place file is older than your files.", "Run rbx make."),
  "broken-place": rule("file", "bad", "The place cannot be opened.", "Run rbx make again."),
  "too-large": rule("file", "bad", "Roblox refuses a place above this size.", "Remove uploaded data and big meshes from the place."),
  "setting": rule("settings", "bad", "A place made from files gets the old default of the engine when a setting is missing.", "Add it to default.project.json."),
  "setting-advice": rule("settings", "look", "New places made in Studio have this setting.", "Add it to default.project.json, or say why not."),
  "loose-part": rule("parts", "bad", "It is not anchored and joined to nothing: it falls when the game starts.", "Set Anchored = true, or join it with a WeldConstraint."),
  "huge-part": rule("parts", "bad", "Roblox cuts parts at 2,048 studs.", "Use several parts, or terrain."),
  "no-frame": rule("parts", "look", "The part has no place in the file and lies at 0, 0, 0.", "Give it a CFrame."),
  "same-place": rule("parts", "look", "Two parts of the same size at the same place flicker.", "Remove one."),
  "same-plane": rule("parts", "look", "Two faces lie in one plane and flicker when the camera moves.", "Move one of them by 0.05 studs."),
  "below-floor": rule("parts", "look", "Below Workspace.FallenPartsDestroyHeight players die and loose things are deleted.", "Move it up, or lower FallenPartsDestroyHeight."),
  "no-spawn": rule("parts", "bad", "Players start at 0, 100, 0 and fall.", "Place a SpawnLocation, in the world kit: w:spawn{ x, z }."),
  "blocked-spawn": rule("parts", "bad", "A player appears inside this part and is stuck or thrown up.", "Keep 6 studs free above the spawn."),
  "never-runs": rule("scripts", "bad", "Roblox never starts a script in this place.", "Move it: server scripts to ServerScriptService, client scripts to ReplicatedStorage with RunContext Client."),
  "public-server-code": rule("scripts", "look", "Every player can read what lies here, and on his device this code does not work anyway.", "Move it to ServerScriptService."),
  "script-on-part": rule("scripts", "look", "Scripts on parts are hard to find and run once for each copy.", "Give the part a tag and let one service do the work."),
  "empty-script": rule("scripts", "look", "The script is empty or switched off.", "Remove it."),
  "asset-uncredited": rule("assets", "look", "An uploaded thing shows only in games of its owner, or when he has opened it for all; and nobody will know later whose work it is.", "Write number, maker, licence and date into CREDITS.md, or use rbxasset:// and built-in materials."),

  "mesh-nowhere": rule("assets", "bad", "A file of the kit is no file of Roblox: players walk into a house that nobody sees.", "Take a piece with a number (rbx parts --world), or leave the piece to the kit: it then stands there made of parts."),
  "silent-sound": rule("assets", "look", "Where the game wants to tell the player something, he hears nothing.", "rbx sounds --files writes the missing ones as files for the upload."),
  "unheard-sound": rule("assets", "look", "These sounds were chosen by name and length. Whether they fit, only ears can say.", "Play the game once in Studio with the sound on, and exchange what does not fit."),
  "asset-list": rule("assets", "bad", "A picture or sound without number, owner or licence stays empty for players, or brings trouble with the one who made it.", "Complete its entry in assets.json."),

  // looks: the signs of a machine-made game that can be counted (data/cheap-signs.json holds the limits)
  "default-light": rule("light", "look", "The light of a new empty place is the first thing players recognise.", "Take a mood of the kit (w:mood), then change at least OutdoorAmbient, ColorShift_Top and the sky."),
  "brown-air": rule("light", "bad", "The world looks as if seen through dirty glass.", "Give Atmosphere an own Color and Decay, close to the colour of the sky."),
  "no-air": rule("light", "look", "Without haze a big world looks like a small toy.", "Atmosphere with Density 0.3 to 0.4, or fog in the colour of the ground."),
  "world-check": rule("world", "look", "The world kit walks around every piece while it makes the world; what it found is seen by players.", "Repair it in world/make.luau, then rbx make."),
  "npc-nobody": rule("world", "look", "Nobody comes to a mark whose Id no list knows, and the place stays empty without a word.", "Take an Id from People.names(), or give People.start the new person."),
  "baseplate": rule("world", "bad", "The grey plate says: nobody has finished this.", "Remove it; end the world with water, hills or walls."),
  "too-much-glow": rule("world", "look", "When everything glows, nothing is important.", "Only lamps, danger and goals glow."),
  "grey-left": rule("world", "look", "Grey plastic is the colour of things nobody has touched.", "Give every part a colour of the palette and a material."),
  "too-many-colours": rule("world", "look", "Without a plan of colours the picture falls apart.", "One main colour for 60 %, a second for 30 %, one strong colour for things one plays with."),
  "invented-names": rule("world", "look", "Whoever opens the place in Studio does not find his way and cannot go on by hand.", "Leave pieces nobody looks for at Part, Wedge or MeshPart. A plain word only for what a script or a person needs: Door, Handle, Light, Sign."),
  "all-straight": rule("world", "look", "Nothing in a lived-in place stands at exactly 0 or 90 degrees.", "Turn nature freely and loose things by 3 to 12 degrees; walls stay straight."),
  "same-copies": rule("world", "look", "The eye finds equal copies at once.", "Change size by 5 to 15 %, turning and shade a little."),
  "lamp-without-lamp": rule("world", "look", "Light needs a source one can see.", "Put a small Neon part, a flame or a window beside each light, in the same colour."),
  "default-sparkles": rule("world", "look", "The untouched white stars are the picture of every new emitter.", "Another picture, fade in and out, a burst in place of a stream."),
  "linear-motion": rule("world", "look", "Even, slow movements feel dead.", "Give TweenInfo a curve: Quad or Quint Out for arriving, Back Out for rewards, 0.1 to 0.3 s on screens."),
  "silence": rule("world", "look", "A silent game feels unfinished.", "A sound for pressing, winning, losing and doors, and a quiet sound of the place."),
  "default-interface": rule("screens", "look", "Windows that look like a new Studio are not trusted.", "Use the windows of the kit (UI.window), or one font, one corner size, one colour set."),
  "violet-and-emoji": rule("screens", "look", "Violet gradients and emoji are the mark of generated pages.", "Take the colours from the world of the game and real icons."),
  "small-text": rule("screens", "look", "Nobody can read it on a phone.", "At least 14 pixels; TextScaled with a UITextSizeConstraint of 12 to 40."),
  "small-button": rule("screens", "look", "A thumb does not hit it.", "At least 44 pixels in both directions."),
  "window-fault": rule("windows", "bad", "A player cannot read, press or understand something in this window.", "rbx screens NAME shows the picture; then repair the place that is named."),
  "window-question": rule("windows", "look", "Numbers cannot decide it, eyes can.", "rbx screens NAME, and look at the place that is named."),
  "common-title": rule("screens", "look", "Players have seen a thousand titles with [UPD] and Simulator.", "Two to four words that say what one does."),

  // phone
  "budget": rule("phone", "look", "Two of three players sit at an ordinary phone.", "See references/performance.md."),

  // rules of the platform (data/limits.json holds words, dates and links)
  "title": rule("brands", "bad", "Roblox does not allow its name, or one that sounds like it, in the title of a game.", "Choose another title."),
  "brand": rule("brands", "bad", "Names and figures of others need their permission, also when you earn nothing. Repeated cases cost the account.", "Invent an own name."),
  "chance": rule("money", "bad", "Chance for Robux, or for money bought with Robux, needs every outcome with its percentage before the purchase, and PolicyService for each player.", "Show the table from the same list that rolls, and ask Policy before the button appears."),
  "trade": rule("money", "bad", "Some players may not trade things that were paid for; the law of their country decides.", "Ask PolicyService (IsPaidItemTradingAllowed) for both players before the window opens."),
  "no-receipt": rule("money", "bad", "The player pays and gets nothing: nobody handles the receipt.", "Start Purchases of the kit with the list of goods."),
  "two-receipts": rule("money", "bad", "Only the last ProcessReceipt counts; the purchases of the other are lost.", "Keep one, better: Purchases of the kit."),
  "price-text": rule("money", "look", "Prices differ by country and for Plus members; the written number is wrong for many.", "Show the price that GetProductInfoAsync gives."),
  "likes": rule("money", "look", "A script cannot see who liked a game: the promise is false or a bribe.", "Give codes without a condition."),
  "gambling": rule("money", "bad", "Roblox forbids playable gambling, also with play money.", "Take it out, or make it a thing to look at."),
  "own-chat": rule("chat", "bad", "Every talk between players must run through TextChatService. Otherwise Roblox limits all texts of the game or takes it down.", "Use a TextChannel and a TextChannelWindow."),
  "unfiltered-text": rule("chat", "bad", "Text of a player that others can see must be filtered, and changed at most once a minute.", "On the server: TextService:FilterStringAsync, then GetNonChatStringForBroadcastAsync, and 60 seconds between two changes."),
  "outside-link": rule("chat", "bad", "Links and invitations to places outside of Roblox are allowed only on the page of the game.", "Remove it; use the social links of the game page."),
  "age": rule("age", "look", "This raises the age from which people may play, or must be named in the questionnaire.", "Decide it with the owner, then answer the questionnaire truthfully."),
  "never-allowed": rule("age", "bad", "Roblox does not allow this at any age.", "Take it out."),

  // English
  "placeholder": rule("english", "bad", "The player reads a text that somebody forgot.", "Write the real text."),
  "typo": rule("english", "bad", "A spelling mistake makes the whole game look careless.", "Correct the word."),
  "double-word": rule("english", "look", "The same word stands twice.", "Remove one."),
  "mixed-language": rule("english", "bad", "The game speaks English first; this text does not.", "Translate it, and keep other languages in the translation table."),
  "dash": rule("english", "look", "Long dashes and stars are read as machine-written.", "Use a comma, a full stop or a new line."),
  "generic-name": rule("english", "look", "Everybody has this name. It says nothing about your game.", "Give it a name with a place, a person or a habit in it."),
  "long-number": rule("english", "look", "Nobody reads 1250000 on a phone.", "Show 1.2M; Format.short or UI.counter of the kit do it."),
  "long-text": rule("english", "look", "Players do not read long texts, least on a phone.", "One verb and one arrow; at most 12 words."),
  "shouting": rule("english", "look", "Praise and exclamation marks sound like an advertisement.", "Say what the thing does."),

  // the cards of the game (cards/), read by scripts/lib/cards. A project without this folder hears nothing of them
  "card-unreadable": rule("cards", "bad", "A card that cannot be read counts for nothing, and the game gets no table from it.", "Look for a comma or a bracket too many or too few."),
  "heart-open": rule("cards", "bad", "Without the heart nobody can say what belongs to this game and what does not.", "Answer the question in cards/heart.json."),
  "noun-nowhere": rule("cards", "bad", "What the player does every ten seconds needs exactly these things.", "Make a card for it, or say in the sentence what is really there."),
  "card-empty": rule("cards", "bad", "Every field is read by somebody: the list, the maker of the pictures, the game.", "Fill it, or drop the thing: what cannot be answered is not made."),
  "card-extra": rule("cards", "look", "What nobody reads is wrong after a week and nobody notices.", "Take it out, or put it into the table of the game when a script needs it."),
  "card-needs": rule("cards", "bad", "Needs lead one way from each thing down to the rule; what hangs on nothing has no purpose.", "Correct the names in \"needs\"."),
  "says-nothing": rule("cards", "bad", "This is the sentence by which a thing is kept or dropped.", "Name the decision, the way or the knowledge that the player loses."),
  "same-loss": rule("cards", "look", "Two things with one job: one of them is too many.", "Drop one, or give it a job of its own."),
  "foe-open": rule("cards", "bad", "An opponent is fair when all of this is known before it is made.", "Fill the field in the table \"foe\"."),
  "ability-open": rule("cards", "bad", "An ability needs a moment, a price and an answer that everybody sees.", "Fill the table \"ability\"."),
  "player-text": rule("cards", "look", "On a phone nobody reads more than this.", "Say it shorter."),
  "needs-friend": rule("cards", "bad", "If one can do everything alone, a friend is only another figure on the same map.", "Make one thing that takes two, and write \"friend\" into its needs."),
  "no-reward": rule("cards", "bad", "Action, answer and reward belong together: without the last one nobody goes on.", "Say what he gets: \"pays\" or \"gives\" in the table of a foe or a thing."),
  "too-early": rule("cards", "bad", "Everything that was thought out before the action was fun is thrown away when it is not.", "Let the person play it first. Then write \"- action: ...\" under Shown in PROGRESS.md, or drop the later sets."),
  "rule-untried": rule("cards", "bad", "This test is worth more than all others: a rule one can ignore is no game.", "A test player ignores the rule and another one keeps it: rbx cards rule --help."),
  "rule-not-needed": rule("cards", "bad", "Then everything around the rule is decoration.", "Make fewer of what is scarce, or make the punishment come earlier, and try again."),
  "card-nowhere": rule("cards", "bad", "It was planned and called finished, but no player will ever meet it.", "Make it with this name, or write into \"make\" what is missing."),
  "thing-no-card": rule("cards", "look", "Somebody will press it and ask what it is for.", "Give it a card (rbx cards new), or take it out."),
  "stand-in": rule("cards", "look", "It blocks the release, so that nothing half finished goes out.", "Make it, then empty \"make\" of the card."),
};

for (const [id, one] of Object.entries(RULES)) {
  one.id = id;
  one.group = CHECKS.find((check) => check.name === one.check).group;
}

// Makes one finding. more: { say, file, line, do, state, check }
export function finding(id, more) {
  const from = RULES[id];
  if (!from) throw new Error(`There is no rule "${id}".`);
  const given = Object.fromEntries(Object.entries(more).filter(([, value]) => value !== undefined));
  return { rule: id, check: from.check, state: from.state, why: from.why, do: from.do, file: null, line: null, ...given };
}
