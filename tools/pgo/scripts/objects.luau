-- Classes made of metatables, inheritance, operators and access through functions.
local Shape = {}
Shape.__index = Shape
function Shape.new(x, y)
	return setmetatable({ x = x, y = y, moves = 0 }, Shape)
end
function Shape:move(dx, dy)
	self.x += dx
	self.y += dy
	self.moves += 1
	return self
end
function Shape:area()
	return 0
end
function Shape:describe()
	return self.x + self.y + self:area()
end

local Circle = setmetatable({}, { __index = Shape })
Circle.__index = Circle
function Circle.new(x, y, r)
	local self = setmetatable(Shape.new(x, y) :: any, Circle)
	self.r = r
	return self
end
function Circle:area()
	return math.pi * self.r * self.r
end

local Box = setmetatable({}, { __index = Shape })
Box.__index = Box
function Box.new(x, y, w, h)
	local self = setmetatable(Shape.new(x, y) :: any, Box)
	self.w, self.h = w, h
	return self
end
function Box:area()
	return self.w * self.h
end

local Money = {}
Money.__index = Money
local function money(units, cents)
	return setmetatable({ units = units, cents = cents }, Money)
end
Money.__add = function(a, b)
	local cents = a.cents + b.cents
	return money(a.units + b.units + cents // 100, cents % 100)
end
Money.__eq = function(a, b)
	return a.units == b.units and a.cents == b.cents
end
Money.__lt = function(a, b)
	return a.units < b.units or (a.units == b.units and a.cents < b.cents)
end
Money.__le = function(a, b)
	return not (b < a)
end
Money.__unm = function(a)
	return money(-a.units, a.cents)
end
Money.__tostring = function(a)
	return a.units .. "." .. a.cents
end
Money.__len = function(a)
	return a.units
end
Money.__call = function(self, by)
	return self.units * by
end
Money.__concat = function(a, b)
	return tostring(a) .. tostring(b)
end

local check = 0
local shapes = {}
for i = 1, 300 do
	shapes[i] = if i % 3 == 0 then Circle.new(i, 1, i % 5) elseif i % 3 == 1 then Box.new(1, i, 2, 3) else Shape.new(i, i)
end
for step = 1, 100 do
	for _, s in shapes do
		check += s:move(step, -1):describe()
	end
end
local total = money(0, 0)
for i = 1, 8000 do
	local m = money(i % 10, i % 100)
	total = total + m
	if m < total and m ~= total and not (total <= m) then
		check += #m + m(2)
	end
	if i % 50 == 0 then
		check += #(m .. total)
	end
end

-- defaults, read-only views and computed fields
local defaults = setmetatable({}, {
	__index = function(t, k)
		local v = #k
		rawset(t, k, v)
		return v
	end,
})
local log = 0
local view = setmetatable({}, {
	__index = shapes[1],
	__newindex = function(_, _, v)
		log += v
	end,
})
for i = 1, 5000 do
	check += defaults["field" .. i % 200] + view.x
	view.x = i
end
print("objects", math.floor(check) + log, tostring(total))
