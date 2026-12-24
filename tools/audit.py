"""Join upstream doctest cases, Blood test declarations and a complete live replay.

Run after the commands in docs/audit.md, from the repository root.
"""
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET

scratch = Path('scratch')
ref = Path(os.environ['LUAU_REF'])
cases = defaultdict(list)
for line in (scratch / 'list.xml').read_text().splitlines():
    if '<TestCase ' in line:
        case = ET.fromstring(line).attrib
        name = Path(case['filename']).name.removesuffix('.test.cpp')
        cases[name].append((int(case['line']), case['testsuite'], case['name']))

tests = defaultdict(set)
for folder in ('analysis', 'ast', 'bytecode', 'cli', 'codegen', 'compiler', 'config', 'require', 'vm'):
    for path in Path(folder).rglob('*_tests.blood'):
        for name in re.findall(r'^test "((?:[^"\\]|\\.)+)"', path.read_text(), re.M):
            tests[name.replace('\\"', '"')].add(str(path).removesuffix('_tests.blood'))

# Match replay diagnostics with multiplicity. The same suite/name can occur twice.
expected = None
errors = defaultdict(list)
for line in (scratch / 'replay.err').read_text().splitlines():
    match = re.match(r'(.+?)\.test.jsonl (.+?) (\[(?:old|new)\]|unsupported) (.*)', line)
    if match:
        errors[match[1], match[2]].append(('U' if match[3] == 'unsupported' else 'D', match[4]))
    if line.startswith('Total '):
        expected = list(map(int, re.findall(r'\d+', line)))

# A successful run with the same script and its host setup counts as a Blood
# test. Cage and native-only variants have separate upstream registrations.
passed = {line.split()[1] for line in (scratch / 'cons').read_text().splitlines() if line.startswith('ok ')}
source = (ref / 'tests/Conformance.test.cpp').read_text().splitlines()
conformance = set("""
SameHash Reference SandboxWithoutLibs ApiTables ApiIter ApiAtoms ApiType ApiBuffer
ApiStack ApiAllocationRateAfterFullGC ApiEncode UserdataApi UserdataMarkCallback
WeakRefFullChain LightuserdataApi DebugApi SandboxFreezesVectorMetatable
""".split())
for i, (start, suite, name) in enumerate(cases['Conformance']):
    end = cases['Conformance'][i + 1][0] - 1 if i + 1 < len(cases['Conformance']) else len(source)
    body = '\n'.join(source[start - 1:end])
    scripts = re.findall(r'runConformance\(\s*"([^"]+\.luau)"', body)
    if scripts and all(s in passed for s in scripts) and name != 'BuffersWithCage':
        conformance.add(name)

# Require the correct fixture as well as the case name. Some suites split
# their tests across packages, some combine multiple cases in one test.
origins = {
    'AstQuery': 'analysis/ast_query analysis/frontend/frontend',
    'AstVisitor': 'ast/visitor',
    'Autocomplete': 'analysis/autocomplete/autocomplete',
    'BytecodeCallInliner': 'bytecode/call_inliner',
    'BytecodeCompiler': 'compiler/compiler/bytecode bytecode/graph bytecode/builder/builder',
    'CodeAllocator': 'codegen/unwind_builder',
    'Compiler': 'compiler/compiler/ bytecode/builder/builder',
    'Config': 'config/',
    'Conformance': 'cli/vm/ cli/bytecode/main cli/replay/types vm/api bytecode/graph bytecode/builder/builder',
    'ConstraintSolver': 'analysis/constraint_solver/',
    'DirectFieldAccess': 'cli/vm/direct_field',
    'FeedbackVector': 'cli/vm/inliner compiler/compiler/bytecode',
    'FragmentAutocomplete': 'analysis/autocomplete/fragment',
    'Frontend': 'analysis/frontend/ cli/replay/resolver',
    'IrBuilder': 'codegen/ir_builder_tests/',
    'IrCallWrapperX64': 'codegen/ir_reg_alloc_x64',
    'LValue': 'analysis/predicate',
    'Linter': 'analysis/linter/',
    'Module': 'analysis/clone analysis/frontend/ analysis/module',
    'Parser': 'ast/parser/',
    'PrettyPrinter': 'ast/pretty_printer/ analysis/type_attach',
    'Repl': 'cli/run/repl',
    'RequireByString': 'cli/common/ cli/run/require_by_string require/require_navigator',
    'RuntimeLimits': 'analysis/constraint_solver/solver',
    'Subtyping': 'analysis/subtyping',
    'TopoSort': 'analysis/topo_sort_statements',
    'TypeVar': 'analysis/type analysis/clone analysis/to_string',
    'TypeFunction.user': 'analysis/constraint_generator/generator',
    'TypeInfer.builtins': 'analysis/builtin_definitions analysis/type_checker2/',
    'TypeInfer.tryUnify': 'analysis/unifier analysis/type_checker2/',
}

# A few tests exercise more than one assertion group from the originals.
dependent = 'a dependent keeps the old exported type until its dependency is marked dirty'
grouped = {
    ('Module', 'is_within_comment'): 'position_is_within_comment',
    ('Module', 'is_within_comment_parse_result'): 'position_is_within_comment',
    ('Module', 'deepClone_intersection'): 'deepClone_union',
    ('Frontend', 'automatically_check_dependent_scripts'): dependent,
    ('Frontend', 'dont_recheck_script_that_hasnt_been_marked_dirty'): dependent,
    ('Frontend', 'recheck_if_dependent_script_is_dirty'): dependent,
    ('Generalization', 'intersection_type_traversal_doesnt_crash'): 'union_type_traversal_doesnt_crash',
    ('ToString', 'stringifying_type_is_still_capped_when_exhaustive'): 'quit_stringifying_type_when_length_is_exceeded',
    ('TypeVar', 'iterating_over_nested_UnionTypes_postfix_operator_plus_plus'): 'iterating_over_nested_UnionTypes',
    ('TypeVar', 'UnionTypeIterator_with_vector_iter_ctor'): 'iterator_descends_on_nested_in_first_operator*',
}


