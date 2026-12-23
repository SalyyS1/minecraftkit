--!strict
-- @part screens/chatcolours | the chat of Roblox in the colours and the font of the game | needs ui
--
--   ChatColours.start()            once, after UI.start
--   ChatColours.start{ small = true }      lower window for games where the left side of the screen is needed
--
-- Answers no question of its own: it is no window.
-- It changes only the look of the ready chat window, its line and the bubbles over the heads. That stays allowed with
-- PlatformIntegratedChat, which every game has from May 2027 on. Coloured names and titles before a name (PrefixText) do
-- not work there any more, so the kit does not offer them. Not used on consoles: there is no chat window.

local TextChatService = game:GetService("TextChatService")

local Core = require("../Interface/Core")

local ChatColours = {}

export type Plan = { small: boolean? }

function ChatColours.start(plan: Plan?)
	local colors = Core.style.colors
	local dark, light = Core.color("dark"), Core.color("light")
	local font = Core.font("text", false)
	local window = TextChatService:FindFirstChildOfClass("ChatWindowConfiguration")
	if window then
		window.BackgroundColor3, window.BackgroundTransparency = dark, 0.25
		window.TextColor3, window.TextStrokeColor3, window.TextStrokeTransparency = light, Core.color("ink"), 0.6
		window.FontFace = font
		window.HeightScale = if plan and plan.small then 0.7 else 0.9
	end
	local line = TextChatService:FindFirstChildOfClass("ChatInputBarConfiguration")
	if line then
		line.BackgroundColor3, line.BackgroundTransparency = dark, 0.1
		line.TextColor3, line.PlaceholderColor3 = light, light:Lerp(dark, 0.35)
		line.FontFace = font
	end
	local bubble = TextChatService:FindFirstChildOfClass("BubbleChatConfiguration")
	if bubble then
		-- a bubble is paper with words; in dark styles too, because it stands in the world
		local paper = if Core.light(Core.color("paper")) > 0.3 then Core.color("card") elseif colors.note then Core.color("note") else light
		bubble.BackgroundColor3, bubble.BackgroundTransparency = paper, 0.04
		bubble.TextColor3, bubble.TextSize = Core.color("ink"), 17
		bubble.FontFace = font
	end
end

return ChatColours
