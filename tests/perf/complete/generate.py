#!/usr/bin/env python3
"""generate.py FOLDER: writes the scripts that measure.py uses beside upstream's benchmarks. Always the same ones."""
import os
import sys


def table(n):
    """A big table literal with a type, and functions that look into it."""
    out = ["type Item = { name: string, price: number, tags: { string }, stock: { count: number, limit: number? } }", "local items = {"]
    for i in range(n):
        out.append(f'    item{i} = {{ name = "item {i}", price = {i * 7 % 100}, tags = {{ "a{i % 9}", "b" }}, stock = {{ count = {i}, limit = {i + 5} }} }},')
    out += ["}", "local total = 0"]
    for i in range(0, n, 10):
        out += [f"local function use{i}(factor: number): number", f"    local item = items.item{i}",
                "    total += item.price * factor + item.stock.count", f"    return items.item{i + 3}.price + #item.name", "end"]
    return out + ["return items"]


def union(n):
    """A tagged union of many tables, taken apart again."""
    out = [f'type Node{i} = {{ kind: "k{i}", id: number, name: string, value{i}: number, next: Node?, extra: {{ a: Node{i}?, b: string | number }} }}' for i in range(n)]
    out.append("type Node = " + " | ".join(f"Node{i}" for i in range(n)))
    out.append("type Kind = " + " | ".join(f'"k{i}"' for i in range(n)))
    out += ["local function walk(node: Node, kind: Kind, depth: number): number", "    local sum = 0"]
    for i in range(n):
        out += [f'    if node.kind == "k{i}" then', f"        sum += node.value{i} + node.id", "        local extra = node.extra", "        if node.next then sum += node.next.id end", "    end"]
    out += ["    return sum", "end"]
    for i in range(n):
        out += [f'local n{i}: Node = {{ kind = "k{i}", id = {i}, name = "n", value{i} = {i}, next = nil, extra = {{ a = nil, b = "x" }} }}', f'print(walk(n{i}, "k{i}", 1), n{i}.id, n{i}.name)']
    return out


def classes(depth, methods):
    """A chain of classes made of metatables, each with its own methods and fields."""
    out = []
    for d in range(depth):
        out += [f"local Class{d} = {{}}", f"Class{d}.__index = Class{d}"]
        if d:
            out.append(f"setmetatable(Class{d}, {{ __index = Class{d - 1} }})")
        out += [f"function Class{d}.new(id: number)", f"    local self = setmetatable({{}}, Class{d})", "    self.id = id", f"    self.field{d} = {{ x = id, y = id * 2 }}", '    self.name = "object"', "    return self", "end",
                f"export type Class{d} = typeof(Class{d}.new(1))"]
        for m in range(methods):
            out += [f"function Class{d}.method{d}_{m}(self: Class{d}, other: Class{d}, scale: number): number", f"    local field = self.field{d}",
                    f"    local value = field.x * scale + other.field{d}.y", "    if value > 100 then return value end",
                    f"    return self.id + value + {'self:method%d_%d(other, scale)' % (d, m - 1) if m else 'other.id'}", "end"]
        out += [f"local object{d} = Class{d}.new({d})", f"print(object{d}:method{d}_0(object{d}, 2), object{d}.name)"]
    return out + [f"return Class{depth - 1}"]


def code(lines):
    """Typed code as people write it: small functions, tables of records, callbacks, strings."""
    out = ["--!strict", "type Point = { x: number, y: number }", "type Shape = { name: string, points: { Point }, visible: boolean, parent: Shape? }",
           "local shapes: { Shape } = {}", "local Utils = {}"]
    i = 0
    while len(out) < lines - 2:
        out += [f"-- Moves the shapes of layer {i} and counts them.", f"local function move{i}(shape: Shape, dx: number, dy: number): number", "    local count = 0", "    for index, point in shape.points do",
                "        point.x += dx", "        point.y = math.max(point.y + dy, 0)", "        if point.x > 100 and shape.visible then", "            count += index", "        end", "    end",
                "    local parent = shape.parent", "    if parent then", '        parent.name = string.format("%s/%d", shape.name, count)', "    end", "    return count", "end",
                f"function Utils.apply{i}(callback: (Shape, number) -> number): {{ number }}", "    local results = {}", "    for i, shape in shapes do", f"        table.insert(results, callback(shape, i) + move{i}(shape, 1, 2))", "    end",
                "    return results", "end", f"local list{i} = Utils.apply{i}(function(shape, index)", "    return #shape.points * index", "end)", f"print(#list{i}, list{i}[1])"]
        i += 1
    return out + ["return Utils"]


def main():
    folder = sys.argv[1]
    os.makedirs(folder + "/modules", exist_ok=True)
    files = {"table": table(600), "union": union(60), "classes": classes(10, 20), "code-100": code(100), "code-1000": code(1000), "code-5000": code(5000)}
    count = 60
    for i in range(count):
        files[f"modules/m{i}"] = [f"export type Data{i} = {{ id: number, label: string, link: Data{i}? }}", "local module = {}",
                                  *(line for f in range(12) for line in (f"function module.call{f}(data: Data{i}, n: number): string", f"    return data.label .. tostring(n + data.id + {f})", "end")), "return module"]
    files["modules/main"] = [f'local m{i} = require("./m{i}")' for i in range(count)]
    for i in range(count):
        files["modules/main"] += [f"local function use{i}(data: m{i}.Data{i})", f"    local text = m{i}.call{i % 12}(data, {i})", f"    if data.link then text = m{i}.call3(data.link, 2) end", "    return text", "end"]
    for name, lines in files.items():
        with open(f"{folder}/{name}.luau", "w") as f:
            f.write("\n".join(lines) + "\n")


main()
