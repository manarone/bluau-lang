"""Reduce complete doctest event streams to one stable row per registered case."""
import analyze
import difflib
import json
import os
import re
import subprocess
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REF = Path(os.environ["LUAU_REF"]).resolve()
WORK = ROOT / "scratch/gold"
OUT = WORK / "out"
SOURCES = WORK / "src/tests"
SOLVERS = ("new", "old")
# Unit tests for Analysis, plus the adjacent configuration, require and IR suites.
FILES = set("""
AstQuery Autocomplete BuiltinDefinitions Config ConstraintSolver ControlFlowGraph
DataFlowGraph Error FragmentAutocomplete Frontend Generalization IrBuilder IrLowering
LValue Linter Module NonStrictTypeChecker NonstrictMode Normalize OverloadResolver
RequireByString RequireTracer RuntimeLimits Simplify Subtyping Symbol ToDot ToString
TopoSort TxnLog TypeFunction TypeFunction.user TypePack TypePath TypeVar Unifier2 VisitType
""".split())
FILES.update(p.name.removesuffix(".test.cpp") for p in (REF / "tests").glob("TypeInfer*.test.cpp"))
ERROR_KINDS = re.search(r"using TypeErrorData = Variant<([^>]+)>;",
                        (REF / "Analysis/include/Luau/Error.h").read_text()).group(1).split(",")
ERROR_KINDS = [s.strip() for s in ERROR_KINDS]


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def write(name, rows):
    with (OUT / (name + ".jsonl")).open("w") as f:
        for r in rows:
            print(dump(r), file=f)


@cache
def origins(file):
    """Track original locations despite fixture insertions and call-site edits."""
    name = file + ".test.cpp"
    orig = (REF / "tests" / name).read_text().splitlines()
    patched = (SOURCES / name).read_text().splitlines()
    mapping = {}
    for tag, a, b, i, j in difflib.SequenceMatcher(None, orig, patched).get_opcodes():
        # The call-site rewrites typically change names on a single line.
        if tag == "equal" or (tag == "replace" and b - a == j - i):
            for k in range(j - i):
                mapping[i + k + 1] = a + k + 1
    return mapping


def read(path):
    cases = {}
    current = key = None
    with path.open() as f:
        for line in f:
            if current is None and not line.startswith('["case"'):
                continue
            # Golden.h encodes bytes individually so a malformed source is
            # detected here instead of making the raw event stream invalid.
            op, args, reply = json.loads(line)
            if op == "case":
                assert current is None
                file = Path(args[0]).name.removesuffix(".test.cpp")
                if file not in FILES:
                    continue
                key = (file, origins(file)[args[1]], args[2], args[3])
                assert key not in cases, key
                current = []
            elif op == "skip":
                cases[key] = None
                current = None
            elif op == "end":
                assert args[1], ("test failed", key)
                cases[key] = current
                current = None
            elif op == "assert":
                current.append([op, [Path(args[0]).name, args[1], args[2]], None])
            elif op == "reenter":
                current.append(["reset", [], None])
            else:
                # Absolute module paths in the require tests are relative to
                # the test checkout, never to the recording machine.
                data = dump([op, args, reply]).encode("latin1").decode()
                current.append(json.loads(data.replace(str(WORK / "src"), "$LUAU_REF")))
    assert current is None and {k[0] for k in cases} == FILES, FILES - {k[0] for k in cases}
    return cases


