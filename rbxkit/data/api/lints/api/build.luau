-- Builds the table the rules query from parsed API data.
--
--   * dump (Full API dump): authoritative for "does this exist", and the only source of
--     class kinds (Service, NotCreatable) and PreferredDescriptorName.
--   * docs (documentation.json): the only source of datatypes, libraries and globals, and
--     of deprecation messages. Its `tags` are always empty. On its own it still describes
--     classes, members, enums and security, which is enough to lint against a build's
--     own documentation.

local kinds = require("./kinds")

type Map<V> = { [string]: V }

export type MemberKind = kinds.MemberKind
export type StaticKind = kinds.StaticKind

local MemberKind = kinds.MemberKind
local StaticKind = kinds.StaticKind

export type Member = {
	kind: MemberKind,
	security: string?,
	writeSecurity: string?,
	notScriptable: boolean?,
	readOnly: boolean?,
	deprecated: boolean?,
	deprecationMessage: string?,
	preferred: string?,
	valueClass: string?,
	-- Argument counts for a Function, from its parameter list. Dump only: documentation.json defaults are empty
	-- strings for optional and required parameters alike. Parameters that accept being omitted (a default,
	-- a Variant, a `T?`) do not count toward minArgs; maxArgs is nil when a Tuple makes it unbounded.
	minArgs: number?,
	maxArgs: number?,
	-- A function whose parameters the dump cannot describe (CustomLuaState). No source's counts apply to it.
	argsUnchecked: boolean?,
	-- What the engine allows from a parallel phase (after task.desynchronize or in a ConnectParallel callback):
	-- Safe is fully usable, ReadSafe can be read but not written, Unsafe throws "not safe to access in
	-- parallel". Dump only.
	threadSafety: "Safe" | "ReadSafe" | "Unsafe"?,
	-- What a script may store in a Property (`valueType`) or pass to each parameter of a Function (`paramTypes`,
	-- comma-separated), as `typeToken` tokens. Dump only. A parameter that needs no check is `-`.
	valueType: string?,
	paramTypes: string?,
	-- A Function the dump tags `Yields`: it can suspend the calling thread (`WaitForChild`, `GetProductInfo`).
	-- Dump only.
	yields: boolean?,
	-- True when the source cannot say what the types are (documentation.json), as opposed to a dump member
	-- whose types need no check, which has no `valueType` / `paramTypes` either.
	typesUnknown: boolean?,
}

export type Class = {
	super: string?,
	-- True when the class came only from documentation, which cannot say whether it is a
	-- service or creatable; rules must not report on either then.
	kindUnknown: boolean?,
	service: boolean?,
	notCreatable: boolean?,
	deprecated: boolean?,
	deprecationMessage: string?,
	members: Map<Member>,
}

export type EnumItem = { deprecated: boolean?, deprecationMessage: string?, value: number? }

export type Datatype = {
	static: Map<StaticKind>,
	instance: Map<boolean>,
	returns: Map<boolean>,
}

-- `members` is every name on the library; `properties` is the subset the docs list as properties (`math.pi`).
-- `deprecations` maps the functions the docs deprecate (`getn`) to the docs' message.
export type Library = {
	members: Map<boolean>,
	properties: Map<boolean>,
	deprecations: Map<string>,
}

-- A Luau or Roblox global (`wait`, `game`). `page` is the reference page it is documented on (`RobloxGlobals`).
export type Global = { page: string?, deprecationMessage: string? }

export type ApiData = {
	version: string,
	classes: Map<Class>,
	enums: Map<Map<EnumItem>>,
	datatypes: Map<Datatype>,
	libraries: Map<Library>,
	globals: Map<Global>,
}

-- `dumpV2` is the v2 API dump. It lists every enum item, including deprecated ones that the v1 dump
-- leaves out, so it is only read for enums.
export type Inputs = { dump: any?, docs: any?, dumpV2: any?, version: string? }