def direct(file, suite, name, line):
    if file == 'Conformance' and name in conformance:
        return True
    names = [name, suite + ' ' + name, suite + '.' + name, suite + ': ' + name, file + '.' + name, file + ' ' + name]
    if (file, name) in grouped:
        names.append(grouped[file, name])
    if file == 'BytecodeCompiler':
        names.append('graph ' + name)
    if file == 'BytecodeCallInliner':
        names.append('inliner ' + name)
    if file == 'ToDot':
        group = {'intersection': 'union', 'free_with_constraints': 'free', 'error': 'generic',
                 'free_pack': 'packs', 'error_pack': 'packs', 'generic_pack': 'packs', 'bound_pack': 'packs'}
        names.append('dot_' + group.get(name, name))
    if suite == 'TypePathBuilder':
        names = ['TypePathBuilder']
    if file == 'TypePath' and suite == 'TypePathTraversal':
        if name in ('pack_slice_finite_pack', 'pack_slice_type'):
            names.append('pack_slice_has_tail')
        names.append('path_' + name)
        if name == 'returns':
            names.append('arguments')
    if suite == 'TypePathToString' and name in ('field', 'index', 'chain'):
        names.append('path_to_string')
    if file == 'Lexer' and name.startswith('lexer_determines_string_block_depth_'):
        if any(n == name and l < line for l, _, n in cases[file]):
            names = [name + ' (comment)']
    # Upstream calls both 6050 and 6061 DominanceVerification4.
    if file == 'IrBuilder' and line == 6061:
        names = ['Analysis DominanceVerification5']
    if file in origins:
        paths = tuple(origins[file].split())
    elif file == 'TypeInfer' or file.startswith('TypeInfer.'):
        paths = ('analysis/type_checker2/', 'analysis/type_infer/', 'analysis/constraint_generator/', 'analysis/constraint_solver/')
    else:
        return any(path.split('/')[-1].replace('_', '').lower() == file.lower()
                   for n in names for path in tests[n])
    return any(path.startswith(paths) for n in names for path in tests[n])


def unrecorded(file, name):
    if file in ('DenseHash', 'InsertionOrderedMap', 'NotNull', 'OrderedDenseHashMap', 'Variant', 'VecDeque'):
        return 'C++ container or pointer wrapper'
    if file in ('CodeAllocator', 'SharedCodeAllocator'):
        return 'executable allocation or native execution'
    if file in ('Parser', 'PrettyPrinter', 'AstVisitor', 'AstJsonEncoder'):
        if 'allocat' in name.lower() or 'align' in name:
            return 'C++ allocator'
        if 'disabled_flag' in name or 'without_flag' in name or name.startswith('export_is_an_identifier'):
            return 'shipping feature disabled in the test'
        return 'debug syntax enabled in the test'
    if file == 'Conformance':
        if name.startswith(('Buffer', 'ApiAlloc', 'NewUserdata', 'UserdataAlignment', 'HugeFunctionLoadFailure')):
            return 'allocator, memory cage, overflow or native alignment'
        if name.startswith(('Codegen', 'Native', 'IrInstruction', 'PromotionInstruction')):
            return 'native execution'
        if name.startswith('ClassInheritance'):
            return 'debug class runtime'
    return 'no matching test identified'


table = []
totals = Counter()
results = Counter()
assert sum(map(len, cases.values())) == 6188, 'expected the three complete 0.751 lists'
missing = []
for file, rows in sorted(cases.items()):
    tape = Path('tests/golden', file + '.test.jsonl')
    records = {}
    if tape.exists():
        with tape.open() as stream:
            records = {row['line']: row for row in map(json.loads, stream)}
    counts = Counter()
    for line, suite, name in sorted(rows):
        row = records.pop(line, None)
        result, reason = 'N', ''
        if row:
            assert (row['suite'], row['name']) == (suite, name), (file, line)
            messages = errors[file, suite + '/' + name]
            if messages:
                result, reason = messages.pop(0)
            elif row['coverage'] == 'full' or row.get('why') == ['solver guard']:
                result = 'R'
            else:
                result = 'P'
                reason = ', '.join(row.get('why', []))
                if row.get('uncoveredLines'):
                    reason += ' (lines ' + ', '.join(map(str, row['uncoveredLines'])) + ')'
            results[result] += 1
        if direct(file, suite, name, line):
            counts['B'] += 1
        else:
            counts[result] += 1
            if result != 'R':
                if result == 'N':
                    reason = unrecorded(file, name)
                missing.append(f'{file}.test.cpp:{line}\t{result}\t{suite}/{name}\t{reason}')
    assert not records, (file, list(records)[:3])
    totals.update(counts)
    table.append((file, counts))

assert not any(errors.values()), [k for k, v in errors.items() if v][:10]
assert [results[k] for k in 'RDPU'] == expected, (results, expected)
(scratch / 'uncovered.tsv').write_text('\n'.join(missing) + '\n')
print('| Upstream file | Cases | Blood | Replay only | Neither | Reason |')
print('|---|---:|---:|---:|---:|---|')
for file, counts in table + [('**Total**', totals)]:
    reason = ', '.join(f'{key} {counts[key]}' for key in 'NPUD' if counts[key])
    print(f"| {file} | {counts.total()} | {counts['B']} | {counts['R']} | {counts.total() - counts['B'] - counts['R']} | {reason} |")
