-- Sorts by order functions that fail, or call a metamethod, in front of, inside and behind the comparison, and prints how it ends, how many
-- metamethods were called and what the order is. tools/parity.sh run compares that with upstream.
local count = 0
local lazy = setmetatable({}, {__index = function(t, k) count += 1 return 1 end})
local bad = setmetatable({}, {__index = function(t, k) count += 1 error("no " .. tostring(k), 0) end})
local counted = {__index = function(t, k) count += 1 return nil end, __len = function() count += 1 return 3 end, __unm = function() count += 1 return 1 end, __add = function() count += 1 return 1 end, __lt = function(a, b) count += 1 return a.k < b.k end, __eq = function() count += 1 return true end}
local none, n, weight = nil, nil, {}
local function objs() return {{k = 2, sub = {v = 1}, x = 1}, {k = 1}, {k = 3, sub = {v = 2}, x = "s"}, {k = 1, sub = {v = 0}, x = 2}, {k = 2, sub = {v = 5}, l = {1, 2}}} end
local function metas() local t = objs() setmetatable(t[2], counted) setmetatable(t[4], counted) return t end
local function plain() return {3, 1, 2, 5, 4} end
local function show(name, make, f)
	count = 0
	local t = make()
	local ok, e = pcall(table.sort, t, f)
	local r = {} for i, v in ipairs(t) do r[i] = if type(v) == "table" then tostring(rawget(v, "k")) .. ":" .. (if rawget(v, "sub") then v.sub.v else "-") else tostring(v) end
	print(name, ok, e, count, table.concat(r, " "))
	count = 0
	local t = make()
	local ok, e = pcall(function() table.sort(t, f) end)
	print(name, ok, e, count, #t)
end
for name, make in {objs = objs, metas = metas} do for i, f in ipairs({
	function(a, b) local x, y = a.sub.v, b.sub.v if a.k ~= b.k then return a.k < b.k end return x < y end,
	function(a, b) if a.k ~= b.k then return a.k < b.k end return a.sub.v < b.sub.v end,
	function(a, b) if a.k > 0 then local z = a.none.x end return a.k < b.k end,
	function(a, b) local m = #a.none return a.k < b.k end,
	function(a, b) local m = #a return a.k < b.k end,
	function(a, b) local m = #a.l return a.k < b.k end,
	function(a, b) local m = -a.none return a.k < b.k end,
	function(a, b) local m = -a return a.k < b.k end,
	function(a, b) local m = a + 1 return a.k < b.k end,
	function(a, b) local m = a.x + 1 return a.k < b.k end,
	function(a, b) local m = a.none return a.k < b.k end,
	function(a, b) local m = b.none return a.k < b.k end,
	function(a, b) local m = a.none or a.none2 return a.k < b.k end,
	function(a, b) local m = a.x and a.x.y return a.k < b.k end,
	function(a, b) if a.k == 3 then return a.sub.v < 5 end return a.k < b.k end,
	function(a, b) if a.k < b.k then return true end local x = a.none.y return false end,
	function(a, b) if a.k < b.k then return true end return a.none.y end,
	function(a, b) local x = a.x < b.x return a.k < b.k end,
	function(a, b) local x = a == b return a.k < b.k end,
	function(a, b) local x = a < b return a.k < b.k end,
	function(a, b) local x = a.sub.v local y = -b.x return a.k < b.k end,
	function(a, b) local y = -b.x local x = a.sub.v return a.k < b.k end,
	function(a, b) return a.k < b.k, a.none.x end,
	function(a, b) return a.k < b.k and a.sub.v ~= nil end,
	function(a, b) return a.sub.v ~= nil and a.k < b.k end,
	function(a, b) return a.k * 2 + (a.sub and a.sub.v or 0) < b.k * 2 + (b.sub and b.sub.v or 0) end,
}) do show(name .. i, make, f) end end
for i, f in ipairs({
	function(a, b) local x = lazy[a] return a < b end, function(a, b) local x = lazy[a] return lazy[b] == 1 and a < b end, function(a, b) local x = lazy.y return a < b end,
	function(a, b) local x = bad[a] return a < b end, function(a, b) local x = bad.x return a < b end, function(a, b) if a > 4 then local x = bad[b] end return a < b end,
	function(a, b) local x = n + 1 return a < b end, function(a, b) local x = weight.none.y return a < b end, function(a, b) local x = none[a] return a < b end,
	function(a, b) local x = a.x return a < b end, function(a, b) local x = a[1] return a < b end, function(a, b) local x = weight[a] return a < b end, function(a, b) local x = #weight return a < b end,
	function(a, b) local x = -weight return a < b end, function(a, b) local x = 1 / weight.x return a < b end, function(a) return a < nil end, function(a, b) local x = a + b return a < b end,
}) do show("plain" .. i, plain, f) end
-- operands that change their type in the middle, after comparisons that went well
for at = 1, 12 do
	local function mixed() local t = {} for i = 1, 12 do t[i] = (i * 7) % 13 end t[at] = "x" return t end
	show("mixed" .. at, mixed, function(a, b) return a < b end)
	show("mixed>" .. at, mixed, function(a, b) return a > b end)
	local function fields() local t = {} for i = 1, 12 do t[i] = {k = (i * 7) % 13} end t[at].k = nil return t end
	show("field" .. at, fields, function(a, b) return a.k < b.k end)
	show("fieldor" .. at, fields, function(a, b) return (a.k or 5) < (b.k or 5) end)
end
-- reading the table that is being sorted
for i, f in ipairs({"direct", "index", "inside", "length", "first", "holes"}) do for _, size in {3, 5, 8, 12, 13, 20, 40} do
	local t = {} for j = 1, size do t[j] = (j * 7) % size + 1 end
	local through = setmetatable({}, {__index = t})
	local box = {list = t}
	local g = ({direct = function(a, b) return t[a] < t[b] end, index = function(a, b) return through[a] < through[b] end, inside = function(a, b) return box.list[a] < box.list[b] end,
		length = function(a, b) return a % #t < b % #t end, first = function(a, b) return a * t[1] < b * t[1] end, holes = function(a, b) return (a or #t) < (b or #t) end})[f]
	if f == "holes" then for j = 2, size - 1, 3 do t[j] = nil end end
	local ok, e = pcall(table.sort, t, g)
	local r = {} for j = 1, size do r[j] = tostring(t[j]) end print(f, size, ok, e, table.concat(r, " "))
end end
-- a length that is found while sorting must not change later lengths
do
	local t = {} for i = 1, 6 do local l = {} for j = 1, 9 do l[j] = j end if i ~= 3 then l[4] = nil l[8] = nil end l[9] = nil t[i] = {l = l, k = i % 3} end
	print(pcall(table.sort, t, function(a, b) return #a.l < #b.l end)) for i = 1, 6 do t[i].l[9] = 1 print(i, t[i].k, #t[i].l) end
	print(pcall(table.sort, t, function(a, b) if a.k == b.k then return #a.l < #b.l end return a.k < b.k end)) for i = 1, 6 do print(i, t[i].k, #t[i].l) end
end
