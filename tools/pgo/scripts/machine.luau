-- An expression parser and an interpreter for the tree it makes, with an environment of closures.
type Token = { kind: string, text: string, value: number? }

local function tokenize(source: string): { Token }
	local tokens = {}
	local at = 1
	while at <= #source do
		local c = source:sub(at, at)
		if c:match("%s") then
			at += 1
		elseif c:match("%d") then
			local text = source:match("^%d+", at) :: string
			tokens[#tokens + 1] = { kind = "number", text = text, value = tonumber(text) }
			at += #text
		elseif c:match("%a") then
			local text = source:match("^%a+", at) :: string
			tokens[#tokens + 1] = { kind = if text == "while" or text == "let" or text == "end" then text else "name", text = text }
			at += #text
		else
			tokens[#tokens + 1] = { kind = c, text = c }
			at += 1
		end
	end
	tokens[#tokens + 1] = { kind = "eof", text = "" }
	return tokens
end

local power = { ["<"] = 1, ["+"] = 2, ["-"] = 2, ["*"] = 3, ["/"] = 3 }

local function parse(tokens)
	local at = 1
	local expression
	local function primary()
		local token = tokens[at]
		at += 1
		if token.kind == "number" then
			return { op = "number", value = token.value }
		elseif token.kind == "name" then
			return { op = "name", name = token.text }
		elseif token.kind == "(" then
			local inner = expression(0)
			at += 1
			return inner
		end
		error("unexpected " .. token.kind)
	end
	function expression(limit)
		local left = primary()
		while true do
			local kind = tokens[at].kind
			local p = power[kind]
			if not p or p <= limit then
				return left
			end
			at += 1
			left = { op = kind, left = left, right = expression(p) }
		end
	end
	local function block()
		local body = {}
		while tokens[at].kind ~= "end" and tokens[at].kind ~= "eof" do
			local token = tokens[at]
			at += 1
			if token.kind == "let" then
				local name = tokens[at].text
				at += 2
				body[#body + 1] = { op = "let", name = name, value = expression(0) }
			elseif token.kind == "while" then
				local condition = expression(0)
				local inner = block()
				at += 1
				body[#body + 1] = { op = "while", condition = condition, body = inner }
			else
				error("unexpected " .. token.text)
			end
		end
		return body
	end
	return block()
end

local function eval(node, env)
	local op = node.op
	if op == "number" then
		return node.value
	elseif op == "name" then
		return env[node.name]
	elseif op == "+" then
		return eval(node.left, env) + eval(node.right, env)
	elseif op == "-" then
		return eval(node.left, env) - eval(node.right, env)
	elseif op == "*" then
		return eval(node.left, env) * eval(node.right, env)
	elseif op == "/" then
		return eval(node.left, env) / eval(node.right, env)
	elseif op == "<" then
		return eval(node.left, env) < eval(node.right, env)
	end
	error("unknown operator " .. op)
end

local function run(body, env)
	for _, statement in body do
		if statement.op == "let" then
			env[statement.name] = eval(statement.value, env)
		else
			while eval(statement.condition, env) do
				run(statement.body, env)
			end
		end
	end
end

local program = [[
let i = 0
let total = 0
while i < 300
  let j = 0
  while j < 20
    let total = total + (i * j - 3) / 2
    let j = j + 1
  end
  let i = i + 1
end]]
local env = {}
for _ = 1, 40 do
	parse(tokenize(program))
end
for _ = 1, 3 do
	run(parse(tokenize(program)), env)
end

-- the same with bytecode in a flat array and a dispatch by comparison
local code = { 1, 0, 2, 1, 3, 2, 4, 20000, 5, 3, 0 }
local acc, pc, n = 0, 1, 0
while true do
	local op = code[pc]
	if op == 1 then
		acc = code[pc + 1]
		pc += 2
	elseif op == 2 then
		acc += code[pc + 1]
		pc += 2
	elseif op == 3 then
		n += code[pc + 1]
		pc += 2
	elseif op == 4 then
		if n > code[pc + 1] then
			break
		end
		pc += 2
	elseif op == 5 then
		pc = code[pc + 1]
	else
		break
	end
end
print("machine", env.total, acc, n)
