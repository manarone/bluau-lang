-- Arrays, records and dictionaries, and most of the table library.
local rng = 12345
local function random(n)
	rng = (rng * 1103515245 + 12345) % 2147483648
	return rng % n + 1
end

local check = 0
local array = {}
for i = 1, 20000 do
	array[i] = random(100000)
end
for pass = 1, 6 do
	for i = 1, #array do
		check += array[i]
	end
	for i, v in array do
		if v % 7 == pass then
			array[i] = v + 1
		end
	end
	for _, v in ipairs(array) do
		check += v % 3
	end
	for i, v in pairs(array) do
		check += i - v
	end
end

local sorted = table.clone(array)
table.sort(sorted)
check += sorted[1] + sorted[#sorted]
table.sort(sorted, function(a, b)
	return a > b
end)
check += sorted[1]

-- records that are changed in place, sorted by a field and grouped
local people = {}
for i = 1, 3000 do
	table.insert(people, { id = i, age = random(90), team = "team" .. random(40), score = 0, active = i % 3 == 0 })
end
for _ = 1, 15 do
	for _, p in people do
		if p.active then
			p.score += p.age
		else
			p.score -= 1
		end
		p.active = not p.active
	end
end
table.sort(people, function(a, b)
	if a.age ~= b.age then
		return a.age < b.age
	end
	return a.id < b.id
end)
local groups = {}
for _, p in people do
	local g = groups[p.team]
	if not g then
		g = { count = 0, members = {} }
		groups[p.team] = g
	end
	g.count += 1
	g.members[#g.members + 1] = p.id
end
for name, g in groups do
	check += g.count * #name + table.concat(g.members, ","):len()
end

-- dictionaries with string and number keys that grow, shrink and grow again
for _ = 1, 4 do
	local dict = {}
	for i = 1, 4000 do
		dict["key" .. i % 1500] = i
		dict[i * 1024] = i
	end
	for i = 1, 4000, 3 do
		dict["key" .. i] = nil
		dict[i * 1024] = nil
	end
	local n = 0
	for _ in dict do
		n += 1
	end
	local k = next(dict)
	while k do
		n += 1
		k = next(dict, k)
	end
	check += n
end

-- a queue, a stack and the rest of the library
local queue, head = {}, 1
for i = 1, 20000 do
	queue[#queue + 1] = i
	if i % 3 == 0 then
		check += queue[head]
		queue[head] = nil
		head += 1
	end
end
local stack = {}
for i = 1, 20000 do
	if i % 5 < 3 then
		table.insert(stack, i)
	else
		check += table.remove(stack) or 0
	end
end
for i = 1, 300 do
	local t = table.create(16, i)
	table.move(t, 1, 8, 9)
	table.insert(t, 1, 0)
	check += table.remove(t, 3) + (table.find(t, i) or 0) + #table.pack(unpack(t))
	table.clear(t)
	check += #t
end
print("tables", check)
