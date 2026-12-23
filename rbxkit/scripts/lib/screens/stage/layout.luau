--!nonstrict
-- Where everything on the screen is and how large: the layout rules of Roblox for the objects that screens are made of.
-- Sizes, anchors, UIScale, UIPadding, UIListLayout (with flex and wrapping), UIGridLayout, size, text and aspect constraints,
-- AutomaticSize, ScrollingFrame with its canvas, TextScaled and wrapped text. Rules after the measurements that r-interface
-- published for Studio and clients; tests/screens-stage.test.mjs keeps the two side by side.
-- Not here: UIPageLayout, UITableLayout, rotated parents (a turn is noted, not calculated), rich text inside words.
--
--	local layout = Layout.open(world, letters)
--	layout.run(gui, { x, y, w, h }, order)      -> next order; fills state[object].box, .words, .window
local roblox = require("@lune/roblox")

local Layout = {}

local huge = math.huge

function Layout.open(world, letters)
	local state = world.state
	local parts = {} -- object -> what stands in it, for one run
	local self = {}

	local function get(object, name)
		local mine = state[object]
		local value = mine.props[name]
		if value == nil then
			value = mine.info.defaults[name]
		end
		return value
	end

	local function partsOf(object)
		local found = parts[object]
		if found then
			return found
		end
		found = { items = {}, strokes = {}, k = 1 }
		for _, kid in state[object].kids do
			local mine = state[kid]
			local class = mine.class
			if mine.info.up.GuiObject then
				table.insert(found.items, kid)
			elseif class == "UIScale" then
				found.k = math.clamp(get(kid, "Scale"), 1e-7, 1000)
			elseif class == "UIPadding" then
				found.pad = kid
			elseif class == "UIListLayout" then
				found.list = kid
			elseif class == "UIGridLayout" then
				found.grid = kid
			elseif class == "UISizeConstraint" then
				found.limit = kid
			elseif class == "UITextSizeConstraint" then
				found.letters = kid
			elseif class == "UIAspectRatioConstraint" then
				found.aspect = kid
			elseif class == "UIFlexItem" then
				found.flex = kid
			end
		end
		local layout = found.list or found.grid
		if layout then
			local place = {}
			for i, item in found.items do
				place[item] = i
			end
			local byName = get(layout, "SortOrder").Name == "Name"
			table.sort(found.items, function(a, b)
				local one = if byName then state[a].props.Name else get(a, "LayoutOrder")
				local two = if byName then state[b].props.Name else get(b, "LayoutOrder")
				return if one ~= two then one < two else place[a] < place[b]
			end)
		end
		parts[object] = found
		return found
	end

	local function axis(udim, whole)
		return udim.Scale * whole + udim.Offset
	end
	-- top, right, bottom, left in the units of the object; offsets only while it is measured
	local function padding(p, w, h)
		if not p.pad then
			return 0, 0, 0, 0
		end
		return axis(get(p.pad, "PaddingTop"), h), axis(get(p.pad, "PaddingRight"), w), axis(get(p.pad, "PaddingBottom"), h), axis(get(p.pad, "PaddingLeft"), w)
	end

	local function isText(object)
		local up = state[object].info.up
		return up.TextLabel or up.TextButton or up.TextBox
	end
	local function wordsOf(object): (string, boolean)
		local text = tostring(get(object, "Text") or "")
		if text == "" and state[object].class == "TextBox" then
			return tostring(get(object, "PlaceholderText") or ""), true
		end
		if get(object, "RichText") then
			text = text:gsub("<br%s*/>", "\n"):gsub("<[^>]+>", ""):gsub("&lt;", "<"):gsub("&gt;", ">"):gsub("&amp;", "&")
		end
		return text, false
	end
	local function lay(object, p, text, room, high, s)
		local font = get(object, "FontFace")
		local scaled = get(object, "TextScaled")
		local size = get(object, "TextSize")
		local px = math.floor(size * s)
		if scaled then
			-- these two are pixels: UIScale does not touch them
			local least, most = 1, 100
			if p.letters then
				least, most = get(p.letters, "MinTextSize"), get(p.letters, "MaxTextSize")
			end
			px = letters.fit(text, font, room, high, least, most)
		elseif p.letters then
			px = math.clamp(px, math.floor(get(p.letters, "MinTextSize")), math.floor(get(p.letters, "MaxTextSize")))
		end
		return letters.lay(text, font, math.max(1, px), room, scaled or get(object, "TextWrapped"), get(object, "LineHeight")), math.max(1, px)
	end

	local measure

	-- How much room the content of an object asks for, with the padding, in its own units.
	local function content(object, p, w, h, s, autoX, autoY, roomW, roomH)
		local top, right, bottom, left = padding(p, 0, 0)
		local iw, ih = w - left - right, h - top - bottom
		local cw, ch = 0, 0
		if isText(object) then
			local text = wordsOf(object)
			if text ~= "" then
				local room = if autoX then math.max(roomW - left - right, iw) else iw
				local laid = lay(object, p, text, room * s, if autoY then huge else ih * s, s)
				cw, ch = math.ceil(laid.w - 0.001) / s, math.ceil(laid.h - 0.001) / s
			elseif not autoX then
				ch = get(object, "TextSize")
			end
		end
		if p.list then
			local across = get(p.list, "FillDirection").Name == "Horizontal"
			local gap = axis(get(p.list, "Padding"), if across then iw else ih)
			local sum, thick, count = 0, 0, 0
			local lines, most = 0, 0
			local wraps = get(p.list, "Wraps") and not (if across then autoX else autoY)
			local room = if across then iw else ih
			for _, item in p.items do
				if get(item, "Visible") then
					local W, H = measure(item, iw, ih, s)
					local long, high = if across then W else H, if across then H else W
					if wraps and count > 0 and sum + gap + long > room + 0.01 then
						lines += thick + gap
						most = math.max(most, sum)
						sum, thick, count = 0, 0, 0
					end
					sum += long + (if count > 0 then gap else 0)
					thick = math.max(thick, high)
					count += 1
				end
			end
			most, lines = math.max(most, sum), lines + thick
			cw, ch = math.max(cw, if across then most else lines), math.max(ch, if across then lines else most)
		elseif p.grid then
			local cell, gap = get(p.grid, "CellSize"), get(p.grid, "CellPadding")
			local cellW, cellH, gapX, gapY = axis(cell.X, iw), axis(cell.Y, ih), axis(gap.X, iw), axis(gap.Y, ih)
			local count, limit = 0, get(p.grid, "FillDirectionMaxCells")
			for _, item in p.items do
				count += if get(item, "Visible") then 1 else 0
			end
			local many = if autoX then count else math.max(1, math.floor((iw + gapX) / (cellW + gapX) + 1e-5))
			if limit > 0 then
				many = math.min(many, limit)
			end
			many = math.max(1, math.min(many, count))
			local rows = math.ceil(count / many)
			cw, ch = math.max(cw, many * (cellW + gapX) - gapX), math.max(ch, rows * (cellH + gapY) - gapY)
		else
			for _, item in p.items do
				if get(item, "Visible") then
					local W, H = measure(item, iw, ih, s)
					local at = get(item, "Position")
					local anchor = get(item, "AnchorPoint")
					cw = math.max(cw, at.X.Offset - (if at.X.Scale > 0 then 0 else anchor.X * W) + W)
					ch = math.max(ch, at.Y.Offset - (if at.Y.Scale > 0 then 0 else anchor.Y * H) + H)
				end
			end
		end
		return cw + left + right, ch + top + bottom
	end

	-- Size in the units of the parent (with an own UIScale), then in own units.
	function measure(object, pw, ph, s)
		local p = partsOf(object)
		local old = p.measured
		if old and old[1] == pw and old[2] == ph and old[3] == s then
			return old[4], old[5], old[6], old[7]
		end
		local size, k = get(object, "Size"), p.k
		local square = get(object, "SizeConstraint").Name
		local w = axis(size.X, if square == "RelativeYY" then ph else pw)
		local h = axis(size.Y, if square == "RelativeXX" then pw else ph)
		local auto = get(object, "AutomaticSize").Name
		local autoX, autoY = auto == "X" or auto == "XY", auto == "Y" or auto == "XY"
		local minW, minH, maxW, maxH = 0, 0, huge, huge
		if p.limit then
			local least, most = get(p.limit, "MinSize"), get(p.limit, "MaxSize")
			if least.X <= most.X and least.Y <= most.Y then
				minW, minH, maxW, maxH = least.X, least.Y, most.X, most.Y
			end
		end
		if autoX or autoY then
			local top, right, bottom, left = padding(p, 0, 0)
			local cw, ch = content(object, p, w, h, s * k, autoX, autoY, math.min(maxW, math.max(w, pw)), math.min(maxH, ph))
			if autoX then
				w = math.max(w, math.clamp(cw - left - right, minW, maxW) + left + right)
			end
			if autoY then
				h = math.max(h, math.clamp(ch - top - bottom, minH, maxH) + top + bottom)
			end
		end
		w, h = math.clamp(w, minW, maxW), math.clamp(h, minH, maxH)
		if p.aspect then
			local ratio = get(p.aspect, "AspectRatio")
			if get(p.aspect, "AspectType").Name == "FitWithinMaxSize" then
				if w / math.max(h, 1e-6) > ratio then
					w = h * ratio
				else
					h = w / ratio
				end
			elseif get(p.aspect, "DominantAxis").Name == "Width" then
				h = w / ratio
			else
				w = h * ratio
			end
		end
		p.measured = { pw, ph, s, w * k, h * k, w, h }
		return w * k, h * k, w, h
	end

	local place
	local function inside(object, p, x, y, w, h, s, clip)
		-- x, y: upper left corner of the content in pixels; w, h: its size in own units
		local items = {}
		for _, item in p.items do
			if get(item, "Visible") then
				table.insert(items, item)
			else -- it takes no room, but scripts may ask how large it is
				place(item, x, y, w, h, s, clip, if p.list or p.grid then { x = 0, y = 0 } else nil)
			end
		end
		if p.list then
			local list = p.list
			local across = get(list, "FillDirection").Name == "Horizontal"
			local main, cross = if across then w else h, if across then h else w
			local gap = axis(get(list, "Padding"), main)
			local wraps = get(list, "Wraps")
			local spread = get(list, if across then "HorizontalFlex" else "VerticalFlex").Name
			local along = get(list, if across then "HorizontalAlignment" else "VerticalAlignment").Name
			local side = get(list, if across then "VerticalAlignment" else "HorizontalAlignment").Name
			local lineUp = get(list, "ItemLineAlignment").Name
			local lines, line = {}, nil
			for _, item in items do
				local W, H = measure(item, w, h, s)
				local long, thick = if across then W else H, if across then H else W
				if not line or (wraps and line.sum + gap + long > main + 0.01) then
					line = { sum = 0, thick = 0 }
					table.insert(lines, line)
				end
				line.sum += long + (if #line > 0 then gap else 0)
				line.thick = math.max(line.thick, thick)
				table.insert(line, { item = item, long = long, thick = thick })
			end
			local all = 0
			for i, one in lines do
				all += one.thick + (if i > 1 then gap else 0)
			end
			local function start(how, free)
				return if how == "Center" then free / 2 elseif how == "Right" or how == "Bottom" then free else 0
			end
			local at = if #lines > 1 then start(side, cross - all) else 0
			for _, one in lines do
				local free, between = main - one.sum, gap
				local cursor = start(along, free)
				local weights, sum = {}, 0
				for i, entry in ipairs(one) do
					local flex = partsOf(entry.item).flex
					local mode = if flex then get(flex, "FlexMode").Name else "None"
					local grow = if mode == "Grow" or mode == "Fill" then 1 elseif mode == "Custom" then get(flex, "GrowRatio") else 0
					local shrink = if mode == "Shrink" or mode == "Fill" then 1 elseif mode == "Custom" then get(flex, "ShrinkRatio") else 0
					if spread == "Fill" and not flex then
						grow, shrink = 1, 1
					end
					weights[i] = if free >= 0 then grow else shrink * entry.long
					sum += weights[i]
				end
				if sum > 0 then
					for i, entry in ipairs(one) do
						entry.long = math.max(0, entry.long + free * weights[i] / sum)
						entry.grown = true
					end
					cursor = 0
				elseif free > 0 and #one > 0 then
					if spread == "SpaceBetween" and #one > 1 then
						cursor, between = 0, gap + free / (#one - 1)
					elseif spread == "SpaceAround" then
						cursor, between = free / #one / 2, gap + free / #one
					elseif spread == "SpaceEvenly" then
						cursor, between = free / (#one + 1), gap + free / (#one + 1)
					end
				end
				local band = if #lines > 1 then one.thick else cross
				for _, entry in ipairs(one) do
					local thick = if lineUp == "Stretch" then band else entry.thick
					local how = if lineUp == "Start" then "Top" elseif lineUp == "Center" then "Center" elseif lineUp == "End" then "Bottom" else side
					local off = at + start(how, band - thick)
					place(entry.item, x, y, w, h, s, clip, if across
						then { x = cursor, y = off, w = if entry.grown then entry.long else nil, h = if thick ~= entry.thick then thick else nil }
						else { x = off, y = cursor, h = if entry.grown then entry.long else nil, w = if thick ~= entry.thick then thick else nil })
					cursor += entry.long + between
				end
				at += one.thick + gap
			end
		elseif p.grid then
			local grid = p.grid
			local cell, gap = get(grid, "CellSize"), get(grid, "CellPadding")
			local cellW, cellH, gapX, gapY = axis(cell.X, w), axis(cell.Y, h), axis(gap.X, w), axis(gap.Y, h)
			local across = get(grid, "FillDirection").Name == "Horizontal"
			local limit = get(grid, "FillDirectionMaxCells")
			local many = if across then math.floor((w + gapX) / (cellW + gapX) + 1e-5) else math.floor((h + gapY) / (cellH + gapY) + 1e-5)
			many = math.max(1, if limit > 0 then math.min(many, limit) else many)
			local count = #items
			local used, other = math.min(many, count), math.ceil(count / many)
			local columns, rows = if across then used else other, if across then other else used
			local wide, high = columns * (cellW + gapX) - gapX, rows * (cellH + gapY) - gapY
			local how, updown = get(grid, "HorizontalAlignment").Name, get(grid, "VerticalAlignment").Name
			local left = if how == "Center" then (w - wide) / 2 elseif how == "Right" then w - wide else 0
			local top = if updown == "Center" then (h - high) / 2 elseif updown == "Bottom" then h - high else 0
			for i, item in items do
				local one, two = (i - 1) % many, (i - 1) // many
				local column, row = if across then one else two, if across then two else one
				local k = partsOf(item).k
				place(item, x, y, w, h, s, clip, { x = left + column * (cellW + gapX) + cellW * (1 - k) / 2, y = top + row * (cellH + gapY) + cellH * (1 - k) / 2, w = cellW * k, h = cellH * k })
			end
		else
			for _, item in items do
				place(item, x, y, w, h, s, clip, nil)
			end
		end
	end

	local function cross(a, b)
		return { math.max(a[1], b[1]), math.max(a[2], b[2]), math.min(a[3], b[3]), math.min(a[4], b[4]) }
	end

	-- x, y: upper left corner of the content of the parent in pixels; pw, ph: its size in the units of the parent; s: pixels per unit.
	function place(object, x, y, pw, ph, s, clip, given)
		local mine, p = state[object], partsOf(object)
		local W, H, w, h = measure(object, pw, ph, s)
		if given and (given.w or given.h) then
			W, H = given.w or W, given.h or H
			w, h = W / p.k, H / p.k
		end
		local left, top
		if given then
			left, top = given.x, given.y
		else
			local at, anchor = get(object, "Position"), get(object, "AnchorPoint")
			left, top = axis(at.X, pw) - anchor.X * W, axis(at.Y, ph) - anchor.Y * H
		end
		local own = s * p.k
		local bx, by, bw, bh = x + left * s, y + top * s, w * own, h * own
		local box = { x = bx, y = by, w = bw, h = bh, s = own, clip = clip, turn = (if mine.parent and state[mine.parent].box then state[mine.parent].box.turn else 0) + (get(object, "Rotation") or 0) }
		local before = mine.box
		mine.box = box
		if not before or before.w ~= bw or before.h ~= bh then
			table.insert(self.told, { object, "AbsoluteSize" })
		end
		if not before or before.x ~= bx or before.y ~= by then
			table.insert(self.told, { object, "AbsolutePosition" })
		end
		local pt, pr, pb, pl = padding(p, w, h)
		local iw, ih = w - pl - pr, h - pt - pb
		if isText(object) then
			local text, hint = wordsOf(object)
			local was = mine.words
			if text == "" then
				mine.words = nil
			else
				local laid, px = lay(object, p, text, iw * own, ih * own, own)
				local dots = false
				if get(object, "TextTruncate").Name ~= "None" and not get(object, "TextScaled") then -- what does not fit ends in dots
					local tall = laid.h / #laid.lines
					local room = math.max(1, math.floor(ih * own / tall + 0.08))
					if #laid.lines > room or laid.w > iw * own + 0.6 then
						dots = true
						while #laid.lines > room do
							table.remove(laid.lines)
						end
						laid.h, laid.w, laid.split = tall * #laid.lines, math.min(laid.w, iw * own), false
					end
				end
				local wide, high = math.ceil(laid.w - 0.001), math.ceil(laid.h - 0.001)
				local sideways, updown = get(object, "TextXAlignment").Name, get(object, "TextYAlignment").Name
				local tx = bx + pl * own + (if sideways == "Center" then (iw * own - wide) / 2 elseif sideways == "Right" then iw * own - wide else 0)
				local ty = by + pt * own + (if updown == "Center" then (ih * own - high) / 2 elseif updown == "Bottom" then ih * own - high else 0)
				mine.words = { text = text, hint = hint, px = px, w = wide, h = high, x = tx, y = ty, lines = #laid.lines, split = laid.split, dots = dots, room = { iw * own, ih * own }, rise = laid.rise, cap = laid.cap }
			end
			if (was == nil) ~= (mine.words == nil) or (was and (was.w ~= mine.words.w or was.h ~= mine.words.h)) then
				table.insert(self.told, { object, "TextBounds" })
			end
		end
		if mine.class == "ScrollingFrame" then
			local canvas, direction = get(object, "CanvasSize"), get(object, "ScrollingDirection").Name
			local cw, ch = axis(canvas.X, pw), axis(canvas.Y, ph)
			local auto = get(object, "AutomaticCanvasSize").Name
			local bar = get(object, "ScrollBarThickness")
			local ww, wh = w, h
			local insetY, insetX = get(object, "VerticalScrollBarInset").Name, get(object, "HorizontalScrollBarInset").Name
			local function needed()
				if auto ~= "None" then
					local nw, nh = content(object, p, ww, wh, own, false, false, ww, wh)
					if auto ~= "Y" then
						cw = math.max(axis(canvas.X, pw), nw)
					end
					if auto ~= "X" then
						ch = math.max(axis(canvas.Y, ph), nh)
					end
				end
			end
			needed()
			local barY = ch > wh + 0.01 and direction ~= "X" and get(object, "ScrollingEnabled")
			local barX = cw > ww + 0.01 and direction ~= "Y" and get(object, "ScrollingEnabled")
			if insetY == "Always" or (insetY == "ScrollBar" and barY) then
				ww -= bar
			end
			if insetX == "Always" or (insetX == "ScrollBar" and barX) then
				wh -= bar
			end
			if ww ~= w or wh ~= h then
				p.measured = nil
				needed()
			end
			cw, ch = math.max(cw, ww), math.max(ch, wh)
			local wish = get(object, "CanvasPosition")
			local sx, sy = math.clamp(wish.X, 0, math.max(0, (cw - ww) * own)), math.clamp(wish.Y, 0, math.max(0, (ch - wh) * own))
			if math.abs(sx - wish.X) > 0.01 or math.abs(sy - wish.Y) > 0.01 then -- Roblox never keeps a place outside of the canvas
				mine.props.CanvasPosition = roblox.Vector2.new(sx, sy)
				table.insert(self.told, { object, "CanvasPosition" })
			end
			local window = { w = ww * own, h = wh * own, cw = cw * own, ch = ch * own, x = sx, y = sy, bar = barY or barX }
			local was = mine.window
			mine.window = window
			if not was or was.w ~= window.w or was.h ~= window.h then
				table.insert(self.told, { object, "AbsoluteWindowSize" })
			end
			if not was or was.cw ~= window.cw or was.ch ~= window.ch then
				table.insert(self.told, { object, "AbsoluteCanvasSize" })
			end
			pt, pr, pb, pl = padding(p, cw, ch)
			inside(object, p, bx - sx + pl * own, by - sy + pt * own, cw - pl - pr, ch - pt - pb, own, cross(clip, { bx, by, bx + window.w, by + window.h }))
			return
		end
		inside(object, p, bx + pl * own, by + pt * own, iw, ih, own, if get(object, "ClipsDescendants") then cross(clip, { bx, by, bx + bw, by + bh }) else clip)
	end

	-- The order in which things are painted: siblings by ZIndex, then in the order in which they came.
	local function paint(object, order)
		local kids, place_ = {}, {}
		for i, kid in state[object].kids do
			if state[kid].box then
				table.insert(kids, kid)
				place_[kid] = i
			end
		end
		table.sort(kids, function(a, b)
			local one, two = get(a, "ZIndex"), get(b, "ZIndex")
			return if one ~= two then one < two else place_[a] < place_[b]
		end)
		for _, kid in kids do
			order += 1
			state[kid].box.order = order
			order = paint(kid, order)
		end
		return order
	end

	function self.run(guis)
		table.clear(parts)
		self.told = {}
		local order = 0
		for _, one in guis do
			local gui, area = one[1], one[2]
			local mine, p = state[gui], partsOf(gui)
			local before = mine.box
			mine.box = { x = area[1], y = area[2], w = area[3], h = area[4], s = p.k, clip = { -huge, -huge, huge, huge }, turn = 0, order = order }
			if not before or before.w ~= area[3] or before.h ~= area[4] then
				table.insert(self.told, { gui, "AbsoluteSize" })
			end
			local top, right, bottom, left = padding(p, area[3] / p.k, area[4] / p.k)
			inside(gui, p, area[1] + left * p.k, area[2] + top * p.k, area[3] / p.k - left - right, area[4] / p.k - top - bottom, p.k, mine.box.clip)
			order = paint(gui, order + 1)
		end
		return self.told
	end

	self.get = get
	return self
end

return Layout
