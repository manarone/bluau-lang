-- GETUPVAL, MOVE, MOVE, CALLFB, MOVE, FORNLOOP, and in the function ADD, RETURN
local function add(a, b) return a + b end
local function f(n) local s = 0 for i = 1, n do s = add(s, i) end return s end
print(f(10000000))
