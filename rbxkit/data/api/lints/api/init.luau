-- Query layer over the engine API data.
--
-- Rules call `api.use(context)` first. With no `robloxApiLints` entry in the lint config's
-- globals they query the bundled release snapshot; with one they build their data from the
-- given files, so a project can lint against its own build:
--
--   globals = { robloxApiLints = { docs = "build/documentation.json", dump = "Full-API-Dump.json" } }
--
-- `dump2` is a v2 API dump, read only for enum items. At least one of `docs`, `dump`, `dump2` and
-- `bundled = true` is required; paths are relative to the working directory.

local build = require("@self/build")
local fs = require("@std/fs")
local generated = require("@self/generated") :: any
local json = require("@std/json")
local kinds = require("@self/kinds")

export type MemberKind = build.MemberKind
export type Member = build.Member
export type Class = build.Class
export type EnumItem = build.EnumItem
export type StaticKind = build.StaticKind
export type Datatype = build.Datatype
export type Global = build.Global
export type ApiData = build.ApiData

local bundled: ApiData = generated
local loaded: { [string]: ApiData } = {}

local current: ApiData = bundled
local classes = current.classes
local enums = current.enums
local datatypes = current.datatypes
local libraries = current.libraries
local descendantsCache: { [string]: { string } } = {}

-- Methods every Enum object has, and properties/methods every EnumItem has.
local ENUM_METHODS = table.freeze({ GetEnumItems = true, FromName = true, FromValue = true })
local ENUM_ITEM_MEMBERS = table.freeze({ Name = true, Value = true, EnumType = true, IsA = true })

local api = {}

api.ENUM_METHODS = ENUM_METHODS
api.ENUM_ITEM_MEMBERS = ENUM_ITEM_MEMBERS

local function switchTo(data: ApiData)
	if data == current then
		return
	end
	current = data
	classes = data.classes
	enums = data.enums
	datatypes = data.datatypes
	libraries = data.libraries
	descendantsCache = {}
end

local function readJson(path: string): any
	local ok, text = pcall(fs.readFileToString, path)
	if not ok then
		error(`roblox-api-lints: cannot read '{path}': {text}`)
	end
	return json.deserialize(text)
end

--- Chooses the data later queries use, from the rule's lint context. Everything any
--- configured source knows is accepted; a rule reports only what none of them know.
function api.use(context: { globals: { [string]: unknown } })
	local config = context.globals.robloxApiLints :: any
	if type(config) ~= "table" then
		switchTo(bundled)
		return
	end

	local docsPath, dumpPath, dump2Path = config.docs, config.dump, config.dump2
	local withBundled = config.bundled == true
	if not (docsPath or dumpPath or dump2Path or withBundled) then
		error("roblox-api-lints: robloxApiLints needs at least one of docs, dump, dump2 or bundled = true")
	end
	if not (docsPath or dumpPath or withBundled) then
		-- A v2 dump alone would leave every class rule with no classes, and report all of them as unknown.
		error("roblox-api-lints: dump2 only adds enum items; also set docs, dump or bundled = true")
	end
	local key = `{dumpPath}|{docsPath}|{dump2Path}|{withBundled}`
	local data = loaded[key]
	if not data then
		local docs = if docsPath then readJson(docsPath) else nil
		local sources: { ApiData } = {}
		if dumpPath then
			table.insert(sources, build.build({ dump = readJson(dumpPath), docs = docs, version = dumpPath }))
		end
		if docs then
			table.insert(sources, build.build({ docs = docs, version = docsPath }))
		end
		if dump2Path then
			table.insert(sources, build.build({ dumpV2 = readJson(dump2Path), version = dump2Path }))
		end
		if withBundled then
			table.insert(sources, bundled)
		end
		data = build.merge(sources)
		loaded[key] = data
	end
	switchTo(data)
end

--- Where the current data came from: a build number for the bundled snapshot, file paths otherwise.
function api.version(): string
	return current.version
end

--- Whether the data says if `className` is a service and whether it can be created. Classes
--- known only from documentation do not, so rules must not report on either for them.
function api.kindsKnown(className: string): boolean
	local cls = classes[className]
	return cls ~= nil and not cls.kindUnknown
end

function api.class(name: string): Class?
	return classes[name]
end

function api.enum(name: string): { [string]: EnumItem }?
	return enums[name]
end

function api.datatype(name: string): Datatype?
	return datatypes[name] :: any
end

api.MemberKind = kinds.MemberKind
api.StaticKind = kinds.StaticKind

--- Whether the docs list `name` on `datatype` as a constructor (`Color3.fromRGB`) and not a function or constant.
function api.isDatatypeConstructor(datatype: string, name: string): boolean
	local entry = datatypes[datatype]
	return entry ~= nil and entry.static[name] == api.StaticKind.Constructor
end

function api.library(name: string): { [string]: true }?
	local library = libraries[name]
	return if library then library.members :: any else nil
end

--- Whether the docs list `name` on `library` as a property (`math.pi`) and not a function.
function api.isLibraryProperty(library: string, name: string): boolean
	local entry = libraries[library]
	return entry ~= nil and entry.properties[name] == true
