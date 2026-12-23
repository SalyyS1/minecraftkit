-- Enum tables and types for API member and datatype static kinds.

export type MemberKind = "Property" | "Function" | "Event" | "Callback"

local MemberKind = table.freeze({
	Property = "Property" :: MemberKind,
	Function = "Function" :: MemberKind,
	Event = "Event" :: MemberKind,
	Callback = "Callback" :: MemberKind,
})

export type StaticKind = "Constructor" | "Constant" | "Function"

local StaticKind = table.freeze({
	Constructor = "Constructor" :: StaticKind,
	Constant = "Constant" :: StaticKind,
	Function = "Function" :: StaticKind,
})

return table.freeze({
	MemberKind = MemberKind,
	StaticKind = StaticKind,
})