# Assertion coverage is positive evidence: unfamiliar expressions, structural
# comparisons, internal callbacks and unsupported inputs never earn 'full'.
# The expressions here are the expanded, executed doctest expressions, including
# those in fixture and generated tests, not counts of CHECK tokens in a file.
def covered(file, source, expr, ops, kinds, bindings):
    # An arrow inside an expected function signature isn't a C++ field read.
    expr = re.sub(r'"(?:[^"\\]|\\.)*"', '""', expr)
    if source == "Fixture.cpp":
        # Fixture preconditions (module, binding, type, etc.) are checked by
        # the subsequent successful query or definition operation.
        return bool(ops & QUERIES or ops & {"definition", "isSubtype", "check", "lint"})
    if source == "ReplWithPathFixture.cpp":
        return expr == "cwd" or ("output" in ops and expr.startswith("capturedOutput.find("))
    if file == "IrLowering":
        return "lower" in ops
    if file == "IrBuilder":
        return "ir" in ops and "recordedDump(" in expr
    if file == "Linter" and "lint" in ops:
        return bool(re.search(r"\b(warnings|errors|warning|w)\b", expr))
    if file == "RequireByString":
        return (("resolvePath" in ops and "resolved" in expr) or ("normalizePath" in ops and "normalizePath" in expr)
                or ("replMain" in ops and "recordedMain" in expr))
    if file == "BuiltinDefinitions":
        return "builtinDocumentation" in ops
    if file == "Config":
        if "extractConfig" in ops:
            return bool(re.search(
                r"\b(configTable|luau|languageMode|lint|all|localUnused|lintErrors|typeErrors|globalsTable|"
                r"global|aliases|alias|name|nested|enabled|error|recordedExtractConfig)\b", expr))
        if "extractLuauConfig" in ops:
            return bool(re.search(r"\b(config|error)\b", expr))
        return "parseConfig" in ops and bool(re.search(r"\b(config|err|root|foo)\b", expr))
    if file == "Unifier2" and "unify" in ops:
        # Both the pre- and post-unification graphs retain the free bounds,
        # type pack head and tail, including shared nodes.
        if expr in ("ftv != nullptr", "yPack != nullptr", "0 == yPack->head.size()", "!yPack->tail"):
            return True
        if expr.startswith("UnifyResult::Ok == recordedUnify("):
            return True
        if "toString" in ops and re.fullmatch(r'"" == toString\(\w+(?:->(?:upper|lower)Bound)?\)', expr):
            return True
    if "generalize" in ops and file == "Generalization":
        if expr == "ftv != nullptr" or ("toString" in ops and re.fullmatch(r'"" == toString\(\w+\)', expr)):
            return True
    if "subtype" in ops and re.fullmatch(r"!?result\.isSubtype|!?isSubtype\(.*\)\.isSubtype", expr):
        return True
    if "isSubtype" in ops and re.fullmatch(r"!?isSubtype\(.*\)", expr):
        return True
    if "simplify" in ops and re.search(r"(intersectStr|unionOfNegationStr)\(", expr):
        return True
    if "normalize" in ops and expr in ("norm", "sourceModule", "node", "alias", "originalTy", "ty"):
        return True
    if "definition" in ops and re.search(r"\.(success|parseResult\.errors|module->errors\.(?:size|empty))|bool\(result\.module\)", expr):
        return True
    if file == "TypeVar":
        if "iterateUnion" in ops and re.search(r"\b(actual|result)\b", expr):
            return True
        if "subset" in ops and "observedSubset(" in expr:
            return True
        if ops & {"isString", "isBoolean"} and "observed(" in expr:
            return True
    if "primitive" in ops and re.search(r"getPrimitiveType\(\w+\)", expr):
        return True
    if "autocomplete" in ops or "fragmentAutocomplete" in ops:
        if re.fullmatch(r"\w+\.result == std::nullopt|FragmentAutocompleteStatus::\w+ == \w+\.status", expr):
            return True
        if re.search(r"\bentry\.(indexedWithSelf|wrongIndexType|kind|replaceDotWithColon)\b", expr):
            return True
        if re.search(r"ancestry|freshScope|incrementalModule|->prop\b|\.prop\b|\.type\b(?!Correct)", expr):
            return False
        if re.search(r"\b(entryMap|context|strings\.count|typeCorrect|parens|insertText|deprecated)\b", expr):
            return True
        if re.fullmatch(r"!?count|!?(\w+)\.result|\w+\.status [!=]= FragmentAutocompleteStatus::\w+", expr):
            return True
    if "parseFragment" in ops and (expr == "fragment.has_value()" or "fragment->fragmentToParse" in expr):
        return True
    if "fragmentRegion" in ops and re.fullmatch(r"region\.nearestStatement->as<AstStat\w+>\(\)", expr):
        return True
    if "fragmentRegion" in ops and re.search(r"region\.(fragmentLocation|parentBlock|nearestStatement)\b(?!->)", expr):
        return True
    if "documentation" in ops and re.search(r"\b(symbol|global|substring)\b", expr):
        return True
    if "namedFunction" in ops and "Golden::named(" in expr:
        return True
    if "detailed" in ops and re.search(r"\.(invalid|truncated|name|error|cycle|typeSpans)\b", expr) and ".type " not in expr:
        return True
    if "iteratePack" in ops and re.fullmatch(r"\d+, (count|res(?:ult)?\.size\(\)|std::distance\(b, e\))", expr):
        return True
    if "toString" in ops and file == "TypeVar" and re.fullmatch(r'"", res|res, ""', expr):
        return True
    if "toString" in ops and ("Golden::print(" in expr or "printWithLimit(" in expr):
        if "->" not in expr and not re.search(r"\.(props|typeSpans|argTypes|retTypes|errors)\b", expr):
            return True
    if "getErrors" in ops and "getErrors(" in expr:
        return True
    if "requiredScripts" in ops and expr.startswith("requiredScripts"):
        return True
    if "dependenciesValid" in ops and ".allModuleDependenciesValid(" in expr:
        return True
    if ops & {"check", "lint", "result"}:
        # A null check on a get<Kind>(result.errors[i]) is a kind assertion.
        for name, kind in bindings:
            if kind not in kinds:
                continue
            if expr == name or expr == name + " != nullptr":
                return True
            fields = {"TypeMismatch": {"wantedType", "givenType", "context", "reason"},
                      "CheckedFunctionCallError": {"checkedFunctionName", "expected", "passed", "argumentIndex"},
                      "GenericError": {"message"}, "SyntaxError": {"message"},
                      "UnknownSymbol": {"name"}, "UnknownProperty": {"key"}}
            if any(re.fullmatch(r'(?:"" (?:== )?|"", )?(?:Golden::print\()?' + name + "->" + field
                                + r'\)?(?:, ""| == "")?', expr) for field in fields.get(kind, ())):
                return True
        if re.fullmatch(r"!?(\w+)\.errors\.empty\(\)|(?:\d+|expectedErrors) == \w+\.errors\.size\(\)", expr):
            return True
        if "TypeMismatch" in kinds and re.fullmatch(r"(?:bool\()?tm\d*\)?(?: != nullptr)?", expr):
            return True
        if "TypeMismatch" in kinds and "toString" in ops and re.search(r"Golden::print\(tm\d*->(givenType|wantedType)\b", expr):
            return True
        if file == "NonStrictTypeChecker" and kinds & {"CheckedFunctionCallError", "NonStrictFunctionDefinitionError"}:
            if expr in ("foundErr", "err != nullptr") or re.fullmatch(r'err->(checkedFunctionName|argument), ""', expr):
                return True
        if re.search(r"\.errors\b", expr) and "->" not in expr:
            if re.search(r"Golden::print\(|\.location\b|\.moduleName\b|\.code\(\)|\.size\(\)|\.empty\(\)|get<\w+>\(", expr):
                return True
        if re.fullmatch(r"check\(.*\)", expr, re.S):
            return True
    if "toString" in ops and expr in ("aLine == bLine", "aLines.size() == bLines.size()"):
        return True
    if "decorateWithTypes" in ops and ("decorateWithTypes" in expr or "aLine" in expr):
        return True
    if "parseType" in ops and "parseType(" in expr:
        return True
    if "dot" in ops and "recordedDot(" in expr:
        return True
    if "pathPrefix" in ops and "renderTypePathPrefix(" in expr:
        return True
    if "toposort" in ops and re.search(r"sorted|block|program", expr):
        return True
    return bool("isDirty" in ops and "isDirty(" in expr)


