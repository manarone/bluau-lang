"""Functions of the table and the base library with arguments whose metamethods count, fail or change something.

By the agent for the table library. Each call has one of several forms: directly, from a local, in a pcall, inside an order function, inside a
metamethod or as the head of a loop. Afterwards every table that took part is searched, extended and shrunk again.
"""

PRELUDE = r"""local log = {}
local function note(s) if #log < 60 then log[#log + 1] = s end end
local function all(id, act)
	local function f(name, result) return function(a, b) note(name .. id) if act then act() end return result end end
	return {__index = f("index", nil), __newindex = f("newindex"), __len = f("len", 2), __eq = f("eq", true), __lt = f("lt", true), __le = f("le", true), __unm = f("unm", 1), __add = f("add", 1), __concat = f("concat", "c"), __call = f("call", 1), __iter = function(t) note("iter" .. id) return next, {7} end, __tostring = f("tostring", "obj"), __type = "fancy", __name = "n"}
end
local M, E, P = all("m"), all("e", function() error("from metamethod", 0) end), {__metatable = "locked"}
local function make(k)
	if k == 1 then return {} elseif k == 2 then return {1, 2, 3} elseif k == 3 then return {5, 4, 3, 2, 1, x = 1} elseif k == 4 then return {1, nil, 3} elseif k == 5 then return setmetatable({3, 1, 2}, M)
	elseif k == 6 then return setmetatable({3, 1, 2}, E) elseif k == 7 then return table.freeze({3, 2, 1}) elseif k == 8 then return setmetatable({1, 2}, P) elseif k == 9 then return table.create(5) elseif k == 10 then return {"b", "a", "c"}
	elseif k == 11 then return {setmetatable({}, M), setmetatable({}, M)} elseif k == 12 then return {1, "x", 2} elseif k == 13 then local t = {1, 2, 3, 4} t[4] = nil return t elseif k == 14 then return setmetatable({}, {__index = {9, 8, x = 1}})
	elseif k == 15 then return {[2] = 1, [3] = 2, n = 4} elseif k == 16 then return {setmetatable({v = 2}, M), {v = 1}, setmetatable({v = 0}, E)} elseif k == 17 then return newproxy(true) elseif k == 18 then return vector.create(1, 2, 3) end
end
local names, tostr, protected = {}, tostring, pcall
local function tos(v) local _, s = protected(tostr, v) return tostr(s) end
local function show(v, d)
	if type(v) == "table" then
		if d > 1 then return "{}" end
		local s = {} for i = 1, 7 do s[i] = show(rawget(v, i), d + 1) end
		return "{" .. table.concat(s, ",") .. " x=" .. tos(rawget(v, "x")) .. " n=" .. tos(rawget(v, "n")) .. " #" .. rawlen(v) .. (if table.isfrozen(v) then "!" else "") .. "}"
	end
	if type(v) == "function" or type(v) == "userdata" or type(v) == "thread" then return type(v) end
	return tos(v)
end
-- uses a table again: every key has to be found, before and after it grows and shrinks
local function again(t)
	if type(t) ~= "table" then return "" end
	local s = {}
	for round = 1, 3 do
		local n, lost = 0, 0
		for k, v in next, t do n += 1 if not rawequal(rawget(t, k), v) and v == v then lost += 1 end if type(k) ~= "table" and n < 9 then s[#s + 1] = tos(k) end end
		s[#s + 1] = "/" .. n .. (if lost > 0 then " LOST " .. lost else "") .. " #" .. rawlen(t)
		if table.isfrozen(t) then break end
		if round == 1 then rawset(t, "zz", 1) rawset(t, rawlen(t) + 1, "end") rawset(t, "k" .. n, 2) rawset(t, -1, 3) else rawset(t, "zz", nil) rawset(t, rawlen(t), nil) rawset(t, "n", nil) end
	end
	return table.concat(s, " ")
end
local function out(id, a, b, c, ...)
	local n = select("#", ...) local s = {}
	for i = 1, n do s[i] = show((select(i, ...)), 0) end
	print(id, n, table.concat(s, " "), "|", show(a, 0), show(b, 0), show(c, 0), "|", table.concat(log, " ")) log = {}
	local r = {...} for i = 1, n do if type(r[i]) == "table" then print("", again(r[i])) end end
	print("", again(a), again(b), table.concat(log, " ")) log = {}
end
local calls = 0
local lt = function(a, b) calls += 1 if calls > 200 then calls = 0 error("enough", 0) end note("f") return tostring(a) < tostring(b) end
local field = function(a, b) return a.v < b.v end"""