-- documentation.json arrays and maps carry a non-string marker key; skip it.
local function entries(t: any): Map<any>
	local out = {}
	if type(t) == "table" then
		for k, v in t do
			if type(k) == "string" and type(v) == "table" then
				out[k] = v
			end
		end
	end
	return out
end

-- The v2 dump maps item names to values; the marker key JSON objects carry is skipped.
local function entriesByName(t: any): Map<number>
	local out = {}
	if type(t) == "table" then
		for k, v in t do
			if type(k) == "string" and type(v) == "number" then
				out[k] = v
			end
		end
	end
	return out
end

local function list(t: any): { any }
	local out = {}
	if type(t) == "table" then
		for _, v in ipairs(t) do
			table.insert(out, v)
		end
	end
	return out
end

local function firstSentence(message: string?): string?
	if not message or message == "" then
		return nil
	end
	local flat = message:gsub("%s+", " "):gsub("^ ", "")
	-- Doc cross-references look like `Class.Instance.Archivable`; keep the API name.
	flat = flat:gsub("`%a+%.([%w_.:()]+)`", "%1"):gsub("`([^`]+)`", "%1")
	return flat:match("^(.-%.)%s") or flat
end

local function shortName(qualified: string): string
	return qualified:match("[.:]([%w_]+)$") or qualified
end

local MEMBER_SECTIONS: { { section: string, kind: MemberKind } } = {
	{ section = "properties", kind = MemberKind.Property },
	{ section = "methods", kind = MemberKind.Function },
	{ section = "events", kind = MemberKind.Event },
	{ section = "callbacks", kind = MemberKind.Callback },
}

-- A parameter the engine accepts as missing: it has a default, or its type takes nil (`Variant`, `T?`) or
-- spreads (`Tuple`). `SetAttribute("a")` and `Create(instance, info)` work without their last value.
local function argRange(params: { { type: string?, optional: boolean } }): (number, number?)
	local minArgs = 0
	local maxArgs: number? = #params
	for i, param in params do
		local typeName = param.type or ""
		if typeName == "Tuple" then
			maxArgs = nil
		end
		if not (param.optional or typeName == "Variant" or typeName == "Tuple" or typeName:sub(-1) == "?") then
			minArgs = i
		end
	end
	return minArgs, maxArgs
end

-- Datatypes whose values never come from a string, number or boolean, so a literal of those is a mistake.
-- (ContentId, Content and BinaryString take strings; BrickColor takes numbers and strings.)
local STRICT_DATATYPES: Map<boolean> = {
	CFrame = true,
	Color3 = true,
	NumberRange = true,
	Rect = true,
	UDim = true,
	UDim2 = true,
	Vector2 = true,
	Vector3 = true,
}

-- A dump type reduced to what a literal can be checked against: `string`, `number`, `bool`, `Instance` (any
-- class), `Enum.Name`, or a STRICT_DATATYPES name. `?` marks a type that also takes nil. Everything else
-- (Variant, Tuple, Array, Dictionary, Function, other datatypes) is `-`.
local function typeToken(t: any): string
	if type(t) ~= "table" or type(t.Name) ~= "string" then
		return "-"
	end
	local name: string = t.Name
	local optional = name:sub(-1) == "?"
	if optional then
		name = name:sub(1, -2)
	end
	local token = "-"
	if t.Category == "Primitive" then
		if name == "string" or name == "bool" then
			token = name
		elseif name == "int" or name == "int64" or name == "float" or name == "double" then
			token = "number"
		end
	elseif t.Category == "Class" then
		token = "Instance"
	elseif t.Category == "Enum" then
		token = `Enum.{name}`
	elseif t.Category == "DataType" and STRICT_DATATYPES[name] then
		token = name
	end
	return if optional and token ~= "-" then token .. "?" else token
end

local function docDeprecation(docClasses: Map<any>, className: string, memberName: string): string?
	local cls = docClasses[className]
	if not cls then
		return nil
	end
	for _, entry in MEMBER_SECTIONS do
		for _, m in list(cls[entry.section]) do
			if shortName(m.name) == memberName then
				return firstSentence(m.deprecation_message)
			end
		end
	end
	return nil
