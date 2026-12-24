-- Calls the functions for strings, utf8 and buffers with many combinations of arguments, each of them several times and in the forms that
-- the interpreter treats differently, and prints what comes out. tools/parity.sh run compares that with upstream.
local function show(...)
    local n = select("#", ...)
    local t = table.create(n)
    for i = 1, n do
        local v = select(i, ...)
        if type(v) == "table" then
            local u = {}
            for k, x in v do table.insert(u, tostring(k) .. "=" .. tostring(x)) end
            t[i] = "{" .. table.concat(u, ",") .. "}"
        elseif type(v) == "buffer" then
            t[i] = "<" .. buffer.tostring(v) .. ">"
        else
            t[i] = type(v) .. ":" .. tostring(v)
        end
    end
    return n .. " " .. table.concat(t, " | ")
end

-- the results of a call or its error, as one string
local function try(...) return show(pcall(...)) end

local crc = 0
local lines = 0
local function out(name, ...)
    local s = name .. " " .. show(...)
    for i = 1, #s do crc = bit32.bxor(bit32.lrotate(crc, 5), string.byte(s, i)) * 31 % 4294967296 end
    lines += 1
    if lines % 97 == 0 or #s < 60 and lines % 7 == 0 then print(s) end
end

local long = string.rep("The quick brown fox jumps over the lazy dog; ", 5)
local texts = { "", "a", "ab", "hello", "Hello World", "12345678", "123456789", "1234567890123456", "12345678901234567", "abcdefghijklmnopqrstuvwx",
    "abcdefghijklmnopqrstuvwxy", "key = value", "  padded\t ", "a,b,,c,", "x\0y\0z", "\255\128\127\0", "[@`{]AZaz", "10", "0x1F", "h\u{e9}llo \u{1F600}", long, long .. "!" }
local numbers = { 0, 1, 2, 3, 5, 8, 9, 16, 17, 24, 25, 100, -1, -2, -5, -24, -100, 1.5, 2 ^ 31, -2 ^ 31, 2 ^ 53, 0 / 0, 1 / 0 }

for _, f in { "sub", "byte" } do
    for _, s in texts do
        for _, i in numbers do
            out(f, try(string[f], s, i))
            for _, j in numbers do
                out(f, try(string[f], s, i, j))
            end
        end
    end
