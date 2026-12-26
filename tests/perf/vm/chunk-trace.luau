-- loadstring uses the source text as the chunk name when none is supplied.
local source = {"local function trace() return debug.traceback() end", "local t={}"}
for i = 1, 5000 do
    source[#source + 1] = "t.field" .. i .. " = " .. i
end
source[#source + 1] = "return trace"
local trace = assert(loadstring(table.concat(source, "\n")))()
local sum = 0
for i = 1, 10000 do
    sum += #trace()
end
print(sum)
