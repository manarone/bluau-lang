-- Compare the first search, cached searches and searches after GC with tools/parity.sh run.
-- Vary the pattern as well as the subject so recycled string handles cannot hide a stale match.
local function searches(round)
    local marker = string.char(65 + round)
    for _, n in {63, 64, 65, 255, 256, 257, 511} do
        local text = string.rep("a", n) .. ":no/" .. marker .. marker .. ":yes\0"
        for _, pattern in {
            "()(.-):yes", "([^/]-):yes", "([^/]+):yes", "([^/]*):yes",
            "([a-z]-)%f[:]:yes", "(%u+)%1:", "%z", "[^a:/no]", "[%u]",
            "(" .. marker .. "+):", "^" .. marker, marker .. "%", "never%",
        } do
            for _, from in {1, 2, n} do
                print(pcall(string.find, text, pattern, from))
                print(pcall(string.match, text, pattern, from))
                print(pcall(string.find, text, pattern, from))
            end
        end
    end
end

-- Leave a live coroutine among the free slots. Collect from both the main
-- thread and the coroutine, then reuse the slots and check captured values.
local function churn()
    local garbage = {}
    for i = 1, 1024 do
        garbage[i] = {buffer.create(4), newproxy(), coroutine.create(function() return i end)}
    end
end

for round = 1, 3 do
    churn()
    local co = coroutine.create(function()
        local b = buffer.create(4)
        buffer.writeu32(b, 0, round)
        local function read() return buffer.readu32(b, 0) end
        collectgarbage()
        collectgarbage()
        searches(round)
        coroutine.yield(read())
        return read()
    end)
    print(coroutine.resume(co))
    churn()
    collectgarbage()
    collectgarbage()
    print(coroutine.resume(co))
end

-- Move a valid or malformed character across every alignment of a 32-byte
-- block. A range ending inside it still reads the rest of that character.
for pad = 0, 31 do
    for _, bytes in {"é", "€", "🌲", "\128\128", "\237\160\128", "\244\144\128\128"} do
        local left = string.rep("é", 16) .. string.rep("a", pad)
        local text = left .. bytes .. string.rep("z", 65)
        for i = #left, #left + #bytes + 1 do
            print(utf8.len(text, 1, i))
            print(utf8.len(text, i))
            for _, n in {-33, -32, -31, 0, 31, 32, 33} do
                print(pcall(utf8.offset, text, n, i))
                print(pcall(utf8.offset, text, n))
            end
        end
    end
end
