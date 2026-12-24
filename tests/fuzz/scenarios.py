"""Programs aimed at the places where a virtual machine tends to break, with random parameters.

Each scenario is a template. `@name@` stands for a value that its table `CHOICES` offers, picked again at every use;
`@name:1@` is picked once for the program. `$` lines of a template go into the program unchanged.
"""
import re

import runtime

CHOICES = {
    "n": "0 1 2 3 4 5 7 8 9 10 15 16 17 31 32 33 63 64 65 100 127 128 129 200 255 256 257".split(),
    "big": "250 255 256 300 1000 4000 7990 7999 8000 8001 20000 100000".split(),
    "bit": "true false".split(),
    "edge": runtime.EDGES,
    "small": "0 1 2 3 -1 -2 5 1.5 nil".split(),
    "k": ["1", "2", "3", "5", "9", "17", '"a"', '"x1"', "true", "0", "-1", "1.5"],
    "v": ["1", "nil", '"s"', "true", "{}", "0/0", "print", "1.5", "vector.zero", "coroutine.create(print)"],
    "str": runtime.STRINGS,
    "pat": runtime.PATTERNS,
    "rep": runtime.REPLACEMENTS,
    "err": ['error("e")', "error({})", "error()", 'error("e", 0)', 'error("e", 2)', "local x = nil + 1", "nope()", "return nil .. 1", "local t = nil t.x = 1", "error(setmetatable({}, {__tostring = function() return \"custom\" end}))"],
    "event": runtime.EVENTS,
    "arith": "+ - * / // % ^ ..".split(),
    "compare": "== ~= < <= > >=".split(),
    "effect": ["for i = 1, 40 do t[i] = i end", "for i = 1, 40 do t['k' .. i] = i end", "table.clear(t)", "t[1] = nil", "t[#t] = nil", "t[#t + 1] = 1", "collectgarbage()", "table.freeze(t)", "setmetatable(t, nil)",
               "table.insert(t, 1, 0)", "table.remove(t, 1)", "for k in t do t[k] = nil end", "error('stop')", "table.sort(t)", "t = {}", "coroutine.yield(1)", "coroutine.yield()", ""],
    "mode": ["k", "v", "kv", ""],
    "iter": ["pairs(t)", "t", "next, t", "ipairs(t)", "next, t, nil"],
    "co": ["coroutine.resume(co, 1)", "coroutine.close(co)", "coroutine.status(co)", "coroutine.resume(co)", "coroutine.resume(co, 1, 2, 3)", "coroutine.isyieldable(co)", "debug.traceback(co)", "debug.info(co, 1, 'sln')", "debug.info(co, 0, 'f') ~= nil"],
    "mtv": ["function(...) return ... end", "function(...) error('mm') end", "function(...) return coroutine.yield(...) end", "function() return 1 end", "function() end", "{}", "nil", "1", "print", "function(a, b) return b end", "function(a) return a end",
            "function(a, b) return a, b end", "coroutine.yield", "error", "rawget", "setmetatable({}, {__call = function(_, ...) return ... end})", "function(...) return select('#', ...) end", "function() return true end", "function() return false end"],
}

