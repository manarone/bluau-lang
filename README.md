<img src="assets/icon.svg" width="64" height="64" alt="">

# bluau

The [Luau](https://luau.org) language, ported from C++ to [Blood](https://github.com/anomalyco/blood). It follows Luau 0.751.

**Work in progress.** Scripts run, also as machine code on x64 Linux; the type checker is not finished. See
[docs/porting.md](docs/porting.md) for the design and how it is compared with upstream, and
[docs/differences.md](docs/differences.md) for what differs on purpose. The [audit](docs/audit.md) lists coverage by upstream test file.

```sh
. tools/env.sh          # needs Blood 0.0.20
tools/build.sh          # builds the commands into build/
build/bluau script.luau # runs a script; without a file, starts an interactive session
```

See [Embedding bluau](docs/embedding.md) to run or type check a string from Blood.

| Command | Does what upstream's does |
|---|---|
| `bluau` | Runs scripts and starts the interactive interpreter |
| `bluau-compile` | `luau-compile`: prints bytecode |
| `bluau-ast` | `luau-ast`: prints the syntax tree as JSON |
| `bluau-bytecode` | Writes per-function instruction counts to `bytecode-summary.json` |
| `bluau-reduce` | Reduces a source file in place while a command still prints the given text |
| `bluau-vm` | Runs serialized bytecode or the conformance scripts |

At the interactive prompt, Tab completes globals and fields. The arrow keys recall previous commands from
`~/.bluau_history`. Pass `-i` to inspect the last script's globals after running it.

```sh
build/bluau -O2 script.luau --program-args first second
build/bluau --coverage script.luau
build/bluau-bytecode --summary-file=counts.json script.luau
```

Run `bluau-reduce` on a copy. It rewrites the file for each trial, replaces `{}` in the shell command with the file
name, and searches the command's standard output for the given text.

To compare with upstream, `tools/oracle.sh` fetches and builds it, and `tools/parity.sh ast` compares a command with it on every
script upstream ships.

## License

Luau is licensed under the [MIT License](LICENSE), and parts of it derive from [Lua 5.1](LICENSE-lua.txt). This port keeps
both; [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) lists the rest. bluau is an independent project, not affiliated with
or endorsed by Roblox.
