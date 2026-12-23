--!strict
-- @part history | where every figure stood during the last half second, so that a hit is judged as the shooter saw it | needs hittest
--
--	History.start()
--	local moment = History.moment(player, clicked)       -- clicked: workspace:GetServerTimeNow() of his device at the click
--	local boxes = History.boxes(moment, player)          -- head and body of everybody else at that time, for HitTest.first
--	History.eyes(player)                                 -- where his own shot begins: the newest place of his head
--
-- What a shooter sees is old: the picture needs half the ping to reach him and is drawn 0.1 s later, because movement is
-- smoothed. Without looking back, honest players with a slow line never hit. The limit is 0.4 s and never more than his own
-- line explains, so an invented click time brings nothing. His own figure is not behind on his device, therefore the shot
-- begins at the newest place the server knows, not at an old one.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local HitTest = require("./HitTest")

type Note = { at: number, root: CFrame, head: Vector3 }
type Track = { notes: { Note }, count: number, root: BasePart, head: BasePart, feet: number }

local KEPT = 40 -- 40 notes at 60 a second hold 0.65 s, more than the longest look back
local LONGEST = 0.4
local DRAWN = 0.1 -- seconds the picture of others is behind

local HEAD = Vector3.new(1.3, 1.3, 1.3)

local History = {}
local tracks: { [Player]: Track } = {}

local function follow(player: Player)
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	local head = character and character:FindFirstChild("Head")
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not root or not head or not humanoid or humanoid.Health <= 0 or not root:IsA("BasePart") or not head:IsA("BasePart") then
		tracks[player] = nil
		return
	end
	local track = tracks[player]
	if not track or track.root ~= root then
		track = { notes = {}, count = 0, root = root, head = head, feet = math.clamp(humanoid.HipHeight, 0.5, 8) + root.Size.Y / 2 }
		tracks[player] = track
	end
	track.count += 1
	track.notes[track.count % KEPT + 1] = { at = workspace:GetServerTimeNow(), root = root.CFrame, head = head.CFrame.Position }
end

-- The two notes around a moment and how far it lies between them. The oldest or newest one when it lies outside.
local function around(track: Track, moment: number): (Note, Note, number)
	local newer = track.notes[track.count % KEPT + 1]
	for back = 1, math.min(track.count, KEPT) - 1 do
		if newer.at <= moment then
			break
		end
		local older = track.notes[(track.count - back) % KEPT + 1]
		if older.at <= moment then
			return older, newer, (moment - older.at) / math.max(1e-6, newer.at - older.at)
		end
		newer = older
	end
	return newer, newer, 0
end

-- The time to look back to for this player.
function History.moment(player: Player, clicked: number): number
	local now, ping = workspace:GetServerTimeNow(), math.clamp(player:GetNetworkPing(), 0, 1)
	return math.clamp(clicked - ping / 2 - DRAWN, now - math.min(LONGEST, ping + DRAWN + 0.05), now)
end

function History.at(player: Player, moment: number): CFrame?
	local track = tracks[player]
	if not track then
		return nil
	end
	local a, b, share = around(track, moment)
	return a.root:Lerp(b.root, share)
end

function History.boxes(moment: number, except: Player?): { HitTest.Box }
	local boxes: { HitTest.Box } = {}
	for player, track in tracks do
		if player ~= except then
			local a, b, share = around(track, moment)
			local root = a.root:Lerp(b.root, share)
			local top = track.root.Size.Y / 2
			table.insert(boxes, { who = player, head = true, size = HEAD, frame = root.Rotation + a.head:Lerp(b.head, share) })
			-- from the feet to the neck; half a stud of tolerance, for the body only
			table.insert(boxes, { who = player, room = 0.5, size = Vector3.new(3, top + track.feet, 1.6), frame = root * CFrame.new(0, (top - track.feet) / 2, 0) })
		end
	end
	return boxes
end

function History.eyes(player: Player): Vector3?
	local track = tracks[player]
	return if track then track.notes[track.count % KEPT + 1].head else nil
end

local started = false

function History.start()
	if started then
		return
	end
	started = true
	RunService.PostSimulation:Connect(function()
		for _, player in Players:GetPlayers() do
			follow(player)
		end
	end)
	Players.PlayerRemoving:Connect(function(player)
		tracks[player] = nil
	end)
end

return History
