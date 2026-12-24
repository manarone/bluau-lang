-- What a faster way through these loops can get wrong: other types, failures in the middle of an iteration, metamethods, frozen tables.
-- The output has to be upstream's.
local function f(o, n) for i = 1, n do o.x = o.x + o.dx o.y = o.y + o.dy end return o.x, o.y end
print(f({ x = 1, y = 2, dx = 3, dy = 4 }, 5))
print(pcall(f, { x = 1, y = 2, dx = 3 }, 5))
print(pcall(f, { x = "1", y = 2, dx = 3, dy = "z" }, 3))
print(pcall(f, table.freeze({ x = 1, y = 2, dx = 3, dy = 4 }), 2))
local log = {}
local mt = { __index = function(_, k) return 10 end, __newindex = function(t, k, v) log[#log + 1] = k .. v rawset(t, k, v) end }
print(f(setmetatable({ x = 1, dx = 1, dy = 1 }, mt), 3))
print(table.concat(log, " "))
local function add(a, b) return a + b end
local function g(n, s) for i = 1, n do s = add(s, i) end return s end
print(g(10, 0)) print(pcall(g, 3, "x")) print(g(3, "5")) print(pcall(g, 2, nil))
local function m(a, b, n)
    local r = {}
    for i = 1, n do r[i] = {} for j = 1, n do local s = 0 for k = 1, n do s = s + a[i][k] * b[k][j] end r[i][j] = s end end
    return r
end
local a = { { 1.5, 2, 3 }, { 4, 5, 6 }, { 7, 8, 9 } }
for _, r in m(a, a, 3) do print(table.concat(r, " ")) end
print(pcall(m, a, { { 1, 2, 3 }, { 4, "x", 6 }, { 7, 8, 9 } }, 3)) print(pcall(m, a, a, 4))
