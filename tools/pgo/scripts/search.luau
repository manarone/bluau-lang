-- Classic algorithms: edit distance, a binary heap with shortest paths, compression and text wrapping.
local check = 0

local function distance(a, b)
	local previous = {}
	for j = 0, #b do
		previous[j] = j
	end
	for i = 1, #a do
		local current = { [0] = i }
		local c = a:byte(i)
		for j = 1, #b do
			local cost = if c == b:byte(j) then 0 else 1
			current[j] = math.min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + cost)
		end
		previous = current
	end
	return previous[#b]
end
local names = { "interpreter", "integration", "alternating", "international", "terminator" }
for _ = 1, 25 do
	for _, a in names do
		for _, b in names do
			check += distance(a, b)
		end
	end
end

local Heap = {}
Heap.__index = Heap
function Heap.push(self, key, value)
	local keys, values = self.keys, self.values
	local i = #keys + 1
	while i > 1 do
		local parent = i // 2
		if keys[parent] <= key then
			break
		end
		keys[i], values[i] = keys[parent], values[parent]
		i = parent
	end
	keys[i], values[i] = key, value
end
function Heap.pop(self)
	local keys, values = self.keys, self.values
	local topKey, topValue = keys[1], values[1]
	local n = #keys
	local key, value = keys[n], values[n]
	keys[n], values[n] = nil, nil
	n -= 1
	if n > 0 then
		local i = 1
		while i * 2 <= n do
			local child = i * 2
			if child < n and keys[child + 1] < keys[child] then
				child += 1
			end
			if keys[child] >= key then
				break
			end
			keys[i], values[i] = keys[child], values[child]
			i = child
		end
		keys[i], values[i] = key, value
	end
	return topKey, topValue
end

local size = 60
local grid = {}
for y = 1, size do
	grid[y] = {}
	for x = 1, size do
		grid[y][x] = (x * 31 + y * 17) % 9 + 1
	end
end
local steps = { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } }
for _ = 1, 3 do
	local best = {}
	local heap = setmetatable({ keys = {}, values = {} }, Heap)
	heap:push(0, size + 1)
	best[size + 1] = 0
	while #heap.keys > 0 do
		local cost, at = heap:pop()
		if cost == best[at] then
			local x, y = at % size + 1, at // size
			for _, step in steps do
				local nx, ny = x + step[1], y + step[2]
				if nx >= 1 and nx <= size and ny >= 1 and ny <= size then
					local to = ny * size + nx - 1
					local next = cost + grid[ny][nx]
					if not best[to] or next < best[to] then
						best[to] = next
						heap:push(next, to)
					end
				end
			end
		end
	end
	check += best[size * size + size - 1]
end

-- LZW, there and back
local input = {}
for i = 1, 3000 do
	input[i] = names[i % 5 + 1]:sub(1, i % 11 + 1)
end
local text = table.concat(input, " ")
local codes, dictionary, count = {}, {}, 256
for i = 0, 255 do
	dictionary[string.char(i)] = i
end
local w = ""
for i = 1, #text do
	local c = text:sub(i, i)
	local wc = w .. c
	if dictionary[wc] then
		w = wc
	else
		codes[#codes + 1] = dictionary[w]
		dictionary[wc] = count
		count += 1
		w = c
	end
end
codes[#codes + 1] = dictionary[w]
local entries = {}
for i = 0, 255 do
	entries[i] = string.char(i)
end
local last = entries[codes[1]]
local out = { last }
for i = 2, #codes do
	local entry = entries[codes[i]] or last .. last:sub(1, 1)
	out[#out + 1] = entry
	entries[#entries + 1] = last .. entry:sub(1, 1)
	last = entry
end
assert(table.concat(out) == text)
check += #codes

local lines, line = {}, ""
for word in text:gmatch("%S+") do
	if #line + #word > 72 then
		lines[#lines + 1] = line
		line = word
	else
		line = if line == "" then word else line .. " " .. word
	end
end
print("search", check, #lines)