QUERIES = set("""getType global lookupType lookupImportedType parseType requireType requireTypeAlias
requireTypeAtPosition findTypeAtPosition findExpectedTypeAtPosition requireExportedType""".split())
SETUP = set("""frontend setup binding deprecate flag int source config sourceType environment dirty solver clear
clearModules queue parseModule reset repl require proxyRequire registerModule""".split())
GRAPH_OPERATIONS = set("""binding toString namedFunction detailed iteratePack overload simplify subtype
isSubtype unify generalize reduce tryUnify traverseType traversePack dot primitive isString
isBoolean subset iterateUnion""".split())
INTERNAL = {
    "AstQuery": "AST ancestry or scope",
    "Config": "executable configuration",
    "ToString": "printer metadata or type identity",
    "Error": "constructed error",
    "TypeInfer.tryUnify": "transaction or identity",
    "TypeInfer.provisional": "cache or type state",
    "ControlFlowGraph": "block or instruction inspection",
    "DataFlowGraph": "definition identity or phi operands",
    "Frontend": "module graph, callbacks or cache",
    "FragmentAutocomplete": "fragment AST or scope",
    "Autocomplete": "callback, AST or property detail",
    "IrBuilder": "IR objects or control flow",
    "Generalization": "scope, bounds or identity",
    "Module": "module internals or comments",
    "Subtyping": "reasoning paths, cache or bindings",
    "RequireByString": "VM state or custom navigation",
    "RequireTracer": "AST identity",
    "TypeFunction": "reducer state or error fields",
    "TypePath": "path components or type identity",
    "Normalize": "normal form internals",
    "Unifier2": "bounds or pack identity",
    "TypePack": "pack iteration or identity",
    "TypeVar": "type graph internals",
    "VisitType": "visitor state",
    "TxnLog": "mutation log",
    "LValue": "refinement map",
    "Symbol": "symbol identity",
    "Simplify": "blocked types or identity",
    "OverloadResolver": "overload identity or reasons",
}


