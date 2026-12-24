"""Mutations of upstream's scripts and of the snippets in its unit tests."""
import os
import re

TOKEN = re.compile(rb"--\[(=*)\[.*?\]\1\]|--[^\n]*|\[(=*)\[.*?\]\2\]|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`"
                   rb"|0[xXbB][0-9a-fA-F_]+|\d[\d_.]*(?:[eE][+-]?\d+)?|[A-Za-z_]\w*|\.\.\.|\.\.=|//=|\.\.|//|::|->|[=~<>]=|[-+*/%^]=|\s+|.", re.S)
RAW = re.compile(r'R"([A-Za-z_]*)\((.*?)\)\1"', re.S)

NUMBERS = b"""0 1 -1 2 255 256 257 127 128 65535 65536 32767 32768 2147483647 2147483648 4294967295 4294967296 9007199254740992 9007199254740993
9223372036854775807 9223372036854775808 18446744073709551615 18446744073709551616 1e308 1e309 1e-324 5e-324 0x7fffffff 0x80000000 0xffffffff
0xffffffffffffffff 0x1ffffffffffffffff 0b11111111 0x 0b 1e 1..2 0.5 -0.0 1e15 1e16 1e17 1e21 1e22 3.0000000000000001 200 201 199 8388607 8388608 16777216""".split()
TOKENS = b"""and break do else elseif end false for function if in local nil not or repeat return then true until while continue type export typeof read write
const class public open extends declare extern self + - * / // % ^ # == ~= <= >= < > = ( ) { } [ ] ; : , . .. ... -> :: | & ? @ += -= *= /= //= %= ^= ..= <<
>> ! $ \\ ` ' " [[ ]] [=[ ]=] -- --[[ --!strict --!nonstrict --!nocheck --!nolint --!optimize --!native @native @checked @deprecated @[ any unknown never
number string boolean buffer vector thread table error keyof index setmetatable types.unionof 0 1 "" 'a' {} _ goto""".split()
BYTES = [b"\0", b"\r", b"\r\n", b"\n", b"\xff", b"\xc3", b"\xe2\x80", b"\xf0\x9f\x98\x80", b"\xe2\x80\xae", b"\xc2\xa0", b"\x7f", b"\x1b", b"\t", b"\v", b"\f", b"\xef\xbb\xbf", b"\\", b"\\u{", b"\\x", b"\\z", b"\\999", b"\xcd\xbe", b"\xe2\x89\xa0"]


def corpus(root):
    """Every script of upstream and every raw string in its unit tests, as (name, bytes), sorted by name."""
    found = []
    for folder in ("tests", "bench", "fuzz", "CLI", "extern"):
        for path, dirs, files in os.walk(os.path.join(root, folder)):
            dirs[:] = sorted(d for d in dirs if d != "build")
            for f in sorted(files):
                full = os.path.join(path, f)
                if f.endswith((".luau", ".lua")):
                    with open(full, "rb") as h:
                        found.append((os.path.relpath(full, root), h.read()))
                elif f.endswith(".cpp") and folder == "tests":
                    with open(full, encoding="utf-8", errors="replace") as h:
                        for i, m in enumerate(RAW.finditer(h.read())):
                            if len(m.group(2)) > 8:
                                found.append(("%s#%d" % (os.path.relpath(full, root), i), m.group(2).encode("utf-8")))
    return found


def tokens(source):
    return [m.group(0) for m in TOKEN.finditer(source)]