end

local function fromDump(dump: any, docs: any): (Map<Class>, Map<Map<EnumItem>>)
	local docClasses = if docs then entries(docs.classes) else {}
	local docEnums = if docs then entries(docs.enums) else {}

	local classes: Map<Class> = {}
	for _, cls in list(dump.Classes) do
		local tags: Map<boolean> = {}
		for _, t in list(cls.Tags) do
			if type(t) == "string" then
				tags[t] = true
			end
		end

		local out: Class = { members = {} }
		if cls.Superclass and cls.Superclass ~= "<<<ROOT>>>" then
			out.super = cls.Superclass
		end
		if tags.Service then
			out.service = true
		end
		if tags.NotCreatable then
			out.notCreatable = true
		end
		if tags.Deprecated then
			out.deprecated = true
			out.deprecationMessage = docClasses[cls.Name] and firstSentence(docClasses[cls.Name].deprecation_message)
		end

		for _, m in list(cls.Members) do
			local member: Member = { kind = m.MemberType }
			local preferred: string? = nil
			local mtags: Map<boolean> = {}
			for _, t in list(m.Tags) do
				if type(t) == "string" then
					mtags[t] = true
				elseif type(t) == "table" and type(t.PreferredDescriptorName) == "string" then
					preferred = t.PreferredDescriptorName
				end
			end

			local security = if type(m.Security) == "table" then m.Security.Read else m.Security
			if security and security ~= "None" then
				member.security = security
			end
			if type(m.Security) == "table" and m.Security.Write ~= "None" and m.Security.Write ~= security then
				member.writeSecurity = m.Security.Write
			end
			if mtags.NotScriptable then
				member.notScriptable = true
			end
			if (mtags.Yields or mtags.CanYield) and m.MemberType == MemberKind.Function then
				member.yields = true
			end
			if mtags.ReadOnly then
				member.readOnly = true
			end
			if mtags.Deprecated then
				member.deprecated = true
				member.deprecationMessage = docDeprecation(docClasses, cls.Name, m.Name)
			end
			member.preferred = preferred
			if m.ThreadSafety == "Safe" or m.ThreadSafety == "ReadSafe" or m.ThreadSafety == "Unsafe" then
				member.threadSafety = m.ThreadSafety
			end
			-- CustomLuaState functions parse their own arguments: WaitForChild(name) works though the dump lists
			-- `timeOut` without a default. They are marked so a merge cannot fill counts back in.
			if m.MemberType == MemberKind.Function then
				if mtags.CustomLuaState then
					member.argsUnchecked = true
				else
					local params = {}
					local tokens = {}
					for _, p in list(m.Parameters) do
						table.insert(params, { type = p.Type and p.Type.Name, optional = p.Default ~= nil })
						table.insert(tokens, typeToken(p.Type))
					end
					member.minArgs, member.maxArgs = argRange(params)
					for _, token in tokens do
						if token ~= "-" then
							member.paramTypes = table.concat(tokens, ",")
							break
						end
					end
				end
			end
			-- Property value types and function return types let the resolver follow
			-- chains like `workspace.CurrentCamera:ScreenPointToRay(...)`.
			if m.MemberType == MemberKind.Property then
				local token = typeToken(m.ValueType)
				member.valueType = if token ~= "-" then token else nil
			end
			local valueType = if m.MemberType == MemberKind.Property then m.ValueType else m.ReturnType
			if valueType and valueType.Category == "Class" then
				member.valueClass = valueType.Name
			end
			out.members[m.Name] = member
		end
		classes[cls.Name] = out
	end

	local enums: Map<Map<EnumItem>> = {}
	for _, enum in list(dump.Enums) do
		local docItems: Map<any> = {}
		for _, item in list(docEnums[enum.Name] and docEnums[enum.Name].items) do
			docItems[item.name] = item
		end
		local items: Map<EnumItem> = {}
		for _, item in list(enum.Items) do
			local deprecated = false
			for _, t in list(item.Tags) do
				if t == "Deprecated" then
					deprecated = true
				end
			end
			local entry: EnumItem = {}
			if type(item.Value) == "number" then
				entry.value = item.Value
			end
			if deprecated then
				entry.deprecated = true
				entry.deprecationMessage =
					firstSentence(docItems[item.Name] and docItems[item.Name].deprecation_message)
			end
			items[item.Name] = entry
		end
		enums[enum.Name] = items
	end
	return classes, enums
