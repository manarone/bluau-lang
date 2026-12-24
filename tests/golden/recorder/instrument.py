"""Apply repetitive call-site edits to the scratch tree, keeping the patch small."""
from pathlib import Path
import re

EXCLUDED = {
    "Parser", "PrettyPrinter", "BytecodeCallInliner", "BytecodeCompiler", "Compiler", "Sccp",
}
PASSES = (
    r"updateUseCounts|computeCfgInfo|constantFold|optimizeMemoryOperandsX64|constPropInBlockChains|"
    r"markDeadStoresInBlockChains|createLinearBlocks|computeCfgBlockEdges"
)

# Never rewrite Luau source, expected output or comments within a test body.
LITERAL = (
    r'//[^\n]*|/\*.*?\*/|R"(?P<delimiter>[^\\\s()"]{0,16})\(.*?\)(?P=delimiter)"|'
    r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\\n])'"""
)


def wrap(text, pattern, replacement):
    def edit(match):
        if match.group("call") is None:
            return match[0]
        return match.expand(replacement)
    return re.sub(LITERAL + "|(?P<call>" + pattern + ")", edit, text, flags=re.S)


for path in sorted(Path("tests").glob("*.test.cpp")):
    text = path.read_text()
    name = path.name.removesuffix(".test.cpp")
    if name == "IrBuilder":
        # Keep calls in their original control-flow context.
        text = re.sub(r"^([ \t]+)((%s)\((?:build(?:\.function)?)?\);)" % PASSES,
                      r'\1{ beforePass("\3"); \2 }', text, flags=re.M)
        text = text.replace(r'"\n" + toString(build.function,', r'"\n" + recordedDump(build.function,')
    elif name in {"Unifier2", "Generalization"}:
        text = wrap(text, r"::Luau::toString\(", "Golden::print(")
    elif '#include "Fixture.h"' in text and name not in EXCLUDED:
        text = wrap(text, r'(?<![\w.:>])(?:Luau::)?toString\(', 'Golden::print(')
    else:
        continue
    if name == "ToString":
        text = wrap(text, r"toStringNamedFunction\(", "Golden::named(")
        text = wrap(text, r"toStringDetailed\(", "Golden::detailed(")
    if name == "TypePath":
        text = wrap(text, r"(?<!:)traverseFor(?P<kind>Type|Pack)\(", r"recorded\g<kind>(")
    if name == "ToDot":
        text = wrap(text, r"(?<!:)toDot\(", "recordedDot(")
    path.write_text(text)

# Link the independent single-source probe to the same unmodified libraries.
with Path("CMakeLists.txt").open("a") as cmake:
    cmake.write("""
add_executable(Luau.GoldenHeap tests/GoldenHeap.cpp CLI/src/Flags.cpp)
target_link_libraries(Luau.GoldenHeap PRIVATE Luau.Analysis)
""")