@cache
def source_lines(file):
    return (REF / "tests" / (file + ".test.cpp")).read_text().splitlines()


@cache
def test_body(file, line):
    lines = source_lines(file)
    end = line
    while end < len(lines) and not lines[end].startswith("TEST_"):
        end += 1
    return "\n".join(lines[line:end])


def convert(key, events):
    file = key[0]
    if events is None:
        return [], {"upstream skip"}, set()
    ops = {op for op, _, _ in events} - SETUP - {"assert", "gap"}
    reasons = set()
    missing = set()
    kinds = {ERROR_KINDS[err[2] - 1000] for op, _, reply in events if op in ("check", "lint", "result") and reply
             for err in reply[0]}
    body = test_body(file, key[1])
    bindings = re.findall(r"(\w+)\s*=\s*get<(\w+)>\(\w+\.errors(?:\[|\.at\()", body)
    result = []
    for op, args, reply in events:
        if op == "assert":
            source, line, expr = args
            if not covered(file, source, expr, ops, kinds, bindings):
                reasons.add(INTERNAL.get(file, "error fields or structural assertion"))
                if source == file + ".test.cpp" and line in origins(file):
                    missing.add(origins(file)[line])
            continue
        if op == "gap":
            reasons.add(args[0])
            continue
        if op in ("check", "lint", "result") and reply:
            for err in reply[0]:
                err[2] = ERROR_KINDS[err[2] - 1000]
        for errors in ({"definition": [2], "checkFragment": [1], "reduce": [1, 2]}.get(op, [])):
            for err in reply[errors] or []:
                err[2] = ERROR_KINDS[err[2] - 1000]
        if op == "tryUnify":
            for err in reply:
                err[2] = ERROR_KINDS[err[2] - 1000]
        if op == "toString" and isinstance(args[0], list) and ops & {"check", "definition", "lint"}:
            reasons.add("detached type graph")
        if op == "throw":
            reasons.add("exception")
        if op in ("check", "lint") and any(args[6:10]):
            reasons.add("limits or callbacks")
        if op == "ir" and not args[0]:
            reasons.add("IR objects or control flow")
            continue
        if op in GRAPH_OPERATIONS and '["opaque"' in dump([args, reply]):
            reasons.add("opaque type")
        if op == "output" and not {"require", "runCode"}.intersection(step[0] for step in result):
            reasons.add("VM state or custom navigation")
            continue
        if op == "setup" and args[0] == "refinementExtern":
            reasons.add("custom magic refinement")
        result.append([op, args, reply])
    if file.startswith("TypeInfer") or file in {"Frontend", "Autocomplete", "TypeFunction", "Linter"}:
        # Native fixture setup in the test body can change the meaning of a
        # check even when the only explicit assertion is an error count.
        if not any(op in ("binding", "deprecate") for op, _, _ in events) and re.search(
            r"addGlobalBinding\(|getMutable<TableType>\(getGlobalBinding|attachMagicFunction\(|"
            r"\.prepareModuleScope|\.addEnvironment\(|\.globals\.globalScope->(?:bindings|exportedTypeBindings)\[",
            body,
        ):
            reasons.add("custom environment")
        if not result or not ops:
            if "#if 0" in body:
                reasons.add("disabled upstream body")
            elif "DebugLuauForceOldSolver" in body and "return;" in body:
                reasons.add("solver guard")
    if not any(op not in SETUP for op, _, _ in result):
        return [], reasons, missing
    return result, reasons, missing