end

--- Whether `name` is `ancestor` or inherits from it.
function api.isA(name: string, ancestor: string): boolean
	local cursor: string? = name
	while cursor do
		if cursor == ancestor then
			return true
		end
		local cls = classes[cursor]
		cursor = cls and cls.super
	end
	return false
end

--- The engine accepts a lowercase first letter on any member: `renderStepped` works wherever
--- `RenderStepped` does. It does not for enum items, class names or service names.
function api.canonicalName(name: string): string
	local first = name:sub(1, 1)
	local upper = first:upper()
	return if first ~= upper then upper .. name:sub(2) else name
end

local function findDeclared(className: string, memberName: string): (Member?, string?)
	local cursor: string? = className
	while cursor do
		local cls = classes[cursor]
		if not cls then
			return nil, nil
		end
		local member = cls.members[memberName]
		if member then
			return member, cursor
		end
		cursor = cls.super
	end
	return nil, nil
end

--- Finds `memberName` on `className` or any of its superclasses.
--- Returns the member, the class that declares it, and, when it was found only through the
--- lowercase-first-letter rule, the name it is an alias of. `exactName` turns that rule off, for names
--- the engine looks up as strings, which do not accept it (`GetPropertyChangedSignal("anchored")`).
function api.findMember(className: string, memberName: string, exactName: boolean?): (Member?, string?, string?)
	local member, owner = findDeclared(className, memberName)
	local canonical = api.canonicalName(memberName)
	if member then
		-- The dump lists some lowercase names (`size`, `shape`) as NotScriptable serialization entries next to
		-- the real property. A script reaches the real one through the lowercase-first rule.
		if member.notScriptable and not exactName and canonical ~= memberName then
			local twin, twinOwner = findDeclared(className, canonical)
			if twin and not twin.notScriptable then
				return twin, twinOwner, canonical
			end
		end
		return member, owner, nil
	end
	if not exactName and canonical ~= memberName then
		member, owner = findDeclared(className, canonical)
		if member then
			return member, owner, canonical
		end
	end
	return nil, nil, nil
end

--- All classes that inherit from `className` (excluding itself).
function api.descendants(className: string): { string }
	local cached = descendantsCache[className]
	if cached then
		return cached
	end
	local result = {}
	for name in classes do
		if name ~= className and api.isA(name, className) then
			table.insert(result, name)
		end
	end
	table.sort(result)
	descendantsCache[className] = result
	return result
end

--- Finds `memberName` on any class whose instances could statically be a
--- `className` — its ancestors or any descendant. Used when the receiver's
--- type is only known as a lower bound (e.g. `p: BasePart`).
function api.findMemberInHierarchy(
	className: string,
	memberName: string,
	kind: MemberKind?,
	exactName: boolean?
): Member?
	local member = api.findMember(className, memberName, exactName)
	if member and (not kind or member.kind == kind) then
		return member
	end
	local fallback = member
	for _, descendant in api.descendants(className) do
		local members = classes[descendant].members
		local m = members[memberName] or (if exactName then nil else members[api.canonicalName(memberName)])
		if m then
			if not kind or m.kind == kind then
				return m
			end
			fallback = fallback or m
		end
	end
	-- Same name with a different kind elsewhere in the hierarchy: return it so
	-- callers can report "is a property, not a method".
	return fallback
end

--- Every member name reachable on `className` via inheritance.
function api.memberNames(className: string): { string }
	local seen: { [string]: true } = {}
	local names = {}
	local cursor: string? = className
	while cursor do
		local cls = classes[cursor]
		if not cls then
			break
		end
		for name in cls.members do
			if not seen[name] then
				seen[name] = true
				table.insert(names, name)
			end
		end
		cursor = cls.super
	end
	return names
end

--- A Luau or Roblox global (`wait`, `game`), or nil.
function api.global(name: string): Global?
	return current.globals[name]
end

--- The docs' deprecation message for a library function (`table.getn`), or nil.
function api.deprecatedLibraryFunction(library: string, name: string): string?
	local entry = libraries[library]
	return entry and entry.deprecations[name]
end

function api.classNames(): { string }
	local names = {}
	for name in classes do
		table.insert(names, name)
	end
	return names
end

function api.enumNames(): { string }
	local names = {}
	for name in enums do
		table.insert(names, name)
	end
	return names
end

function api.keys(set: { [string]: any }): { string }
	local names = {}
	for name in set do
		table.insert(names, name)
	end
	return names
end

local DOCS = "https://create.roblox.com/docs/reference/engine"

function api.classUrl(className: string, memberName: string?): string
	return `{DOCS}/classes/{className}{if memberName then "#" .. memberName else ""}`
end

function api.enumUrl(enumName: string): string
	return `{DOCS}/enums/{enumName}`
end

function api.datatypeUrl(name: string): string
	return `{DOCS}/datatypes/{name}`
end

function api.globalUrl(name: string, page: string?): string
	return `{DOCS}/globals/{page or "RobloxGlobals"}#{name}`
end

function api.libraryUrl(name: string): string
	return `{DOCS}/libraries/{name}`
end

return table.freeze(api)
