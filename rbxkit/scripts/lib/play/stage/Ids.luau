--!strict
-- Every id the game itself names: ids of Content and Config, names of tagged things. A forged message is only worth something when
-- it names things that exist.
--	Ids.all()                { "boots", "lantern", … }, at most 80
--	Ids.objects("BasePart")  things of the world a message could point to, the interesting ones first
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Ids = {}

local function isId(value: any): boolean
	return type(value) == "string" and #value >= 1 and #value <= 40 and string.find(value, "^[%w_%-]+$") ~= nil
end

local cache: { string }? = nil
function Ids.all(): { string }
	if cache then
		return cache
	end
	local list: { string }, seen: { [string]: boolean }, tables: { [any]: boolean } = {}, {}, {}
	local function add(value: any)
		if isId(value) and not seen[value] and #list < 80 then
			seen[value] = true
			table.insert(list, value)
		end
	end
	local function walk(value: any, depth: number)
		if type(value) ~= "table" or depth > 4 or tables[value] then
			return
		end
		tables[value] = true
		add(rawget(value, "id"))
		for key, member in value do
			if type(key) == "string" and type(member) == "table" then
				add(key)
			end
			walk(member, depth + 1)
		end
	end
	local shared = ReplicatedStorage:FindFirstChild("Shared")
	for _, name in { "Content", "Config" } do
		local folder = shared and shared:FindFirstChild(name)
		for _, module in if folder then folder:GetDescendants() else {} do
			if module:IsA("ModuleScript") then
				local ok, value = pcall(function(): any
					return (require :: any)(module)
				end)
				if ok then
					walk(value, 0)
				end
			end
		end
	end
	for _, tag in CollectionService:GetAllTags() do
		for _, item in CollectionService:GetTagged(tag) do
			add(item:GetAttribute("Id"))
			add(item:GetAttribute("Name"))
		end
	end
	cache = list
	return list
end

function Ids.objects(class: string): { Instance }
	local list: { Instance }, seen: { [Instance]: boolean } = {}, {}
	local function add(item: Instance)
		if item:IsA(class) and not seen[item] and item:IsDescendantOf(game) and #list < 14 then
			seen[item] = true
			table.insert(list, item)
		end
	end
	local perTag = 0
	for _, tag in CollectionService:GetAllTags() do
		perTag = 0
		for _, item in CollectionService:GetTagged(tag) do
			perTag += 1
			if perTag <= 3 then
				add(item)
			end
		end
	end
	if #list == 0 then
		for _, item in workspace:GetDescendants() do
			add(item)
		end
	end
	return list
end

return Ids
