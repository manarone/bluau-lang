#!/bin/bash
# Instructions of the interpreter for single operations, for upstream and each binary given.
#
#   tests/perf/loops/operations.sh [-c] BINARY...     -c: cycles too, which only say something on a quiet machine
#   ONLY='^get|^call' tests/perf/loops/operations.sh BINARY...     only some, by name
#
# Each operation runs 16 times in a loop, so the loop itself hardly counts. Instructions don't depend on the load of the machine or on where
# the code lies, so this shows in a minute which opcodes a change to the interpreter's loop made longer, also those that it didn't touch:
# all of them share the registers. `empty` is a MOVE, which most of the others contain as well. `measure` has to be on the PATH.
set -euo pipefail
cd "$(dirname "$0")/../../.."
. tools/env.sh
cycles=0; [ "${1:-}" != -c ] || { cycles=1; shift; }
[ $# -gt 0 ] || { sed -n '2,10s/^# \{0,1\}//p' "$0"; exit 2; }
dir=$(mktemp -d); trap 'rm -r "$dir"' EXIT
printf '%-16s%16s' '' upstream; for b in "$@"; do printf '%16s' "$(basename "$b")"; done; echo
# name | iterations | what comes before the loop | the operation | what comes after the loop
while IFS='|' read -r name n setup op after; do
    [[ $name =~ ${ONLY:-.} ]] || continue
    { echo "local function run() $setup for i = 1, $n do"; for ((i = 0; i < 16; i++)); do echo "$op"; done; echo "end ${after:-} end run()"; } >"$dir/$name.luau"
    printf '%-16s' "$name"
    for b in "$LUAU_REF/build/luau" "$@"; do
        flag=; [ "$b" = "$LUAU_REF/build/luau" ] || flag=--no-codegen
        measure -n $((cycles ? 5 : 1)) "$b" $flag "$dir/$name.luau" | awk -v ops=$((n * 16)) -v c=$cycles '{ if (c) printf "%9.1f %6.2f", $1 * 1e6 / ops, $2 * 1e6 / ops; else printf "%16.1f", $1 * 1e6 / ops }'
    done
    echo
done <<'OPS'
empty|2000000|local v local w = 1|v = w
add|2000000|local a, b, v = tonumber("1.5"), tonumber("2")|v = a + b
add_const|2000000|local a, v = tonumber("1.5")|v = a + 1
mul|2000000|local a, b, v = tonumber("1.5"), tonumber("2")|v = a * b
div|2000000|local a, b, v = tonumber("1.5"), tonumber("2")|v = a / b
mod|2000000|local a, b, v = tonumber("7"), tonumber("4")|v = a % b
minus|2000000|local a, v = tonumber("1.5")|v = -a
not|2000000|local a, v = tonumber("1.5")|v = not a
less|2000000|local a, b, v = tonumber("1.5"), tonumber("2")|if a < b then v = a end
equal|2000000|local a, b, v = tonumber("1.5"), tonumber("2")|if a == b then v = a end
equal_name|2000000|local a, v = tostring("x")|if a == "y" then v = a end
truth|2000000|local a, v = tonumber("1.5")|if a then v = a end
load_const|2000000|local v|v = 1.5
upvalue_get|2000000|local u = tonumber("1") u = u + 1 local function g() local v|v = u|end g()
upvalue_set|2000000|local u = tonumber("1") local function g() local v = 2|u = v|end g()
global_get|2000000|xglobal = 1 local v|v = xglobal
global_set|2000000|xglobal = 1 local v = 2|xglobal = v
length_table|2000000|local t, v = {1,2,3}|v = #t
length_string|2000000|local t, v = tostring("abc")|v = #t
concat|500000|local a, b, v = tostring("ab"), tostring("cd")|v = a .. b
closure|500000|local a, v = tonumber("1")|v = function() return a end
call|1000000|local a, v = tonumber("1") local function f(x) return x end|v = f(a)
call_none|1000000|local function f() end|f()
call_method|1000000|local C = {} C.__index = C function C.m(s) end local o = setmetatable({x=1}, C)|o:m()
call_vararg|500000|local a, v = tonumber("1") local function f(...) return ... end|v = f(a, a)
floor|1000000|local a, v = tonumber("1.5")|v = math.floor(a)
max|1000000|local a, b, v = tonumber("1.5"), tonumber("2")|v = math.max(a, b)
band|1000000|local a, b, v = tonumber("15"), tonumber("2")|v = bit32.band(a, b)
byte|1000000|local a, v = tostring("abc")|v = string.byte(a, 2)
sub|500000|local a, v = tostring("abcdef")|v = string.sub(a, 2, 3)
type|1000000|local a, v = tostring("abc")|v = type(a)
loop_empty|1000000|local n = tonumber("1")|for j = 1, n do end
loop_ipairs|100000|local t, v = table.create(16, 1)|for _, x in ipairs(t) do v = x end
loop_array|100000|local t, v = table.create(16, 1)|for _, x in t do v = x end
loop_names|100000|local t, v = {a=1,b=2,c=3,d=4,e=5,f=6,g=7,h=8}|for _, x in t do v = x end
loop_pairs|100000|local t, v = {a=1,b=2,c=3,d=4,e=5,f=6,g=7,h=8}|for _, x in pairs(t) do v = x end
new_empty|500000|local v|v = {}
new_array|500000|local a, v = tonumber("1")|v = {a, a, a}
new_fields|500000|local a, v = tonumber("1")|v = {x = a, y = a}
new_computed|20000|local n, a, v = {}, tonumber("1") for i = 1, 16 do n[i] = "k" .. i end|v = {} for j = 1, 16 do v[n[j]] = a end
append|100000|local a, v = tonumber("1")|v = {} for j = 1, 8 do v[j] = a end
insert|100000|local a, v = tonumber("1")|v = {} for j = 1, 8 do table.insert(v, a) end
gettn|2000000|local t, v = {1,2,3,4,5}|v = t[3]
settn|2000000|local t, v = {1,2,3,4,5}, 9|t[3] = v
getks_hit|2000000|local t = {a=1,b=2,c=3} t.d = 4 local v|v = t.d
getks_index|2000000|local C = {} C.__index = C function C.m(s) end C.f = 1 local o = setmetatable({x=1,y=2}, C) local v|v = o.f
getks_nil|2000000|local t = {a=1,b=2,c=3} t.d = 4 local v|v = t.zz
getks_none|1000000|local t = {a=1,b=2,c=3,d=nil} t.d = nil local v = 1|v = t.d
gett_num|2000000|local t = {1,2,3,4,5} t[6] = 1 local k = tonumber("3") local v|v = t[k]
gett_str|2000000|local t = {a=1,b=2,c=3} t.d = 4 local k = "d" local v if os.clock() < 0 then k = "a" end|v = t[k]
gett_table|2000000|local t = {} local ks = {} for i=1,20 do ks[i] = {} t[ks[i]]=1 end local k = ks[7] local v|v = t[k]
setks_hit|2000000|local t = {a=1,b=2,c=3} t.d = 4 local v = 5|t.d = v
setks_new|500000|local v = 5|do local t = {} t.x = v t.y = v end
setks_toggle|1000000|local t = {a=1,b=2,c=3,d=1} local v = 1|t.d = nil t.d = v
setks_toggle_mt|1000000|local C = {} C.__index = C function C.m() end local t = setmetatable({a=1,b=2,c=3,d=1}, C) local v = 1|t.d = nil t.d = v
sett_num|2000000|local t = {1,2,3,4,5} t[6] = 1 local k = tonumber("3") local v = 9|t[k] = v
sett_str|2000000|local t = {a=1,b=2,c=3} t.d = 4 local k = "d" local v = 1 if os.clock() < 0 then k = "a" end|t[k] = v
grow|200000|local v = 1 local a = {}|a[1] = {} do local t = a[1] t.left = v t.right = v end
OPS