end

local function fromDocs(docs: any): (Map<Class>, Map<Map<EnumItem>>)
	local docClasses = entries(docs.classes)

	local classes: Map<Class> = {}
	for name, cls in docClasses do
		local out: Class = { kindUnknown = true, members = {} }
		local parent = list(cls.inherits)[1]
		if type(parent) == "string" then
			out.super = parent
		end
		if type(cls.deprecation_message) == "string" and cls.deprecation_message ~= "" then
			out.deprecated = true
			out.deprecationMessage = firstSentence(cls.deprecation_message)
		end

		for _, entry in MEMBER_SECTIONS do
			for _, m in list(cls[entry.section]) do
				local member: Member = { kind = entry.kind, typesUnknown = true }
				local read, write
				if type(m.security) == "table" then
					read, write = m.security.read, m.security.write
				else
					read = m.security
				end
				if read and read ~= "None" then
					member.security = read
				end
				if write and write ~= "None" and write ~= read then
					member.writeSecurity = write
				end
				if type(m.deprecation_message) == "string" and m.deprecation_message ~= "" then
					member.deprecated = true
					member.deprecationMessage = firstSentence(m.deprecation_message)
				end
				local valueType = if entry.kind == MemberKind.Property then m.type else (list(m.returns)[1] or {}).type
				if type(valueType) == "string" and docClasses[valueType] then
					member.valueClass = valueType
				end
				out.members[shortName(m.name)] = member
			end
		end
		classes[name] = out
	end

	local enums: Map<Map<EnumItem>> = {}
	for name, enum in entries(docs.enums) do
		local items: Map<EnumItem> = {}
		for _, item in list(enum.items) do
			local entry: EnumItem = {}
			if type(item.value) == "number" then
				entry.value = item.value
			end
			if type(item.deprecation_message) == "string" and item.deprecation_message ~= "" then
				entry.deprecated = true
				entry.deprecationMessage = firstSentence(item.deprecation_message)
			end
			items[item.name] = entry
		end
		enums[name] = items
	end
	return classes, enums
end

local function addEnumsFromV2(enums: Map<Map<EnumItem>>, dumpV2: any, docs: any?)
	local docEnums = if docs then entries(docs.enums) else {}
	for _, enum in list(dumpV2.enums) do
		local docItems: Map<any> = {}
		for _, item in list(docEnums[enum.name] and docEnums[enum.name].items) do
			docItems[item.name] = item
		end
		local items = enums[enum.name]
		if not items then
			items = {}
			enums[enum.name] = items
		end
		local deprecated: Map<boolean> = {}
		for _, itemName in list(enum.deprecatedItems) do
			deprecated[itemName] = true
		end
		for itemName, itemValue in entriesByName(enum.items) do
			local existing = items[itemName]
			local docMessage = firstSentence(docItems[itemName] and docItems[itemName].deprecation_message)
			if not existing then
				local created: EnumItem = { value = itemValue }
				if deprecated[itemName] then
					created.deprecated = true
					created.deprecationMessage = docMessage
				end
				items[itemName] = created
			elseif existing.value == nil or (deprecated[itemName] and not existing.deprecated) then
				local updated = table.clone(existing)
				if updated.value == nil then
					updated.value = itemValue
				end
				if deprecated[itemName] and not updated.deprecated then
					updated.deprecated = true
					updated.deprecationMessage = updated.deprecationMessage or docMessage
				end
				items[itemName] = updated
			end
		end
	end
