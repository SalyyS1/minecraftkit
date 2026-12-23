--!strict
-- @part skin | the six ways a window, a button and a plate can be built; the style names one of them | needs interface-core
--
-- shape.skin in styles/<id>/ui.json picks the skin. The order of a window is the same in all of them (Interface/Layout and Windows
-- set the places); a skin only says of what it is made. What each function gets and must return:
--   window(frame, title, icon?)             -> { head }    the ground, and the title in the upper Core.HEAD units; head = { text, ground } for the money beside it
--   button(base, color, height)             -> { content, text, outline?, offText?, paint(color, off), down(is), over(is) }
--   round(base, color, size)                -> the same and { whole } when the word stands inside, { a, b } for the picture, { label, tag } for the word below
--   place(under, { chosen, locked, bay, color }) -> { text, soft, a?, b? }     the ground of one thing in a list: bay is how high its picture is
--   shelf(row)                              what a row of things stands on; a skin may leave it out
--   part(line)                              between the list and the chosen thing
--   card(frame, color?, bay?)  field(frame)  face(frame)  panel(frame)  knob(frame)     -> nothing
--   plate(frame)  banner(frame, color, large?)  tab(base, chosen)  name(frame)          -> { text, outline?, ground? }
--   best(frame)  tag(frame)                 -> the colour of the words: the better value of two, the word "New"
--   track(frame, color)                     -> { fill, text, outline? }
-- "text" is the colour of words on it, "outline" the colour of a line around these words.

local Core = require("./Core")

local ALL: { [string]: any } = {
	toy = require("./Skins/Toy"),
	wood = require("./Skins/Wood"),
	beam = require("./Skins/Beam"),
	note = require("./Skins/Note"),
	slant = require("./Skins/Slant"),
	panel = require("./Skins/Panel"),
}

local Skins = {}

function Skins.now(): any
	local name = Core.style.shape.skin
	return ALL[name] or error(`There is no skin "{name}": toy, wood, beam, note, slant or panel.`, 2)
end

return Skins
