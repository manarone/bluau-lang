-- Calls of all shapes: recursion, closures and their upvalues, varargs, several results, callbacks.
local function hanoi(n, a, b, c)
	if n == 0 then
		return 0
	end
	return hanoi(n - 1, a, c, b) + 1 + hanoi(n - 1, c, b, a)
end

local function tak(x, y, z)
	if y >= x then
		return z
	end
	return tak(tak(x - 1, y, z), tak(y - 1, z, x), tak(z - 1, x, y))
end

local function counter(start)
	local n = start
	return function(by)
		n += by
		return n
	end, function()
		return n
	end
end

local function sum(...)
	local s = 0
	for i = 1, select("#", ...) do
		s += (select(i, ...))
	end
	return s
end

local function pack3(...)
	local t = { ... }
	return #t, t[1], t[#t]
end

local function minmax(a, b)
	if a < b then
		return a, b
	end
	return b, a
end

local function compose(f, g)
	return function(x)
		return f(g(x))
	end
end

local function fold(list, f, acc)
	for _, v in list do
		acc = f(acc, v)
	end
	return acc
end

local function map(list, f)
	local out = table.create(#list)
	for i, v in ipairs(list) do
		out[i] = f(v, i)
	end
	return out
end

local isOdd
local function isEven(n)
	if n == 0 then
		return true
	end
	return isOdd(n - 1)
end
function isOdd(n)
	if n == 0 then
		return false
	end
	return isEven(n - 1)
end

local check = hanoi(16, 1, 2, 3) + tak(14, 8, 3)
local list = {}
for i = 1, 100 do
	list[i] = (i * 37) % 101
end
for round = 1, 400 do
	local add, get = counter(round)
	for i = 1, 50 do
		add(i)
	end
	check += get()
	check += sum(round, 2, 3, 4, 5) + sum()
	local n, first, last = pack3(round, "x", 7)
	check += n + first + last
	local lo, hi = minmax(round, 200)
	check += hi - lo
	local twice = compose(function(x)
		return x * 2
	end, function(x)
		return x + round
	end)
	check += twice(4)
	check += fold(map(list, function(v, i)
		return v * i
	end), function(a, b)
		return a + b
	end, 0)
	if isEven(round % 60) then
		check += 1
	end
	check += math.max(unpack(list, 1, 20))
end
print("calls", check)