# each works on the prelude of runtime.py: out(label, ...) prints, tick() counts down
TEMPLATES = [
    # traversal with changes
    """
local t = {@v@, @v@, @v@, a = 1, b = @v@, c = 3}
for i = 1, @n@ do t["x" .. i] = i end
local n = 0
out("iter", pcall(function()
	for k, v in @iter@ do
		n += 1
		tick()
		if n == @small@ then @effect@ end
		if n % 3 == 1 then t[k] = @v@ end
		if n > 200 then break end
	end
end))
out("after", n, #t)
""",
    # next with keys that are gone
    """
local t = {}
for i = 1, @n@ do t[i] = i t["k" .. i] = i end
for i = 1, @n@ do t[i] = nil end
out("next", pcall(next, t, @k@))
out("next", pcall(next, t, "k1"), pcall(next, t, "k9999"), pcall(next, t, @edge@))
t.k1 = nil
collectgarbage()
out("next", pcall(next, t, "k1"))
""",
    # sorting
    """
local t = {}
for i = 1, @n@ do t[i] = (i * @n@ + 7) % (@n@ + 1) end
local n = 0
local co = coroutine.wrap(function()
	return pcall(table.sort, t, function(a, b)
		n += 1
		tick()
		if n == @n@ then @effect@ end
		if n == @n@ then @err@ end
		return a @compare@ b
	end)
end)
for i = 1, 3 do out("sort", pcall(co)) end
out("t", t)
""",
    """
local t = {@v@, @v@, @v@, @v@, 1, 2}
out("sort", pcall(table.sort, t))
out("t", #t)
local u = setmetatable({}, {__index = function(_, k) return if k < 9 then 10 - k else nil end, __len = function() return @n@ end})
out("sort", pcall(table.sort, u)) out("u", u) out("concat", pcall(table.concat, u, ",")) out("unpack", pcall(table.unpack, u))
out("concat", pcall(table.concat, u, ",", @small@, @n@)) out("unpack", pcall(table.unpack, u, @small@, @n@))
""",
    # gsub callbacks
    """
local n = 0
local t = {}
local function f(...)
	n += 1
	tick()
	if n == @n@ then @effect@ end
	if n == @n@ then @err@ end
	return @v@
end
local co = coroutine.create(function() return string.gsub(@str@, @pat@, f) end)
for i = 1, 3 do out("gsub", coroutine.resume(co)) end
out("gsub", pcall(string.gsub, @str@, @pat@, f, @edge@))
out("gsub", pcall(string.gsub, @str@, @pat@, setmetatable({}, {__index = f})))
out("gsub", pcall(string.gsub, @str@, @pat@, @rep@))
local ok, it = pcall(string.gmatch, @str@, @pat@)
if ok then for i = 1, 5 do out("gmatch", pcall(it)) end end
""",
    # coroutines in protected calls
    """
local log = {}
local function f(d, ...)
	tick()
	if d == 0 then
		local a = coroutine.yield(...)
		if a then @err@ end
		return a, ...
	end
	return pcall(f, d - 1, d, ...)
end
local co = coroutine.create(f)
out("co", coroutine.resume(co, @n@ % 12))
out("co", coroutine.resume(co, @bit@))
out("co", @co@)
local co = coroutine.create(function() return xpcall(f, function(e) @effect2@ return tostring(e) end, @n@ % 6) end)
out("co", coroutine.resume(co)) out("co", coroutine.resume(co, @bit@)) out("co", @co@)
""",
    # upvalues
    """
local fs = {}
local function make(n)
	for i = 1, n do
		local x, y = i, {}
		fs[#fs + 1] = function(d) x += d y[1] = x return x, y end
		if i == @n@ then @err@ end
		if i == @n@ then coroutine.yield(x) end
	end
end
local co = coroutine.create(make)
out("make", coroutine.resume(co, @n@))
for i, f in fs do if i < 5 then f(@n@) end end
collectgarbage()
out("make", @co@)
collectgarbage()
for i, f in fs do if i < 5 then out("f", f(1)) end end
""",
    """
local a, b
do
	local co = coroutine.wrap(function()
		local x = 1
		a = function() x += 1 return x end
		b = function() return x end
		coroutine.yield()
		x = 10
		@err@
	end)
	co() a() out("open", b()) out("err", pcall(co)) a() out("closed", a(), b())
end
collectgarbage() out("closed", a(), b())
""",
    # the stack
    """
local function f(n, ...) tick() if n == 0 then return select("#", ...), ... end return f(n - 1, n, ...) end
out("varargs", pcall(f, @n@))
local function g(...) return select(-1, ...) end
out("unpack", pcall(function() return g(table.unpack(table.create(@big@, 1))) end))
out("unpack", pcall(function() return select("#", table.unpack({}, 1, @big@)) end))
out("unpack", pcall(table.unpack, {}, @edge@, @edge@))
out("call", pcall(function() return string.char(table.unpack(table.create(@big@, 65))) end))
out("max", pcall(function() return math.max(table.unpack(table.create(@big@, 3))) end))
out("table", pcall(function() return #{table.unpack(table.create(@big@, 3))} end))
""",
    """
local function r(n) return r(n + 1) + 1 end
out("overflow", pcall(r, 1))
local depth = 0
local function s() depth += 1 local ok, e = pcall(s) return ok, e end
local ok, e = pcall(s)
out("depth", ok, e, depth > 100)
local t = setmetatable({}, {}) getmetatable(t).__index = function(t, k) return t[k + 1] end
out("index", pcall(function() return t[1] end))
local u = setmetatable({}, {}) getmetatable(u).__index = u
out("loop", pcall(function() return u.x end))
local v = setmetatable({}, {}) getmetatable(v).__newindex = v
out("loop", pcall(function() v.x = 1 end))
""",
    """
local depth = 0
local function c() depth += 1 local ok, e = coroutine.resume(coroutine.create(c)) return e or "end" end
out("nest", c()) out("depth", depth > 50)
local function s(t) return table.sort({1, 2, 3}, function(a, b) s() return a < b end) end
out("sort", pcall(s))
local function g() return (string.gsub("a", "a", g)) end
out("gsub", pcall(g))
out("tostring", pcall(function() local t = setmetatable({}, {}) getmetatable(t).__tostring = function(x) return tostring(x) end return tostring(t) end))
local function x() return xpcall(error, x) end
out("xpcall", x())
out("handler", xpcall(function() @err@ end, function(e) @err@ end))
""",
    # metamethods
    """
local mt = {}
local a, b = setmetatable({}, mt), setmetatable({}, @mtpick@)
mt.@event@ = @mtv@ mt.@event@ = @mtv@ mt.@event@ = @mtv@
local co = coroutine.create(function()
	out("m", a @compare@ b) out("m", a @compare@ a) out("m", a @arith@ b) out("m", 1 @arith@ a) out("m", a @arith@ "x")
end)
for i = 1, 6 do out("co", coroutine.resume(co, @v@)) end
out("m", pcall(function() return #a end)) out("m", pcall(function() return -a end)) out("m", pcall(function() return a(1, 2) end)) out("m", pcall(function() return a.x end))
out("m", pcall(function() a.y = 1 return a.y end)) out("m", pcall(function() for k, v in a do out("i", k, v) tick() end end)) out("m", pcall(tostring, a))
out("m", pcall(function() return a:foo(1) end)) out("m", pcall(function() a.z += 1 return a.z end)) out("m", pcall(function() return a @compare@ @v@ end))
""",
    """
local mt = {__index = @mtv@, __newindex = @mtv@}
local t = setmetatable({1, 2, x = 1}, mt)
out("i", pcall(function() return t[1], t.x, t.y, t[@k@] end))
out("i", pcall(function() t.y = 1 t[@k@] = 2 t.x = nil t.x = 5 return t.x end))
mt.__index = @mtv@ out("i", pcall(function() return t.y, t.z end))
mt.__index = nil out("i", pcall(function() return t.y, t.z end))
setmetatable(mt, {__index = {__index = {deep = 1}, __call = @mtv@}}) out("i", pcall(function() return t.deep, t() end))
""",
    # tables
    """
local t = {}
for i = 1, @n@ do t[i] = i end
out("move", pcall(table.move, t, @small@, @small@, @edge@)) out("move", pcall(table.move, t, 1, #t, 2)) out("move", pcall(table.move, t, 2, #t, 1, {})) out("move", pcall(table.move, t, @edge@, @edge@, 1))
out("create", pcall(table.create, @small@, @v@)) out("insert", pcall(table.insert, t, @edge@, 1)) out("remove", pcall(table.remove, t, @edge@)) out("find", pcall(table.find, t, @n@, @edge@))
out("concat", pcall(table.concat, t, @str@, @small@, @small@)) out("t", t) out("len", #t, table.maxn(t)) out("pack", table.pack(table.unpack(t, 1, 5)))
""",
    """
local t = {}
local keys = {1, 2, 3, 4, -1, 0, 2^31, 2^31 - 1, 2^53, 1.5, 1e300, "a", "b", true, false, vector.one, vector.zero, -2^31, 5, 6, 7, 8, 9}
for i = 1, 60 do
	local k = keys[(i * @n@ + @n@) % #keys + 1]
	if i % 3 == 0 then t[k] = nil else t[k] = i end
	if i % 7 == 0 then out("len", #t) end
end
out("t", t) for i = #keys, 1, -1 do out("k", t[keys[i]]) end
local n = 0 for k, v in t do n += 1 end out("n", n)
""",
    # weak tables
    """
local w = setmetatable({}, {__mode = "@mode@"})
local keep = {}
for i = 1, @n@ do
	local k = {i}
	if i % 3 == 0 then keep[#keep + 1] = k end
	w[i] = k w[k] = i w["s" .. i] = {i}
end
local n = 0
for k, v in w do n += 1 if n == @n@ then collectgarbage() end end
collectgarbage() collectgarbage()
local c = 0 for k, v in w do c += 1 end
out("weak", c, #keep)
for i = 1, 50 do w[i] = {} end collectgarbage() out("weak", #w)
""",
    # numbers
    """
for _, x in {@edge@, @edge@, @edge@, @n@} do
	for _, y in {@edge@, @edge@, @n@} do
		out("a", x + y, x - y, x * y, x / y, x // y, x % y, x ^ y) out("c", x < y, x <= y, x == y, -x, math.min(x, y), math.max(x, y), math.fmod(x, y), math.pow(x, y))
	end
	out("s", tostring(x), x .. "", tonumber(tostring(x)), math.floor(x), math.ceil(x), math.round(x), math.sign(x), math.abs(x), math.modf(x)) out("f", math.frexp(x)) out("f", math.log(x, 2), math.log(x, 10), math.log(x), math.exp(x), math.sqrt(x))
	out("i", pcall(string.format, "%d %x %5.1f %g %i %c", x, x, x, x, x, x % 256)) out("b", bit32.band(x, 0xffffffff), bit32.bnot(x), bit32.lshift(x, 3), bit32.arshift(x, 1), bit32.rrotate(x, @n@), bit32.countlz(x), bit32.byteswap(x))
end
""",
    """
for i = @edge@, @edge@, @edge@ do tick() out("for", i) if math.random() < 0.3 then break end end
for i = @small2@, @n@, @step@ do tick() local x = i i += 1 out("for", i, x) end
out("for", pcall(function() for i = @v@, @v@, @v@ do tick() end end)) out("for", pcall(function() for i = 1, 3, 0 do tick() end end))
""",
    # strings
    """
local s = @str@
out("sub", s:sub(@edge@, @edge@), s:sub(@small3@, @n@), s:byte(@small3@, @n@)) out("rep", pcall(string.rep, s, @small@)) out("rep", pcall(string.rep, "xy", @huge@)) out("find", pcall(string.find, s, @pat@, @edge@))
out("find", pcall(string.find, s, @str@, @small@, true)) out("match", pcall(string.match, s, @pat@, @small@)) out("split", pcall(string.split, s, @str@)) out("rev", s:reverse(), s:upper(), s:lower(), #s)
out("num", tonumber(s), pcall(tonumber, s, @base@)) out("arith", pcall(function() return s + 1, s * s end)) out("cmp", pcall(function() return s < @str@, s <= @str@, s == @str@ end)) out("utf8", pcall(utf8.len, s, @small@, @small@))
out("utf8", pcall(utf8.codepoint, s, 1, -1)) out("utf8", pcall(utf8.offset, s, @small3@, @small3@)) out("utf8", pcall(function() for p, c in utf8.codes(s) do out("c", p, c) end end)) out("utf8", pcall(utf8.char, @edge@, @n@))
""",
    # buffers
    """
local b = buffer.create(@n@)
for _, at in {0, 1, @n@, @edge@, @edge@} do
	for _, f in {"i8", "u8", "i16", "u16", "i32", "u32", "f32", "f64"} do
		out(f, pcall(buffer["write" .. f], b, at, @edge@)) out(f, pcall(buffer["read" .. f], b, at))
	end
	out("bits", pcall(buffer.readbits, b, at, @n@)) out("bits", pcall(buffer.writebits, b, at, @n@, @edge@)) out("str", pcall(buffer.readstring, b, at, @edge@)) out("str", pcall(buffer.writestring, b, at, @str@, @small@))
	out("fill", pcall(buffer.fill, b, at, @edge@, @small@)) out("copy", pcall(buffer.copy, b, at, b, @small@, @small@))
end
out("b", b, buffer.tostring(b)) out("create", pcall(buffer.create, @hugebuffer@))
""",
    # pack
    """
local f = "@packs@"
out("size", pcall(string.packsize, f)) out("pack", pcall(string.pack, f, @edge@, @edge@, @str@)) out("pack", pcall(string.pack, f, @str@, @edge@, @n@)) out("unpack", pcall(string.unpack, f, @str@, @small@))
out("unpack", pcall(string.unpack, f, string.rep("\\1\\128", 20), @edge@)) local ok, p = pcall(string.pack, "@packs@", @n@, @n@) if ok then out("round", pcall(string.unpack, f, p)) end
""",
    # closing and finalizers
    """
local function body() coroutine.finally(function(...) out("finally", ...) @effect2@ end) coroutine.finally(function(...) out("second", ...) @maybe@ end) local x = coroutine.yield(1) @maybe@ return x, 2 end
local co = coroutine.create(body)
out("co", coroutine.resume(co)) out("co", @co@) out("co", @co@) out("co", coroutine.status(co))
local w = coroutine.wrap(body) out("w", pcall(w)) out("w", pcall(w, 5)) out("w", pcall(w))
""",
    """
local co co = coroutine.create(function() out("self", pcall(coroutine.resume, co)) out("self", pcall(coroutine.close, co)) out("run", coroutine.running() == co, coroutine.isyieldable(), coroutine.status(co)) @maybe@ coroutine.yield(@v@) @maybe@ end)
for i = 1, 3 do out("r", @co@) end
out("x", pcall(coroutine.yield)) out("x", coroutine.isyieldable()) out("x", pcall(coroutine.wrap(function() return coroutine.close(coroutine.running()) end)))
""",
    # environments
    """
local env = setmetatable({}, {__index = getfenv()})
local function f() x = (x or 0) + 1 y = string.rep("a", x) return x, y, math.abs(-x) end
out("env", pcall(setfenv, f, @env@)) out("f", pcall(f)) out("f", pcall(f)) out("env", rawget(env, "x"), x) out("env", pcall(getfenv, @small@) == true) out("env", pcall(setfenv, @small@, env)) out("f", pcall(f))
local g = loadstring("return ... , @lit@") out("load", g and pcall(g, 1, 2)) out("load", loadstring("local x = ", "=chunk")) out("load", loadstring(@str@, @str@) ~= nil)
""",
    # errors with places
    """
local function lvl3(n) error("deep", n) end
local function lvl2(n) lvl3(n) end
for n = -1, 6 do out("lvl", pcall(lvl2, n)) end
out("tb", (debug.traceback("msg", @small3@))) out("info", pcall(debug.info, @small3@, "@infos@")) out("info", pcall(debug.info, lvl2, "@infos@"))
out("xp", xpcall(lvl2, debug.traceback, 1)) out("assert", pcall(assert, @bit@, @v@)) out("assert", pcall(assert)) out("sel", pcall(select, @edge@, 1, 2, 3))
local t = {} out("e", pcall(function() t.a.b = 1 end)) out("e", pcall(function() t.a.b.c() end)) out("e", pcall(function() t:nope() end)) out("e", pcall(function() return t < 1 end)) out("e", pcall(function() return #nil end)) out("e", pcall(function() (nil)() end))
""",
    # collection while things are half done
    """
local t = {}
for i = 1, @n@ do
	t[i] = {string.rep("x", i), function() return i end, buffer.create(i), coroutine.create(function() coroutine.yield(i) end)}
	if i % 5 == 0 then t[i - 3] = nil end
	if i == @n@ then collectgarbage() end
	coroutine.resume(t[i][4])
end
collectgarbage()
for i = 1, #t do if t[i] and i % 9 == 0 then out("t", #t[i][1], t[i][2](), t[i][3], t[i][4], coroutine.resume(t[i][4])) end end
""",
    # clone, freeze and friends
    """
local t = setmetatable({1, 2, a = {}}, @mtpick@)
local c = table.clone(t) c.b = 1 out("clone", c, t, getmetatable(c) == getmetatable(t)) table.freeze(c)
for _, f in {function() c.a = 1 end, function() table.insert(c, 1) end, function() rawset(c, 1, 1) end, function() table.clear(c) end, function() setmetatable(c, nil) end, function() table.sort(c) end, function() table.move(t, 1, 2, 1, c) end, function() c[1] = c[1] end, function() table.remove(c) end, function() for k in c do c[k] = nil end end} do out("frozen", pcall(f)) end
out("clone", pcall(table.clone, setmetatable({}, {__metatable = "locked"}))) out("mt", pcall(setmetatable, setmetatable({}, {__metatable = 1}), {})) out("mt", getmetatable("").__index == string, getmetatable(setmetatable({}, {__metatable = @v@})))
""",
    # dates
    """
for _, x in {0, 86399, 951782400, -1, 1e9, 4102444800, 253402300799, 253402300800, @edge@} do out("d", pcall(os.date, "!%Y-%m-%d %H:%M:%S %j %a %b %p %y %w %U", x)) out("d", pcall(os.date, "!*t", x)) end
out("t", pcall(os.time, {year = 2000, month = @small3@, day = @n@, hour = @small3@, min = @n@, sec = @n@, isdst = @bit@})) out("t", pcall(os.time, {year = @edge@, month = 1, day = 1})) out("t", pcall(os.time, {year = 2001})) out("d", pcall(os.date, "!%@anychar@", 0))
""",
    # require
    """
out("req", pcall(require, @req@)) out("req", pcall(require, @req@)) out("req", pcall(require, @v@))
""",
    # switches that the compiler turns into jumps, and constants
    """
local function f(x) if x == 1 then return "one" elseif x == "a" then return "a" elseif x == nil then return "nil" elseif x == true then return "true" elseif x == @edge@ then return "edge" elseif x ~= x then return "nan" end return "else" end
for _, x in {1, "a", true, false, @edge@, 0/0, @k@} do out("sw", f(x)) end out("sw", f())
local x, y, z = @edge@, @str@, nil out("logic", x and y, x or y, z and x, z or y, not x, not z, x == @edge@, (x and z) or y, if z then x else y) x, y, z = z, x, y out("swap", x, y, z)
local t = {[1] = 1, 2, 3, x = @edge@, [@k@] = 4, @v@} out("cons", t) t.x += 1 t[1] ..= "s" out("cons", t) out("fold", @edge@ + @edge@, @edge@ * @edge@, -@edge@, #@str@, @edge@ < @edge@, @edge@ // @edge@, @edge@ % @edge@, @edge@ ^ @small3@)
""",
]
CHOICES.update({
    "effect2": ["collectgarbage()", "error('again')", "", "", "tick()"], "mtpick": ["mt", "{}", "nil", "{__index = {q = 1}}", "{__eq = function() return true end, __lt = function() return true end}"], "maybe": ["", "", "error('m')", "coroutine.yield('m')"],
    "small2": "0 1 5 -2 3.5".split(), "small3": "0 1 2 3 -1 -2 5 1.5".split(), "step": "1 2 -1 0.1 0.3 7 -0.5".split(), "huge": "0 1 5 1e9 2147483648 536870912 -1 1e300 0/0".split(), "hugebuffer": "0 1 5 1073741825 -1 1e300 0/0 2147483648 1.5".split(),
    "base": "2 8 10 16 36 37 1 0 -1 nil 7.5 1e10".split(), "env": ["env", "nil", "{}", "1"], "lit": ["1", "nil", "{1}", "...", "nope.x", "'s'"], "infos": runtime.INFO, "anychar": list("aAbBcCdDeEfFgGhHIjklLmMnNopPqQrRsStTuUvVwWxXyYzZ%-_0 5"),
    "req": ['"./nope"', '"nope"', '"@self/x"', '"@lune/x"', '""', '"."', '".."', '"./"', '"/etc/x"', '"../../../../../../../../../../../x"', '"./a//b"', '"@"', '"./p0"', '"./x.luau"', '"@std/a/../b"', r'"./a\0b"'],
    "packs": ["b", "i3", ">I2 <i4", "z s1", "!8 b Xd d", "=I16", "c5 x", "f d n", "s2 s4", "i7 I9", "!4 i1 !8 i8", "b Xi4 i4", "j J T", "< i2 > i2", "s", "z", "c0", "X", "Xz", "i17", "c", "!3 i4", "h H l L", "B s1 z", "i8 i8 i8", "I1 I1 I1"],
})
CHOICES["mtpick"] = ["{}", "nil", "{__index = {q = 1}}", "{__eq = function() return true end, __lt = function() return true end}", "mt or {}"]
SLOT = re.compile(r"@(\w+)(?::(\d+))?@")


