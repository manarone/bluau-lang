-- The last array slot is occupied and a larger key is in the hash part.
local t = table.create(100000, 1)
t[123456.25] = true
local sum = 0
for i = 1, 1500 do
    sum += table.maxn(t)
end
print(sum)
