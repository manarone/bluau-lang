-- Writes and reads JSON one byte at a time, as many Luau programs do.
local escapes = { ['"'] = '\\"', ["\\"] = "\\\\", ["\n"] = "\\n", ["\t"] = "\\t" }

local function write(value, out)
	local kind = type(value)
	if kind == "table" then
		if #value > 0 or next(value) == nil then
			out[#out + 1] = "["
			for i, v in ipairs(value) do
				if i > 1 then
					out[#out + 1] = ","
				end
				write(v, out)
			end
			out[#out + 1] = "]"
		else
			local keys = {}
			for k in pairs(value) do
				keys[#keys + 1] = k
			end
			table.sort(keys)
			out[#out + 1] = "{"
			for i, k in ipairs(keys) do
				if i > 1 then
					out[#out + 1] = ","
				end
				write(k, out)
				out[#out + 1] = ":"
				write(value[k], out)
			end
			out[#out + 1] = "}"
		end
	elseif kind == "string" then
		out[#out + 1] = '"' .. value:gsub('["\\\n\t]', escapes) .. '"'
	else
		out[#out + 1] = tostring(value)
	end
end

local Reader = {}
Reader.__index = Reader

function Reader.skip(self)
	local text, at = self.text, self.at
	while true do
		local c = string.byte(text, at)
		if c == 32 or c == 10 or c == 13 or c == 9 then
			at += 1
		else
			break
		end
	end
	self.at = at
	return string.byte(text, at)
end

function Reader.string(self)
	local text = self.text
	local at = self.at + 1
	local start = at
	local parts
	while true do
		local c = string.byte(text, at)
		if c == 34 then
			break
		elseif c == 92 then
			parts = parts or {}
			table.insert(parts, string.sub(text, start, at - 1))
			local e = string.sub(text, at + 1, at + 1)
			table.insert(parts, if e == "n" then "\n" elseif e == "t" then "\t" else e)
			at += 2
			start = at
		elseif not c then
			error("unfinished string")
		else
			at += 1
		end
	end
	self.at = at + 1
	local last = string.sub(text, start, at - 1)
	if parts then
		table.insert(parts, last)
		return table.concat(parts)
	end
	return last
end

function Reader.value(self)
	local c = self:skip()
	if c == 123 then
		local object = {}
		self.at += 1
		if self:skip() == 125 then
			self.at += 1
			return object
		end
		repeat
			self:skip()
			local key = self:string()
			assert(self:skip() == 58, "expected a colon")
			self.at += 1
			object[key] = self:value()
			c = self:skip()
			self.at += 1
		until c ~= 44
		assert(c == 125, "expected a brace")
		return object
	elseif c == 91 then
		local list = {}
		self.at += 1
		if self:skip() == 93 then
			self.at += 1
			return list
		end
		repeat
			list[#list + 1] = self:value()
			c = self:skip()
			self.at += 1
		until c ~= 44
		assert(c == 93, "expected a bracket")
		return list
	elseif c == 34 then
		return self:string()
	end
	local word = string.match(self.text, "^[%w%.%-%+]+", self.at)
	self.at += #word
	if word == "true" then
		return true
	elseif word == "false" then
		return false
	elseif word == "null" then
		return nil
	end
	return tonumber(word)
end

local data = {}
for i = 1, 250 do
	data[i] = {
		id = i,
		name = "item " .. i,
		price = i * 1.25,
		tags = { "a" .. i % 5, 'quoted "text"', "line\nbreak" },
		size = { w = i % 17, h = i % 13 },
		stock = i % 2 == 0,
	}
end
local check = 0
for _ = 1, 3 do
	local out = {}
	write(data, out)
	local text = table.concat(out)
	data = setmetatable({ text = text, at = 1 }, Reader):value()
	check += #text + #data + data[17].size.w
end
print("json", check)