def collect(solver):
    cases = read(WORK / (solver + ".1"))
    unstable = set()
    for i in (2, 3):
        other = read(WORK / f"{solver}.{i}")
        assert cases.keys() == other.keys(), "test registration changed"
        unstable.update(k for k in cases if cases[k] != other[k])
        del other
    for key in cases:
        if key in unstable:
            print("Unstable", solver, key)
            cases[key] = ([], {"unstable output"}, set())
        else:
            cases[key] = convert(key, cases[key])
    return cases


# Match the --fflags=true implementation in the patched tests/main.cpp.
# Never treat a scoped restoration as a request for a different configuration.
EXPERIMENTAL = set(re.findall(r'^\s*"(\w+)"', (REF / "Common/include/Luau/ExperimentalFlags.h").read_text(), re.M))
FIXTURE_FLAGS = {"DebugLuauFreezeArena", "DebugLuauAlwaysShowConstraintSolvingIncomplete", "DebugLuauForceOldSolver"}


def outside_profile(stream, fixture_flags):
    active = {}
    reasons = set()
    for op, args, _ in stream:
        if op == "reset":
            active.clear()
        elif op == "flag":
            name, value = args
            if name in FIXTURE_FLAGS or name in fixture_flags:
                continue
            if not name.startswith(("Luau", "Debug")) and name not in EXPERIMENTAL:
                continue
            fixed = int(name.startswith("Luau") and name not in EXPERIMENTAL)
            if value == fixed:
                active.pop(name, None)
            else:
                active[name] = f"{name}={value}, fixed at {fixed}"
        elif op != "int":
            reasons.update(active.values())
    return " and ".join(sorted(reasons))


def heap_check(stream):
    """Replay a strict source in isolation, varying just the allocator.

    The standalone frontend can only model the ordinary Fixture and
    BuiltinsFixture. Require an exact match of every input up to the first
    check, and of every frozen diagnostic, before recording heap output.
    """
    prefix = []
    for index, (op, args, answer) in enumerate(stream):
        if op == "check":
            break
        prefix.append((op, args))
    else:
        return
    if not isinstance(answer, list) or not any(re.search(r" where t\d+ = ", e[3]) for e in answer[0]):
        return
    solver = args[1]
    if args != ["MainModule", solver, 1, 0, None, None, None, 0, 0, 0, 0] or any(answer[1:]):
        return
    expected = [
        ("flag", ["DebugLuauFreezeArena", 1]),
        ("flag", ["DebugLuauAlwaysShowConstraintSolvingIncomplete", 1]),
        ("frontend", [solver, 0]),
    ]
    builtins = ("setup", ["builtins"]) in prefix
    if builtins:
        expected += [("setup", ["builtins"]), ("setup", ["testTypes"])]
    source = next((a[1] for op, a in prefix if op == "source"), None)
    expected += [
        ("config", ["", ["strict", "18446744073709551615", "0", 0, 1, [], [], 0, 1, 0, 0]]),
        ("source", ["MainModule", source]),
        ("dirty", ["MainModule", 0]),
    ]
    if prefix != expected or source is None:
        return

    def probe(mode):
        cmd = [WORK / "build/Luau.GoldenHeap", mode, solver, "builtins" if builtins else "plain"]
        data = subprocess.check_output(cmd, input=source.encode(), timeout=60)
        errors = json.loads(dump(json.loads(data)).encode("latin1").decode())
        for error in errors:
            error[2] = ERROR_KINDS[error[2] - 1000]
        return errors

    frozen = probe("freeze")
    if frozen != answer[0]:
        return
    heap = probe("heap")
    if heap == frozen:
        return
    # No substitution of a different error, or of a different payload.
    assert [e[:3] + e[4:] for e in heap] == [e[:3] + e[4:] for e in frozen]
    assert probe("heap") == heap and probe("heap") == heap, "unstable heap diagnostics"
    return [index, [heap, [], [], []]]