def nested(rng):
    """Deeply nested or very long programs. The parser and the later passes have limits for these."""
    n = rng.choice([10, 50, 100, 150, 190, 199, 200, 201, 250, 255, 256, 300, 500, 900, 999, 1000, 1001, 1100, 2000, 5000])
    a, b = rng.choice([
        (b"(", b")"), (b"{", b"}"), (b"-", b""), (b"not ", b""), (b"#", b""), (b"f(", b")"), (b"function() return ", b" end"), (b"a..", b""), (b"1+", b""), (b"2^", b""),
        (b"x and ", b""), (b"x or ", b""), (b"{a=", b"}"), (b"{[", b"]=1}"), (b"a[", b"]"), (b"if a then b else ", b""), (b"`{", b"}`"), (b"(a)", b""), (b"a.b.", b""), (b"(1+", b")"),
        (b"a == ", b""), (b"a(b)", b""), (b"f{", b"}"), (b"(", b" :: any)")])
    c = rng.random()
    head = rng.choice([b"", b"--!strict\n", b"--!nonstrict\n"])
    if c < 0.45:
        return head + b"local a, b, f, x\nlocal y = " + a * n + rng.choice([b"1", b"a", b"x", b""]) + b * n + b"\nreturn y\n"
    if c < 0.6:
        a, b = rng.choice([(b"do ", b" end"), (b"if a then ", b" end"), (b"while a do ", b" end"), (b"repeat ", b" until a"), (b"for i = 1, 2 do ", b" end"), (b"function f() ", b" end"),
                           (b"local function f() ", b" end"), (b"if a then else ", b" end"), (b"for k in a do ", b" end")])
        return head + b"local a\n" + a * n + b"a = 1" + b * n
    if c < 0.75:
        a, b = rng.choice([(b"{", b"}"), (b"(", b")"), (b"number | ", b""), (b"{a: ", b"}"), (b"() -> ", b""), (b"string & ", b""), (b"(", b")?"), (b"typeof(", b")"), (b"Array<", b">"), (b"{[string]: ", b"}"),
                           (b"(number) -> (", b")"), (b"'a%d' | " % n, b"")])
        return head + b"type Array<T> = {T}\ntype X = " + a * n + rng.choice([b"number", b"any", b"X"]) + b * n + b"\nlocal x: X = nil :: any\nlocal y: X = x\nreturn x\n"
    parts = {
        0: lambda: b"\n".join(b"local v%d = %d" % (i, i) for i in range(n)),
        1: lambda: b"local t = {" + b", ".join(b"%d" % i for i in range(n * 5)) + b"}",
        2: lambda: b"local t = {" + b", ".join(b"k%d = %d" % (i, i) for i in range(n * 3)) + b"}",
        3: lambda: b"f(" + b", ".join(b"%d" % i for i in range(n)) + b")",
        4: lambda: b"local s = \"" + b"x" * (n * 97) + b"\"",
        5: lambda: b"local " + b"n" * (n * 30) + b" = 1\nreturn " + b"n" * (n * 30),
        6: lambda: b"local function f(" + b", ".join(b"a%d" % i for i in range(n)) + b") end",
        7: lambda: b"local a\n" + b"\n".join(b"if a == %d then a = 1 end" % i for i in range(n)),
        8: lambda: b"local a\nif a then\n" + b"".join(b"elseif a == %d then a = %d\n" % (i, i) for i in range(n)) + b"end",
        9: lambda: b"\n".join(b"local v%d = 1\nlocal function f%d() return v%d end" % (i % 90, i % 90, i % 90) for i in range(n)),
        10: lambda: b"local t = {}\n" + b"\n".join(b"t.k%d = 'v%d'" % (i, i) for i in range(n)),
        11: lambda: b"local a = " + b" .. ".join(b"'%d'" % i for i in range(n)),
        12: lambda: b"\n" * (n * 60) + b"local x = 1 + nil",
        13: lambda: b" " * (n * 60) + b"local x: string = 1",
        14: lambda: b"local x = " + b"+".join(b"f%d()" % i for i in range(n)),
        15: lambda: b"type T = " + b" | ".join(b"'s%d'" % i for i in range(n)) + b"\nlocal x: T = 'nope'",
        16: lambda: b"local function f()\n" + b"".join(b"local u%d = v\n" % i for i in range(n)) + b"end",
        17: lambda: b"while x do\n" + b"x = x + 1\n" * (n * 30) + b"end",
        18: lambda: b"local x\n" + b"x = {x}\n" * n,
        19: lambda: b"local a = {}\n" + b"a.b.c.d(1)(2):e'x'.f[g] += 1\n" * min(n, 300),
    }
    return head + parts[rng.randrange(len(parts))]() + b"\n"


def mutate(rng, source, others, size=40000):
    """One to a few changes. `others` answers another source for splicing, `size` is about how long the result may be."""
    if len(source) > size:
        start = source.find(b"\n", rng.randrange(len(source) - size)) + 1 if rng.random() < 0.7 else 0
        source = source[start:start + size]
    for _ in range(rng.choice([1, 1, 1, 2, 2, 3, 5, 9])):
        c = rng.random()
        if c < 0.08:
            at = rng.randrange(len(source) + 1)
            source = source[:at] if rng.random() < 0.7 else source[at:]
        elif c < 0.17:
            at = rng.randrange(len(source) + 1)
            source = source[:at] + rng.choice(BYTES) * rng.choice([1, 1, 1, 2, 5]) + source[at + rng.choice([0, 0, 1]):]
        elif c < 0.22 and source:
            at = rng.randrange(len(source))
            source = source[:at] + bytes([source[at] ^ (1 << rng.randrange(8))]) + source[at + 1:]
        elif c < 0.42:
            lines = source.split(b"\n")
            i = rng.randrange(len(lines))
            n = rng.choice([1, 1, 1, 2, 3, 8])
            k = rng.random()
            if k < 0.35:
                del lines[i:i + n]
            elif k < 0.6:
                lines[i:i] = lines[i:i + n] * rng.choice([1, 1, 2, 5])
            elif k < 0.8:
                j = rng.randrange(len(lines))
                lines[i], lines[j] = lines[j], lines[i]
            else:
                other = others().split(b"\n")
                j = rng.randrange(len(other))
                lines[i:i] = other[j:j + rng.choice([1, 2, 5, 20])]
            source = b"\n".join(lines)
        else:
            ts = tokens(source)
            if not ts:
                source = nested(rng)
                continue
            i = rng.randrange(len(ts))
            k = rng.random()
            if k < 0.22:
                del ts[i:i + rng.choice([1, 1, 1, 2, 4, 10])]
            elif k < 0.34:
                ts[i:i] = ts[i:i + rng.choice([1, 2, 3, 6, 20])]
            elif k < 0.46:
                ts.insert(i, b" " + rng.choice(TOKENS) + b" ")
            elif k < 0.56:
                ts[i] = b" " + rng.choice(TOKENS) + b" "
            elif k < 0.70:
                numbers = [j for j, t in enumerate(ts) if t[0:1].isdigit()]
                if numbers:
                    ts[rng.choice(numbers)] = rng.choice(NUMBERS)
            elif k < 0.82:
                # exchange two names, which keeps the syntax
                names = [j for j, t in enumerate(ts) if t[0:1].isalpha()]
                if len(names) > 1:
                    a, b = rng.choice(names), rng.choice(names)
                    ts[a], ts[b] = ts[b], ts[a]
            elif k < 0.9:
                other = tokens(others())
                if other:
                    j = rng.randrange(len(other))
                    ts[i:i] = other[j:j + rng.choice([1, 3, 10, 40])]
            elif k < 0.95:
                j = rng.randrange(len(ts))
                a, b = min(i, j), max(i, j)
                ts[a:b] = ts[a:b][:4000] * 2 if rng.random() < 0.5 else ts[a:b][::-1][:4000]
            else:
                ts[i] = ts[i] * rng.choice([2, 10, 300])
            source = b"".join(ts)
    return source