end

-- Names in documentation.json are already qualified for library functions (`table.getn`).
-- Reference pages by documentation.json global group.
local GLOBAL_PAGES: Map<string> = { ["Luau globals"] = "LuaGlobals", ["Roblox globals"] = "RobloxGlobals" }

-- True when a documented function produces a value. `()` is the docs' way of saying there is no return
-- (`SharedTable.clear`); an empty list says the same.
local function returnsValue(m: any): boolean
	for _, ret in list(m.returns) do
		if ret.type ~= "()" then
			return true
		end
	end
	return false
end

-- The first sentence of a documented function's deprecation message, or nil when it is not deprecated.
local function deprecationMessage(m: any): string?
	if type(m.deprecation_message) == "string" and m.deprecation_message ~= "" then
		return firstSentence(m.deprecation_message) or "Deprecated."
	end
	return nil
end

-- Fills what `into` lacks from `from`. A deprecation keeps the page it was documented on, so the two never come from
-- different listings of the same global.
local function fillGlobal(into: Global, from: Global)
	if not into.deprecationMessage and from.deprecationMessage then
		into.deprecationMessage = from.deprecationMessage
		into.page = from.page or into.page
	else
		into.page = into.page or from.page
	end
end

local function docExtras(docs: any?): (Map<Datatype>, Map<Library>, Map<Global>)
	local datatypes: Map<Datatype> = {}
	local libraries: Map<Library> = {}
	local globals: Map<Global> = {}
	if not docs then
		return datatypes, libraries, globals
	end

	for name, dt in entries(docs.datatypes) do
		-- `properties` mixes static constants (Vector3.zero) with instance
		-- properties (Vector3.X); the constants are in `static`, so they are not listed as instance members.
		local static: Map<StaticKind> = {}
		local returns: Map<boolean> = {}
		for _, m in list(dt.constructors) do
			local staticName = shortName(m.name)
			static[staticName] = StaticKind.Constructor
			-- A constructor's result is the value it builds. The docs schema gives it no `returns` field.
			returns[staticName] = true
		end
		for _, m in list(dt.constants) do
			static[shortName(m.name)] = StaticKind.Constant
		end
		for _, m in list(dt.functions) do
			local staticName = shortName(m.name)
			static[staticName] = StaticKind.Function
			if returnsValue(m) then
				returns[staticName] = true
			end
		end
		local instance: Map<boolean> = {}
		for _, section in { "properties", "methods" } do
			for _, m in list(dt[section]) do
				if not static[shortName(m.name)] then
					instance[shortName(m.name)] = true
				end
			end
		end
		datatypes[name] = { static = static, instance = instance, returns = returns }
	end

	for name, lib in entries(docs.libraries) do
		local members: Map<boolean> = {}
		local properties: Map<boolean> = {}
		local deprecations: Map<string> = {}
		for _, section in { "functions", "properties" } do
			for _, m in list(lib[section]) do
				members[shortName(m.name)] = true
				if section == "functions" then
					-- An overloaded function is listed once per overload; any deprecated listing counts.
					deprecations[shortName(m.name)] = deprecations[shortName(m.name)] or deprecationMessage(m)
				else
					properties[shortName(m.name)] = true
				end
			end
		end
		libraries[name] = { members = members, properties = properties, deprecations = deprecations }
	end

	for groupName, g in entries(docs.globals) do
		for _, section in { "functions", "properties" } do
			for _, m in list(g[section]) do
				local listed: Global = {
					page = GLOBAL_PAGES[groupName],
					deprecationMessage = if section == "functions" then deprecationMessage(m) else nil,
				}
				local existing = globals[m.name]
				if existing then
					fillGlobal(existing, listed)
				else
					globals[m.name] = listed
				end
			end
		end
	end

	return datatypes, libraries, globals
end

