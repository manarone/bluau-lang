# bluau

bluau is a port of [Luau](https://github.com/luau-lang/luau) 0.751 from C++ to [Blood](https://github.com/anomalyco/blood).

- Read [docs/porting.md](docs/porting.md) before changing anything: it settles the architecture and the workflow.
- Read Blood's skill before writing Blood: `~/.blood/default/share/skill/SKILL.md`.
- Run `. tools/env.sh` in every shell.
- Commands of this port are named `bluau`, `bluau-ast` and so on; plain `luau` and `luau-ast` always mean upstream's.

```sh
blood test ast/parser.blood                 # inner loop
tools/build.sh bluau-ast                    # build/bluau-ast
tools/parity.sh ast FILE...                 # compare with upstream, byte for byte
tools/bench.sh [PATTERN]                    # time bluau against upstream
blood check && blood lint                   # before you finish
```

`tools/oracle.sh` fetches and builds upstream Luau for `tools/parity.sh`.
