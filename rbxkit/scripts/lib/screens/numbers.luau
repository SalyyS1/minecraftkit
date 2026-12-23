--!nonstrict
-- Calculates screens without a picture: reads a job, shows each screen on the stage, writes what lies where.
--   lune run numbers JOB.json OUT.json
--   job: { kit, roots = { ["ReplicatedStorage/Kit"] = folder }, story = file, shots = { { screen, size = { w, h }, input, notch, controls } } }
--   out: { shots = { { nodes, said, notes, fault } } }      with "names": true only { names = { every screen of the story } }
local fs = require("@lune/fs")
local process = require("@lune/process")
local serde = require("@lune/serde")

local Stage = require("./stage")

local job = serde.decode("json", fs.readFile(process.args[1]))
local out = {}
if job.names then
	local stage = Stage.new({ kit = job.kit, roots = job.roots })
	stage.read(job.story)
	local names = stage.go(function()
		return stage.load(job.story).names()
	end)
	local faults = {}
	for _, line in stage.output do
		if line.kind == "error" or string.sub(line.text, 1, 6) == "@fault" then
			table.insert(faults, line.text)
		end
	end
	fs.writeFile(process.args[2], serde.encode("json", { names = names or {}, faults = faults }))
	return
end
for i, shot in job.shots do
	local stage = Stage.new({ kit = job.kit, roots = job.roots, size = shot.size, input = shot.input, notch = shot.notch, sharp = shot.sharp, calm = shot.calm })
	stage.read(job.story)
	local ok, problem = pcall(function()
		stage.go(function()
			local story = stage.load(job.story)
			local controls = table.clone(shot.controls or {})
			controls.screen = shot.screen
			story.story({ controls = controls })
		end)
		stage.wait(shot.time or 1.4)
	end)
	local entry = { nodes = {}, said = {}, notes = {}, fault = if ok then nil else tostring(problem) }
	for _, line in stage.output do
		if line.kind == "error" or string.sub(line.text, 1, 6) == "@fault" then
			entry.fault = entry.fault or (line.text:gsub("^@fault ", ""))
		else
			table.insert(if line.kind == "print" then entry.said else entry.notes, line.text)
		end
	end
	local fine, list = pcall(stage.nodes)
	if fine then
		entry.nodes = list
	else
		entry.fault = entry.fault or tostring(list)
	end
	out[i] = entry
end
fs.writeFile(process.args[2], serde.encode("json", { shots = out }))
