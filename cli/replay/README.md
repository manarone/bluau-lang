# Checker replay

Run from the repository root with Blood on PATH.

```sh
. tools/env.sh
tools/build.sh replay
build/replay --file Frontend --case queue_check_simple
build/replay --solver both
```

The command reads [the upstream recordings](../../tests/golden/README.md).
Each case gets a fresh frontend. The operations within that case share its
sources, configuration, types, module cache and interpreter. The interpreter
uses `$LUAU_REF/tests/require` for the upstream require fixtures.

- `--file` and `--case` match substrings. Use `--file Autocomplete.test` for
  both autocomplete suites or `--file FragmentAutocomplete` for fragments.
- `--solver new` is the default. `--solver old` selects the old recording.
  The solver in each request is authoritative, including any switches made
  by the original test. `--solver both` counts each case once.
- `--dir` reads an alternate recording directory including `definitions.jsonl`.

Standard output gives counts by file. Standard error gives the first mismatch
per case with the solver, operation number, arguments, JSON byte offset and
both values near the difference. A partial replay matched all recorded
answers but omitted at least one original assertion. An unsupported case has
no matching recording, requests an unavailable operation or requires a
debug feature, a flag or a limit outside the
[port's scope](../../docs/porting.md#scope-and-flags).
The runner prints these settings even on unfiltered runs. It ignores
restorations at the end of a subcase.
Use a file or case filter to see which operation was unsupported. The filter
`--file .test` shows this detail for every file.
The process exits with 1 for mismatches and 2 for usage or input errors.

To check the recording format independently, build the reader with
`blood build luau.tests.replay.main -o scratch/reader` and run it with
`--mirror` or `--lie`.
