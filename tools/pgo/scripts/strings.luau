-- Text: scanning, patterns, formatting, conversions, splitting and joining.
local words = {}
local text = [[It was a bright cold day in April, and the clocks were striking thirteen; 42 of them, or 3.14 if you like.
The porter (an old man) wrote "name = value" 17 times, then <b>slept</b> until 08:45.]]
local check = 0
for _ = 1, 60 do
	for word in string.gmatch(text, "%a+") do
		local key = word:lower()
		words[key] = (words[key] or 0) + 1
	end
	for k, v in text:gmatch("(%w+) = (%w+)") do
		check += #k + #v
	end
	for number in text:gmatch("%d+%.?%d*") do
		check += tonumber(number)
	end
	local swapped, n = text:gsub("(%w+) (%w+)", "%2 %1")
	check += #swapped + n
	check += #text:gsub("[aeiou]", { a = "4", e = "3", i = "1" })
	check += #text:gsub("%s+", function(space)
		return #space > 1 and " " or nil
	end)
	check += (text:find("slept", 1, true)) + (text:find("%d%d:%d%d")) + (select(2, text:find("%b()")))
	check += #(text:match("^(.-);")) + #text:upper() + #text:reverse()
end
local keys = {}
for word, count in words do
	keys[#keys + 1] = string.format("%-10s|%5d|%05.2f|%x|%s", word, count, count / 7, count, tostring(count % 2 == 0))
end
table.sort(keys)
check += #table.concat(keys, "\n")

for i = 1, 6000 do
	local line = "id=" .. i .. ";name=user" .. i % 97 .. ";ratio=" .. i / 8
	local fields = line:split(";")
	local id = tonumber(fields[1]:sub(4))
	check += id + #fields[2] + #`{i}: {fields[3]}`
	if line:sub(1, 3) == "id=" and line:byte(-1) ~= 48 then
		check += line:byte(4, 4)
	end
end

local out = {}
for i = 1, 3000 do
	local c = (i * 7) % 95 + 32
	out[#out + 1] = string.char(c, c % 26 + 65)
end
local joined = table.concat(out)
for i = 1, #joined do
	check += string.byte(joined, i)
end
for i = 1, #joined - 3, 3 do
	if joined:sub(i, i) == "A" then
		check += #joined:sub(i, i + 3):rep(3, "-")
	end
end
for i = 1, 500 do
	local packed = string.pack("<I4dz", i, i / 3, "abc")
	local a, b, c = string.unpack("<I4dz", packed)
	check += a + math.floor(b) + #c
	check += #string.format("%q %g %i %.14g", "a\nb", i / 10, i, 1 / i)
	check += utf8.len("h\u{e9}llo w\u{f6}rld") :: number
end
for _, code in utf8.codes("na\u{ef}ve \u{20ac}100") do
	check += code
end
print("strings", check)
