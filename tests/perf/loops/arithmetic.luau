-- MUL, ADD, ADDK, FORNLOOP
local function f(n, x, y) local s = 0 for i = 1, n do s = s + x * y x = x + 0.5 end return s end
print(f(30000000, tonumber("1.5"), tonumber("0.25")))
