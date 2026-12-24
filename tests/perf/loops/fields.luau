-- (GETTABLEKS, GETTABLEKS, ADD, SETTABLEKS) twice, FORNLOOP
local function f(o, n) for i = 1, n do o.x = o.x + o.dx o.y = o.y + o.dy end return o.x + o.y end
print(f({ x = 1.5, y = 2.5, dx = 0.5, dy = 0.25 }, 10000000))