local function build(inputs: Inputs): ApiData
	local dump, docs, dumpV2 = inputs.dump, inputs.docs, inputs.dumpV2
	if not dump and not docs and not dumpV2 then
		error("build needs a Full API dump, documentation.json, or a v2 dump")
	end

	local classes, enums
	if dump then
		classes, enums = fromDump(dump, docs)
	elseif docs then
		classes, enums = fromDocs(docs)
	else
		classes, enums = {}, {}
	end
	if dumpV2 then
		addEnumsFromV2(enums, dumpV2, docs)
	end
	local datatypes, libraries, globals = docExtras(docs)

	return {
		version = inputs.version or "unknown",
		classes = classes,
		enums = enums,
		datatypes = datatypes,
		libraries = libraries,
		globals = globals,
	}
end

local function addMissing<V>(into: Map<V>, from: Map<V>)
	for name, value in from do
		if into[name] == nil then
			into[name] = value
		end
	end
end

-- What a member says about itself that one source can leave out. Security is deliberately not
-- here: when sources disagree about it, the earlier source wins.
-- Argument counts from two sources: the widest range either accepts, so a call is reported only when no
-- source accepts it. A function either source cannot describe is not checked at all.
local function mergeArgs(member: Member, other: Member): (number?, number?, boolean?)
	if member.argsUnchecked or other.argsUnchecked then
		return nil, nil, true
	end
	if not member.minArgs then
		return other.minArgs, other.maxArgs, nil
	end
	if not other.minArgs then
		return member.minArgs, member.maxArgs, nil
	end
	local maxArgs = if member.maxArgs and other.maxArgs then math.max(member.maxArgs, other.maxArgs) else nil
	return math.min(member.minArgs, other.minArgs), maxArgs, nil
end

local THREAD_SAFETY_RANK = { Unsafe = 1, ReadSafe = 2, Safe = 3 }

-- The most permissive of two sources, so parallel code is reported only when every source rejects it.
local function mergeThreadSafety(member: Member, other: Member): "Safe" | "ReadSafe" | "Unsafe"?
	local a, b = member.threadSafety, other.threadSafety
	if not a or not b then
		return a or b
	end
	return if THREAD_SAFETY_RANK[a] >= THREAD_SAFETY_RANK[b] then a else b
end

-- Types from two sources. A source that cannot say (docs) defers to the other. Two that can must agree,
-- or the member is not checked: a project's build may accept a literal the bundled snapshot rejects.
local function mergeTypes(member: Member, other: Member, argsUnchecked: boolean?): (string?, string?, boolean?)
	if member.typesUnknown then
		return other.valueType, if argsUnchecked then nil else other.paramTypes, other.typesUnknown
	end
	if other.typesUnknown then
		return member.valueType, if argsUnchecked then nil else member.paramTypes, nil
	end
	local valueType = if member.valueType == other.valueType then member.valueType else nil
	local paramTypes = if member.paramTypes == other.paramTypes and not argsUnchecked then member.paramTypes else nil
	return valueType, paramTypes, nil
end

local function fillMember(member: Member, other: Member): Member
	local minArgs, maxArgs, argsUnchecked = mergeArgs(member, other)
	local valueType, paramTypes, typesUnknown = mergeTypes(member, other, argsUnchecked)
	local threadSafety = mergeThreadSafety(member, other)
	local needsFill = (other.deprecated and not member.deprecated)
		or threadSafety ~= member.threadSafety
		or (other.deprecationMessage and not member.deprecationMessage)
		or (other.preferred and not member.preferred)
		or (other.valueClass and not member.valueClass)
		or (other.notScriptable and not member.notScriptable)
		or (other.readOnly and not member.readOnly)
		or (other.yields and not member.yields)
		or valueType ~= member.valueType
		or paramTypes ~= member.paramTypes
		or typesUnknown ~= member.typesUnknown
		or minArgs ~= member.minArgs
		or maxArgs ~= member.maxArgs
		or argsUnchecked ~= member.argsUnchecked
	if not needsFill then
		return member
	end
	-- Sources share their member tables, so copy before changing one.
	local filled = table.clone(member)
	filled.deprecated = filled.deprecated or other.deprecated
	filled.deprecationMessage = filled.deprecationMessage or other.deprecationMessage
	filled.preferred = filled.preferred or other.preferred
	filled.valueClass = filled.valueClass or other.valueClass
	filled.notScriptable = filled.notScriptable or other.notScriptable
	filled.readOnly = filled.readOnly or other.readOnly
	filled.yields = filled.yields or other.yields
	filled.valueType, filled.paramTypes, filled.typesUnknown = valueType, paramTypes, typesUnknown
	filled.minArgs, filled.maxArgs, filled.argsUnchecked = minArgs, maxArgs, argsUnchecked
	filled.threadSafety = threadSafety
	return filled
