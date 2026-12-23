-- Every declaration a use of `key` on a receiver could reach. A receiver known only as a lower bound
-- (`i: Instance`) may be any subclass, and a subclass can declare the member with a different type. Rules
-- that check types use the first declaration only when every one of them has the same `typeOf`.

local api = require("@api")
local resolve = require("@util/resolve")

export type Declaration = { member: api.Member, owner: string, shown: string, canonical: string? }

local function declarations(receiver: resolve.Resolved, key: string): { Declaration }
	local found: { Declaration } = {}
	local member, owner, canonical = api.findMember(receiver.className, key)
	if member and owner then
		table.insert(found, { member = member, owner = owner, shown = canonical or key, canonical = canonical })
	end
	if not receiver.exact then
		local alias = api.canonicalName(key)
		for _, descendant in api.descendants(receiver.className) do
			local members = (api.class(descendant) :: api.Class).members
			local declared = members[key] or members[alias]
			if declared then
				table.insert(
					found,
					{ member = declared, owner = descendant, shown = if members[key] then key else alias }
				)
			end
		end
	end
	return found
end

-- The declaration to check, or nil when there is none or the declarations disagree on `typeOf`.
local function agreed(found: { Declaration }, typeOf: (api.Member) -> string?): Declaration?
	local first = found[1]
	if not first or not typeOf(first.member) then
		return nil
	end
	for i = 2, #found do
		if typeOf(found[i].member) ~= typeOf(first.member) then
			return nil
		end
	end
	return first
end

return table.freeze({ declarations = declarations, agreed = agreed })