end
for _, s in texts do
    for _, i in numbers do
        local a, b = s:byte(i)
        local c, d, e = s:byte(i, i + 2)
        out("method", s:sub(i), s:sub(i, i), s:sub(i, i + 3), a, b, c, d, e, (s:byte(i, -1)), s:len(), #s)
        out("fast", string.sub(s, i), string.sub(s, i, i), string.sub(s, 2), string.byte(s, i), string.len(s), string.byte(s, 1, 3), string.byte(s))
        out("list", { s:byte(1, i) }, { string.byte(s, i, i + 40) })
    end
    out("case", s:upper(), s:lower(), s:reverse(), string.upper(s), string.lower(s), string.reverse(s))
    for _, n in { -1, 0, 1, 2, 3, 7, 30 } do out("rep", s:rep(n), string.rep(s, n)) end
    for _, sep in { ",", " ", "o", "", "ab", "The", "\0" } do out("split", s:split(sep), string.split(s, sep)) end
    out("split", s:split(), utf8.len(s), try(utf8.codepoint, s, 1, -1))
    for k = 1, 2 do
        out("codes", try(function()
            local t = {}
            for p, c in utf8.codes(s) do t[p] = c end
            return t
        end))
    end
end
for _, c in { 0, 1, 65, 127, 128, 255, 256, -1, 65.9, 0 / 0, "66", "x" } do
    out("char", try(string.char, c))
    out("char", try(string.char, 65, c))
    out("char", try(string.char, 65, c, 66))
    out("char", try(string.char, 65, c, 66, 67, c, 65, 66, 67, 68, 69))
    out("char", try(function() return string.char(c) end))
    out("char", try(function() return string.char(c, 65, c) end))
    out("char", try(function() return string.char(c, 65) .. string.char(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, c) end))
    out("utf8", try(utf8.char, c, 0x7ff, 0x800, 0xffff, 0x10000, 0x10ffff), try(utf8.char, c))
end

local values = { 0, -0, 1, -1, 7, 10, 99, 100, 12345678, 99999999, 100000000, 123456789, -12345678, -99999999, -100000000, 0.1, -0.5, 1e15, 1e16, 1e21, 1e22, 1e100, 2 ^ 53, -2 ^ 53,
    1 / 3, 5e-324, 1.7976931348623157e308, -1.2345678901234567e-300, 0 / 0, 1 / 0, -1 / 0, 123.456, 1e-5, 1e-7 }
for _, x in values do
    out("tostring", tostring(x), x .. "", "" .. x, "a" .. x, x .. "b", x .. x, "12345678901234567890" .. x, x .. "," .. x .. "," .. x, `{x}`, `<{x}>{true}{nil}{"s"}`)
    out("format", string.format("%d %5.1f %g %s %5s %-5s| %x", x, x, x, x, x, x, x % 2 ^ 32), ("%i|%c|%q"):format(x, 65, "a\nb\0\"\\"))
    out("concat", table.concat({ x, x, "z" }, ","), table.concat({ x }), table.concat({ 1, 2, 3, x }, long, 2, 3))
end
for i = 0, 60 do
    local s = string.sub(long, 1, i)
    out("join", s .. "x", "x" .. s, s .. s, s .. "" .. s, s .. i, i .. s, s .. s .. s .. s)
    out("concat", table.concat({ s, "", s, i, "y" }, s), table.concat({ s, s }), table.concat({ s, s }, "--"))
end
out("concat", try(table.concat, { 1, 2, {}, 3 }), try(table.concat, { 1, 2, 3 }, ",", 2), try(table.concat, { 1, 2, 3 }, ",", 2, 5), try(table.concat, { 1, 2 }, ",", 0),
    try(table.concat, { 1, 2 }, ",", 3), try(table.concat, {}, ","), try(table.concat, { [1] = "a", [2] = "b", n = 3 }, 7), try(table.concat, { true }), try(table.concat, nil))

local patterns = { "", ".", "%a+", "(%a+)", "(%w+) = (%w+)", "^%s*(.-)%s*$", "%s+$", "()", "()a()", "%d+", "(%d+)$", "[%w_]+", "[^%s]+", "[a-c]", "[^a-c]+", "[]]", "[^]]", "[a-]",
    "%b()", "%f[%a]%a+", "(.)%1", "(.-)%1", "l*", "l-", "l?", "l*lo", "l-o", "o?r", "(%a)(%a)", "((%a)%a)", "%%", "$", "^$", "^", "a$b", "^h", "%z", "%Z+", "fox", "quick brown", "he",
    "%", "[a", "%f", "%b", "(", ")", "(()", "%1", "a)", "%x%x", "%u%l*", "[\128-\255]+", utf8.charpattern, "o.-o", "(h)(e)(l)(l)(o)", "\0", "x%z" }
local repls = { "", "-", "<%0>", "%1", "%2", "%%", "%", "%9", { a = "A", hello = 1, fox = true, The = false }, function(a, b) return b end, function(a) return a .. a end,
    function() return nil end, function() return {} end, 5, setmetatable({}, { __index = function(_, k) return "[" .. tostring(k) .. "]" end }) }
for _, p in patterns do
    for _, s in texts do
        for k = 1, 2 do
            out("find", try(string.find, s, p))
            out("match", try(string.match, s, p))
        end
        out("find", try(string.find, s, p, 3), try(string.find, s, p, -3), try(string.find, s, p, 1, true), try(string.find, s, p, 100), try(string.find, s, p, nil, false))
        out("match", try(string.match, s, p, 2), try(string.match, s, p, -1))
        out("gmatch", try(function()
            local t = {}
            for a, b, c in s:gmatch(p) do table.insert(t, `{a}/{b}/{c}`) end
            for a in string.gmatch(s, p) do table.insert(t, a) end
            return t
        end))
        for _, r in repls do
            out("gsub", try(string.gsub, s, p, r))
            out("gsub", try(string.gsub, s, p, r, 2))
        end
    end
end
for _, f in { "%d", "%s", "%q", "%c", "%5.2f", "%x", "%*", "%", "%z", "%s %s", "%%", "%10s|", "%-10s|", "%.3s" } do
    for _, v in { 1, "1", "abc", long, true, { 1 } and "t", print and "f", -1.5 } do
        out("format", try(string.format, f, v), try(string.format, f), try(string.format, f, v, v), try(string.format, f, nil), try(string.format, f, true))
    end
end

local b = buffer.create(40)
local c = buffer.fromstring("0123456789")
for _, i in numbers do
    for _, n in { 0, 1, 5, 24, 25, 40, 41, -1 } do
        out("buffer", try(buffer.fill, b, i, 65 + n, n), try(buffer.writestring, b, i, "hello world", n), try(buffer.readstring, b, i, n), try(buffer.copy, b, i, c, n), try(buffer.copy, b, i, b, 3, n))
        out("buffer", b, try(buffer.copy, b, 0, c, i, n), try(buffer.fill, b, i, 48), try(buffer.writestring, b, i, "xyz"), buffer.len(b), buffer.tostring(c))
    end
end
out("types", try(string.sub), try(string.sub, {}), try(string.sub, "x", "y"), try(string.sub, 12345, 2, 3), try(string.upper, 12), try(string.rep, "x", 1e10), try(string.rep, "x"),
    try(string.find, "abc", nil), try(string.split, "a1b", 1), try(string.len), try(string.byte, "abc", "2"), try(buffer.readstring, "x", 1, 1), try(string.gsub, "x", "x", true))
print(lines, crc)
