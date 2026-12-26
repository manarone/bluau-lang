-- Keep a list sorted as new values arrive in order.
local a = {}
for i = 1, 40000 do
    a[i] = i
end
local sum = 0
for i = 1, 100 do
    table.insert(a, 40000 + i)
    table.sort(a)
    sum += a[#a]
end
print(sum)