FUNCTIONS = {"table.insert":(2,3),"table.remove":(1,3),"table.sort":(1,3),"table.pack":(0,3),"table.unpack":(1,3),"table.move":(4,5),"table.create":(1,2),"table.find":(2,3),"table.clear":(1,1),"table.freeze":(1,1),"table.isfrozen":(1,1),"table.clone":(1,2),"table.concat":(1,4),"table.maxn":(1,1),"table.getn":(1,1),"table.foreach":(2,2),"table.foreachi":(2,2),
"rawget":(2,2),"rawset":(3,3),"rawequal":(2,2),"rawlen":(1,1),"typeof":(1,1),"type":(1,1),"getmetatable":(1,1),"setmetatable":(2,2),"next":(1,2),"select":(2,3),"ipairs":(1,1),"pairs":(1,1),"tostring":(1,1),"tonumber":(1,2),"assert":(1,2),"unpack":(1,3)}
NUMBERS = ["0","1","2","3","4","-1","1.5","2.9","0/0","1e10","-1e10","2^31","nil",'"2"']


def argument(r, i, f):
    x=r.random()
    if f in("table.sort","table.foreach","table.foreachi") and i==1: return r.choice(["lt","lt","field","nil","1","print","function(a, b) return a < b end","function(a, b) return a > b end","function(a, b) local x = a.sub.v return a < b end","function(a, b) local x, y = a.v, b[1] return a.v < b.v end","function(a, b) local n = #a return a.v < b.v end","function(a, b) local x = -a return tostring(a) < tostring(b) end","function(a, b) local x = E[a] return a < b end","function(a, b) local x = M[a] return a < b end","function(a, b) return A[a] < A[b] end","function(a, b) local x = C.none.y return a > b end","function(a, b) note('g') end","function(a, b) error('in f', 0) end","A","M","function(a, b) B = a return true end"])
    if f=="rawset" and i==1: return r.choice(NUMBERS+['"x"','"n"','"zz"',"true","2","3","vector.one"]) # (the order of tables as keys depends on addresses)
    if i==0 or (f in("table.move",) and i==4) or f in("rawequal","table.find") and x<0.5: return r.choice(["A","A","A","A","B"]) if x<0.93 else r.choice(["nil","1",'"s"',"C"])
    if f in("table.create","select") and i==0: return r.choice(NUMBERS)
    return r.choice(NUMBERS) if x<0.6 else r.choice(["A","B","C",'"x"','"a"',"true","lt","{}","A[1]","B[1]"])


def program(r, size=None):
    lines = [PRELUDE]
    for n in range(r.choice([5, 40, 150])):
        f=r.choice(list(FUNCTIONS)); lo,hi=FUNCTIONS[f]; k=r.randint(lo,hi) if r.random()<0.94 else r.randint(0,5)
        a=[argument(r, i, f) for i in range(k)]
        if r.random()<0.05 and a and f!="rawset": a[-1]="table.unpack(A)" if r.random()<0.5 else "(function() return 1, 2 end)()"
        call="%s(%s)"%(f,", ".join(a)); form=r.choice(["direct","direct","local","pcall","meta","order","loop"])
        if form=="local": call="F(%s)"%", ".join(a)
        ret=r.choice(["return %s","local x = %s return x","local x, y, z = %s return x, y, z","return (%s)","%s","return %s, 5"])%call
        if form=="loop": ret="local s = 0 for k, v in %s do s += 1 if s > 9 then break end note(show(k, 2) .. '=' .. show(v, 2)) end return s"%call
        if form=="meta": ret="local o = setmetatable({}, {__index = function() %s end}) return o.x"%ret
        if form=="order": ret="local q = {2, 1} table.sort(q, function(a1, b1) %s end) return q[1]"%ret if not ret.startswith(call) else ret
        body="local F = %s local function g() %s end return g()"%(f,ret)
        if form=="pcall": body="return pcall(%s%s)"%(f,"".join(", "+x for x in a))
        lines.append("do calls = 0 local A, B, C = make(%d), make(%d), make(%d) out(%d, A, B, C, pcall(function() %s end)) end"%(r.randint(1,18),r.randint(1,18),r.choice([1,2,5,6,17,18]),n,body))
    return "\n".join(lines).encode("utf-8") + b"\n"