def pack():
    OUT.mkdir(parents=True, exist_ok=True)
    for path in OUT.glob("*.jsonl"):
        path.unlink()
    cases = {s: collect(s) for s in SOLVERS}
    assert cases["old"].keys() == cases["new"].keys()
    definitions = {}
    rows = defaultdict(list)
    for key in sorted(cases["new"]):
        file, line, suite, name = key
        row = dict(suite=suite, name=name, line=line)
        reasons = set()
        missing = set()
        # ClassesFixture itself always enables class declarations and selects
        # the new solver, even when the binary starts with the old solver.
        fixture_flags = []
        if source_lines(file)[line - 1].startswith("TEST_CASE_FIXTURE(ClassesFixture,"):
            fixture_flags.append("DebugLuauUserDefinedClasses")
            row["fixtureFlags"] = fixture_flags
        for solver in SOLVERS:
            stream, gaps, lines = cases[solver][key]
            missing.update(lines)
            reasons.update(gaps)
            for op, args, _ in stream:
                if op == "definition":
                    args[0] = definitions.setdefault(args[0], len(definitions))
            row[solver] = stream
            if check := heap_check(stream):
                print("Heap diagnostics", solver, key)
                row.setdefault("heapCheck", {})[solver] = check
            if reason := outside_profile(stream, fixture_flags):
                row.setdefault("unsupported", {})[solver] = reason
        if not row["new"] and not row["old"]:
            if not reasons:
                reasons.add(INTERNAL.get(file, "no observable operation"))
            coverage = "manual"
        else:
            coverage = "partial" if reasons else "full"
        indices = {dump(step): i for i, step in enumerate(row["new"])}
        row["old"] = [indices.get(dump(step), step) for step in row["old"]]
        row["coverage"] = coverage
        if reasons:
            row["why"] = sorted(reasons)
        if missing:
            row["uncoveredLines"] = sorted(missing)
        rows[file].append(row)

    write("definitions", definitions)
    for file, data in sorted(rows.items()):
        write(file + ".test", data)
    return rows


def report(by_file, paths, unstable):
    table = ["| Upstream file | Cases | Full | Partial | Manual | Gaps |",
             "|---|---:|---:|---:|---:|---|"]
    total = Counter()
    outside = Counter()
    for file in sorted(by_file):
        rows = by_file[file]
        for row in rows:
            outside.update(row.get("unsupported", {}).keys())
        counts = Counter(r["coverage"] for r in rows)
        total.update(counts)
        reasons = sorted({reason for row in rows for reason in row.get("why", [])})
        table.append(f"| [{file}.test.cpp]({file}.test.jsonl) | {len(rows)} | {counts['full']} | "
                     f"{counts['partial']} | {counts['manual']} | {', '.join(reasons) or '—'} |")
    summary = f"| **Total** | {total.total()} | {total['full']} | {total['partial']} | {total['manual']} | |"
    table.append(summary)
    print(summary)
    template = Path(__file__).with_name("format.md").read_text()
    text = template.replace("@TABLE@", "\n".join(table)).replace("@PATHS@", str(paths)).replace("@UNSTABLE@", str(unstable))
    for solver in SOLVERS:
        text = text.replace(f"@FLAGS_{solver}@", str(outside[solver]))
    (OUT / "README.md").write_text(text)
    size = sum(p.stat().st_size for p in OUT.glob("*.jsonl"))
    print(f"{size:,} bytes of JSON Lines")
    if size > 15_000_000:
        raise RuntimeError("Golden data exceeds 15 MB")


if __name__ == "__main__":
    by_file = pack()
    report(by_file, *analyze.pack_corpus(WORK, OUT, REF))
