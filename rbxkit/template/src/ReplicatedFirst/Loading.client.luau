--!strict
-- The first thing a player sees: the name of the game and a bar that tells the truth. The work is done by Kit/Client/Loading.
-- This file arrives before everything else, so it waits for each folder instead of loading it by path.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Loading = require(ReplicatedStorage:WaitForChild("Kit"):WaitForChild("Client"):WaitForChild("Loading")) :: any
local Style = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("Style")) :: any
Loading.run(Style, { title = "{{title}}" })
