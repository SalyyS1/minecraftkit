--!strict
-- @part skin | the six ways a window, a button and a plate can be built; the style names one of them | needs interface-core
--
-- shape.skin in styles/<id>/ui.json picks the skin. What each function gets and must return:
--   button(base, color, height)  round(base, color, size)   -> { content, text, outline?, paint(color), down(is), over(is) }
--   window(frame, title, icon?)                             -> { body, close = { at, anchor, kind } }
--   plate(frame)  banner(frame, color)  tab(base, chosen)   -> { text, outline? }
--   track(frame, color)                                     -> { fill, text, outline? }
--   card(frame, color?, bay?)  field(frame)                       -> nothing
-- "text" is the colour of words on it, "outline" the colour of a line around these words.

local Core = require("./Core")

local ALL: { [string]: any } = {
	toy = require("./Skins/Toy"),
	wood = require("./Skins/Wood"),
	banner = require("./Skins/Banner"),
	note = require("./Skins/Note"),
	slant = require("./Skins/Slant"),
	panel = require("./Skins/Panel"),
}

local Skins = {}

function Skins.now(): any
	local name = Core.style.shape.skin
	return ALL[name] or error(`There is no skin "{name}": toy, wood, banner, note, slant or panel.`, 2)
end

return Skins
