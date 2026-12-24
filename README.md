<img src="assets/icon.svg" width="64" height="64" alt="">

# bluau

The [Luau](https://luau.org) language, ported from C++ to [Blood](https://github.com/anomalyco/blood). It follows Luau 0.751.

**Experimental.** The interpreter, the compiler, both type solvers, the linter, autocomplete and native code are ported, and are
compared with upstream on every script it ships. It is young, and nobody has reviewed its security: don't run scripts with it
that you don't trust.

- [docs/differences.md](docs/differences.md): what differs from upstream on purpose
- [docs/open-work.md](docs/open-work.md): known gaps
- [docs/audit.md](docs/audit.md): which of upstream's tests are covered
- [docs/performance](docs/performance/README.md): speed compared with upstream, which is still being worked on
- [docs/porting.md](docs/porting.md): the design

```sh
. tools/env.sh                  # needs Blood 0.0.20, and lld for the fastest build
tools/build.sh --release        # builds the commands into build/release/
build/release/bluau script.luau # runs a script; without a file, starts an interactive session
```

To work on bluau, `tools/build.sh` builds into `build/`. It is much faster after an edit, and the commands are up to 10% slower.

On x64 Linux, `bluau` compiles functions that run a lot to machine code. `--no-codegen` turns that off. Everywhere else it interprets.

See [Embedding bluau](docs/embedding.md) to run or type check a string from Blood.

| Command | Does what upstream's does |
|---|---|
| `bluau` | Runs scripts and starts the interactive interpreter |
| `bluau-analyze` | `luau-analyze`: type checks and lints |
| `bluau-compile` | `luau-compile`: prints bytecode or assembly |
| `bluau-ast` | `luau-ast`: prints the syntax tree as JSON |
| `bluau-bytecode` | Writes per-function instruction counts to `bytecode-summary.json` |
| `bluau-reduce` | Reduces a source file in place while a command still prints the given text |
| `bluau-vm` | Runs serialized bytecode or the conformance scripts |

At the interactive prompt, Tab completes globals and fields. The arrow keys recall previous commands from
`~/.bluau_history`. Pass `-i` to inspect the last script's globals after running it.

```sh
build/release/bluau -O2 script.luau --program-args first second
build/release/bluau --coverage script.luau
build/release/bluau-bytecode --summary-file=counts.json script.luau
```

Run `bluau-reduce` on a copy. It rewrites the file for each trial, replaces `{}` in the shell command with the file
name, and searches the command's standard output for the given text.

To compare with upstream, `tools/oracle.sh` fetches and builds it, and `tools/parity.sh ast` compares a command with it on every
script upstream ships.

## License

Luau is licensed under the [MIT License](LICENSE), and parts of it derive from [Lua 5.1](LICENSE-lua.txt). This port keeps
both; [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) lists the rest. bluau is an independent project, not affiliated with
or endorsed by Roblox.