def fill(rng, template):
    kept = {}

    def pick(m):
        if m.group(2):
            return kept.setdefault((m.group(1), m.group(2)), rng.choice(CHOICES[m.group(1)]))
        return rng.choice(CHOICES[m.group(1)])
    return SLOT.sub(pick, template)


def program(rng, count=None):
    out = rng.choice(["", "", "", "--!optimize 2\n", "--!optimize 0\n"])
    out += runtime.PRELUDE.replace("@SEED@", str(rng.randrange(1000))).replace("@FUEL@", str(rng.choice([300, 1000])))
    for _ in range(count or rng.choice([1, 1, 2, 3])):
        body = fill(rng, rng.choice(TEMPLATES)).strip("\n")
        shape = rng.random()
        if shape < 0.5:
            out += "do\n%s\nend\n" % body
        elif shape < 0.75:
            out += "out(\"run\", pcall(function()\n%s\nend))\n" % body
        elif shape < 0.9:
            out += "do local main = coroutine.wrap(function()\n%s\nend) for i = 1, 4 do out(\"main\", pcall(main, %s)) end end\n" % (body, rng.choice(CHOICES["v"]))
        else:
            out += "for loop = 1, %d do\n%s\nend\n" % (rng.randrange(1, 4), body)
    return out.encode("utf-8")
