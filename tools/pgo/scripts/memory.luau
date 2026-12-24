-- Garbage of all kinds with a heap that lives on: trees, lists, closures, strings and weak tables.
local function insert(node, key)
	if not node then
		return { key = key, left = nil, right = nil, height = 1 }
	end
	if key < node.key then
		node.left = insert(node.left, key)
	elseif key > node.key then
		node.right = insert(node.right, key)
	end
	local l, r = node.left and node.left.height or 0, node.right and node.right.height or 0
	node.height = 1 + (if l > r then l else r)
	return node
end
local function walk(node, f)
	if node then
		walk(node.left, f)
		f(node.key)
		walk(node.right, f)
	end
end

local check = 0
local keep = {}
for round = 1, 12 do
	local root
	local key = round
	for _ = 1, 1500 do
		key = (key * 7919 + 13) % 100003
		root = insert(root, key)
	end
	keep[round % 4 + 1] = root
	walk(root, function(k)
		check += k % 5
	end)
end

local list
for i = 1, 60000 do
	list = { value = i, next = if i % 100 == 0 then nil else list }
end
while list do
	check += list.value
	list = list.next
end

local cache = setmetatable({}, { __mode = "k" })
local names = setmetatable({}, { __mode = "v" })
local handlers = {}
for i = 1, 12000 do
	local object = { i, i + 1 }
	cache[object] = i
	names[i % 500] = object
	handlers[i % 64 + 1] = function()
		return object[1] + i
	end
	local s = "temporary " .. i
	if #s % 2 == 0 then
		keep[s] = i
	end
end
for _, f in handlers do
	check += f()
end
collectgarbage()
for _, v in cache do
	check += v % 2
end
local rows = {}
for y = 1, 150 do
	local row = {}
	for x = 1, 150 do
		row[x] = { x * y }
	end
	rows[y] = row
end
for y = 2, 149 do
	for x = 2, 149 do
		rows[y][x] = { rows[y - 1][x][1] - rows[y][x + 1][1] }
	end
end
check += rows[75][75][1]
print("memory", check)
