-- Replace every comma in a large block of numeric data.
local data = string.rep("1,2,3,4,5,6,7,8,9,0\n", 50000)
local count = 0
for i = 1, 35 do
    local text, n = string.gsub(data, ",", "\t")
    count += n + #text
end
print(count)
