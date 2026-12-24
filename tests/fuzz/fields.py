"""Random programs that read, write, add and remove fields with constant names, on objects of changing layouts and classes.

The interpreter remembers in an instruction where it found a field (vm/access.blood). Here the same few instructions meet objects
with the same layout, with another one, without the field, with a dead key in its place, or of another class.
"""

NAMES = ["x", "y", "z", "a", "b", "name", "next", "count", "alpha", "beta", "value", "n", "year", "f", "g", "h", "__index", "__newindex"]

# Tables that library functions make, some of them with a field already. Whatever writes a field itself has to do it like an assignment.
LIBRARY_TABLES = ["table.pack(i, i)", "table.pack()", "table.pack(i, nil, i)", "table.pack(string.byte('abc', 1, -1))", "table.move({1, 2, 3}, 1, 3, 2, {n = i})",
                  "string.split('a,b,c', ',')", "os.date('!*t', i * 100000)", "table.clone(table.pack(i))", "table.clone({n = i, x = 1})", "table.clone(table.freeze({n = i}))",
                  "select(2, pcall(error, {n = i}))", "coroutine.wrap(function() coroutine.yield({n = i}) end)()", "(function(...) return {...} end)(i, i, i)"]


def program(r):
    names = r.sample(NAMES[:15], r.randint(3, 11))
    out = []
    w = out.append
    w("local out = {}")
    w("local function say(...) local s = {} for i = 1, select('#', ...) do local v = select(i, ...) s[i] = type(v) == 'function' and 'fn' or type(v) == 'table' and 't' .. tostring(rawget(v, 'id')) or tostring(v) end out[#out + 1] = table.concat(s, ' ') end")
    nclass = r.randint(1, 4)
    for c in range(nclass):
        base = r.choice(["nil"] + [f"C{b}" for b in range(c)])
        w(f"local C{c} = {{id = 'C{c}'}}")
        style = r.randint(0, 4)
        if style <= 2:
            w(f"C{c}.__index = C{c}")
        elif style == 3:
            w(f"C{c}.__index = function(t, k) return k .. '?' end")
        else:
            w(f"C{c}.__index = {{{r.choice(names)} = 'far{c}'}}")
        if r.random() < 0.2:
            w(f"C{c}.__newindex = function(t, k, v) rawset(t, k, if v == nil then nil elseif type(v) == 'table' or type(v) == 'function' then type(v) else tostring(v) .. '!') end")
        if base != "nil":
            w(f"setmetatable(C{c}, {base})")
        for n in r.sample(names, r.randint(0, len(names))):
            w(f"function C{c}.{n}(self, p) return 'C{c}.{n}' end" if r.random() < 0.6 else f"C{c}.{n} = '{c}{n}'")
    makers = []
    for m in range(r.randint(2, 6)):
        fields = r.sample(names, r.randint(0, min(6, len(names))))
        cls = r.choice(["nil"] + [f"C{c}" for c in range(nclass)])
        style = r.randint(0, 5)
        body = []
        if style == 0:
            body.append("local o = {id = i" + "".join(f", {f} = i" for f in fields) + "}")
            fields = []
        elif style == 1:
            body.append("local o = {}")
        elif style == 2:
            body.append("local o = {id = i}")
        elif style >= 4:
            body.append(f"local o = {r.choice(LIBRARY_TABLES)}")
        else:
            body.append(f"local o = table.create({r.randint(0, 3)}, i)")
        early = r.random() < 0.5
        if cls != "nil" and early:
            body.append(f"setmetatable(o, {cls})")
        for f in fields:
            v = r.choice(["i", "i", "i", "'s'", "nil", "{id = i}"])
            body.append((f"if i % {r.randint(2, 4)} == 0 then o.{f} = {v} end") if r.random() < 0.3 else f"o.{f} = {v}")
        if cls != "nil" and not early:
            body.append(f"setmetatable(o, {cls})")
        w(f"local function make{m}(i) {' '.join(body)} return o end")
        makers.append(m)
    funcs = []
    for k in range(r.randint(3, 8)):
        lines = []
        for _ in range(r.randint(1, 4)):
            n = r.choice(names)
            kind = r.randint(0, 9)
            if kind <= 3:
                lines.append(f"say('{n}', o.{n})")
            elif kind == 4:
                lines.append(f"o.{n} = i")
            elif kind == 5:
                lines.append(f"o.{n} = nil")
            elif kind == 6:
                lines.append(f"if type(o.{n}) == 'number' then o.{n} += 1 end")
            elif kind == 7:
                lines.append(f"if type(o.{n}) == 'function' then say(o:{n}(i)) end")
            elif kind == 8:
                lines.append(f"if rawget(o, '{n}') == nil then o.{n} = {r.choice(['i', chr(39) + 'new' + chr(39), 'false'])} end")
            else:
                m = r.choice(names)
                lines.append(f"o.{n}, o.{m} = o.{m}, o.{n}")
        w(f"local function use{k}(o, i) {' '.join(lines)} end")
        funcs.append(k)
    w("local objs = {}")
    w(f"for i = 1, {r.randint(6, 40)} do")
    for j, m in enumerate(makers):
        w(f"  if i % {len(makers)} == {j} then objs[i] = make{m}(i) end")
    w("end")
    w(f"for round = 1, {r.randint(2, 5)} do for i, o in objs do")
    # A removed key that is added again after a collection goes elsewhere. Collections come at other times than upstream's
    # (docs/differences.md), so these come often enough that there are no others.
    w("  if i % 3 == 0 then collectgarbage() end")
    for k in funcs:
        w(f"  if (i + round) % {r.randint(1, 4)} == 0 then use{k}(o, i) end")
    w("  if i % 7 == round then")
    for _ in range(r.randint(1, 5)):
        c = f"C{r.randrange(nclass)}"
        n = r.choice(names)
        w("    " + r.choice([
            f"{c}.{n} = 'changed' .. round", f"{c}.{n} = nil", f"function {c}.{n}(self) return round end",
            f"{c}.__index = C{r.randrange(nclass)}", f"{c}.__index = nil", f"{c}.__index = {c}",
            f"setmetatable(o, {c})", "setmetatable(o, nil)", f"objs[i] = table.clone(o)", "table.clear(o)", f"o[{r.randint(1, 5)}] = i",
            f"o['{n}'] = 'dyn'", f"o[string.rep('q', i % 9)] = i", f"rawset({c}, '{n}', 'raw')", "table.freeze(table.clone(o))",
            f"for j = 1, 9 do o['k' .. j] = j end", f"for j = 1, 9 do o['k' .. j] = nil end",
            f"{c}.__newindex = {{}}", f"{c}.__newindex = nil", f"{c}['m' .. round] = 1"]))
    w("  end")
    if r.random() < 0.3:
        w(f"  if i == {r.randint(1, 6)} then G{r.randrange(3)} = (G{r.randrange(3)} or 0) + i say(G0, G1, G2) end")
    w("end end")
    w("for i, o in objs do local n = 0 for k, v in pairs(o) do n += 1 if type(v) ~= 'table' and type(v) ~= 'function' then say(i, k, v) else say(i, k) end end say(n) end")
    w("for _, l in out do print(l) end")
    return ("\n".join(out) + "\n").encode("utf-8")
