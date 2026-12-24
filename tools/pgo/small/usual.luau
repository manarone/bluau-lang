-- What many scripts do, none of it often enough to be compiled to machine code: load a module, look for one that isn't there, define
-- globals, ask for globals and functions that only other hosts have, look at the clock, fill and sort a table, put strings together and
-- take them apart, make objects, print, leave garbage behind.
local module = require("./module")
local found, why = pcall(function() return (require :: any)("./missing") end)

local host = script and script.Name or "no host"
local push = table.push or table.insert

Point = {}
Point.__index = Point

function Point.new(x, y)
    return setmetatable({ x = x, y = y }, Point)
end

function Point:length()
    return math.sqrt(self.x * self.x + self.y * self.y);
end

function total(list)
    local sum = 0
    for i = 1, #list do
        sum = sum + list[i]
    end
    for i, value in ipairs(list) do
        if value > 50 and i % 2 == 0 then sum -= value elseif not value then break end
    end
    return sum
end

local start = os.clock()
local list = {}
for i = 1, 300 do
    list[i] = math.random(100)
    if i % 10 == 0 then push(list, math.random() * i) end
end
table.sort(list)
table.sort(list, function(a, b) return a > b end)
table.insert(list, 1, 5)
table.remove(list, 2)
table.remove(list)

local words = {}
for word in string.gmatch("the quick brown fox jumps over the lazy dog", "%a+") do
    words[word] = (words[word] or 0) + #word
end
local names = {}
for word, count in pairs(words) do
    names[#names + 1] = string.format("%s=%d", string.upper(word), count)
end
table.sort(names)

local text = table.concat(names, ", ") .. string.rep("-", 200)
print(module.name, module.twice(21), found, type(why), tostring(list) ~= "", total(list) > 0)
print(string.sub(text, 1, 60), string.find(text, "FOX", 1, true), (string.gsub(text, "%d", "%%")), Point.new(3, 4):length())
print(`{math.floor(7.5)} {#names} {os.clock() - start >= 0}`, bit32.band(12, 10), select("#", unpack(words :: any)))
assert(next(words) ~= nil and tonumber("12") == 12, "impossible")
print(host, string.match("key=value", "^([%w_]+)=(.*)$"))
if collectgarbage then pcall(function() collectgarbage() end) end