end

local function fillEnumItem(item: EnumItem, other: EnumItem): EnumItem
	local value = item.value or other.value
	if
		(other.deprecated and not item.deprecated)
		or (other.deprecationMessage and not item.deprecationMessage)
		or value ~= item.value
	then
		return {
			deprecated = item.deprecated or other.deprecated,
			deprecationMessage = item.deprecationMessage or other.deprecationMessage,
			value = value,
		}
	end
	return item
end

--- Accepts everything any of `sources` knows, and keeps a deprecation any of them reports.
--- Earlier sources win where they disagree on anything else, and a class's kind (service,
--- creatable) is known if any source that has the class knows it.
local function merge(sources: { ApiData }): ApiData
	if #sources == 1 then
		return sources[1]
	end

	local merged: ApiData = {
		version = "",
		classes = {},
		enums = {},
		datatypes = {},
		libraries = {},
		globals = {},
	}
	local versions = {}

	for _, source in sources do
		table.insert(versions, source.version)

		for name, cls in source.classes do
			local into = merged.classes[name]
			if not into then
				into = table.clone(cls)
				into.members = table.clone(cls.members)
				merged.classes[name] = into
			else
				into.super = into.super or cls.super
				into.deprecated = into.deprecated or cls.deprecated
				into.deprecationMessage = into.deprecationMessage or cls.deprecationMessage
				if not cls.kindUnknown then
					into.service = into.service or cls.service
					into.notCreatable = into.notCreatable or cls.notCreatable
					into.kindUnknown = nil
				end
				for memberName, member in cls.members do
					local existing = into.members[memberName]
					into.members[memberName] = if existing then fillMember(existing, member) else member
				end
			end
		end

		for name, items in source.enums do
			local into = merged.enums[name]
			if not into then
				merged.enums[name] = table.clone(items)
			else
				for itemName, item in items do
					local existing = into[itemName]
					into[itemName] = if existing then fillEnumItem(existing, item) else item
				end
			end
		end

		for name, datatype in source.datatypes do
			local into = merged.datatypes[name]
			if not into then
				merged.datatypes[name] = {
					static = table.clone(datatype.static),
					instance = table.clone(datatype.instance),
					returns = table.clone(datatype.returns or {}),
				}
			else
				addMissing(into.static, datatype.static)
				addMissing(into.instance, datatype.instance)
				addMissing(into.returns, datatype.returns or {})
			end
		end

		for name, library in source.libraries do
			local into = merged.libraries[name]
			if not into then
				merged.libraries[name] = {
					members = table.clone(library.members),
					properties = table.clone(library.properties),
					deprecations = table.clone(library.deprecations),
				}
			else
				addMissing(into.members, library.members)
				addMissing(into.properties, library.properties)
				for member, message in library.deprecations do
					into.deprecations[member] = into.deprecations[member] or message
				end
			end
		end

		for name, global in source.globals do
			local into = merged.globals[name]
			if not into then
				merged.globals[name] = table.clone(global)
			else
				fillGlobal(into, global)
			end
		end
	end

	merged.version = table.concat(versions, " + ")
	return merged
end

return { build = build, merge = merge, MemberKind = MemberKind, StaticKind = StaticKind }
