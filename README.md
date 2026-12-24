<img src="assets/icon.svg" width="64" height="64" alt="">

# bluau

The [Luau](https://luau.org) language, ported from C++ to [Blood](https://github.com/anomalyco/blood). It follows Luau 0.751.

**Experimental.** The interpreter, the compiler, both type solvers, the linter, autocomplete and native code are ported, and are
compared with upstream on every script it ships. It is young, and nobody has reviewed its security: don't run scripts with it
that you don't trust.

![A film about bluau: a drop of blood turns the moon red, then what is faster, what is bigger, and where the two differ](assets/bluau-film.webp)

[Download it with sound](https://github.com/manarone/bluau-lang/raw/main/assets/bluau.mp4) (34 seconds, 9 MB). A Blood program drew every
frame; the moon is from the maps of NASA's Scientific Visualization Studio.

## Why use it

- **It is the same language.** Scripts, types and error messages are those of Luau 0.751, apart from a few
  [listed differences](docs/differences.md). What scripts print, what they compile to, how they parse and what the type checker says is
  compared with upstream on every script it ships, and about 876,000 random programs ran through both for this version.
- **It is fast without flags.** On x64 Linux, `bluau` compiles functions that run a lot to machine code while the script runs. Upstream's
  `luau` interprets unless you ask for machine code.
- **It checks types quickly.** `bluau-analyze` takes about a quarter of the CPU cycles, and prints the same for any number of threads.
- **It starts small.** An empty script takes 3.5 MB of memory, 5.9 MB with upstream.
- **Memory accesses are checked.** Blood checks them, and only the code in `native/`, which runs machine code, can go around that.
- **It embeds in Blood programs** without C or C++. See [Embedding bluau](docs/embedding.md).

Use upstream's Luau if you need something proven, a C or C++ API, or another system: bluau is only tested on x64 Linux, and it makes machine
code for that alone. Where it only interprets, it takes about 11% more CPU cycles than upstream's interpreter.

## Performance

What bluau takes compared with Luau 0.751; 0.50x is half, so lower is better.

| Work | CPU cycles | Memory |
|---|---:|---:|
| Running scripts, default settings | **0.47x** | 0.99x |
| Type checking | **0.28x** | 0.61x |
| Compiling to bytecode | **0.35x** | 0.95x |
| Parsing | **0.47x** | 0.98x |
| Starting | **0.33x** | 0.67x |
| Running scripts, machine code on both sides | 0.92x | 0.89x |
| Running scripts, interpreters only | 1.11x | 0.86x |

These are averages over upstream's own benchmarks, measured on one Ryzen 9 7900X with a plain release build of upstream. With default
settings, 35 of 37 benchmark scripts take fewer cycles than with `luau`. The other two are level with it or 3% slower. `tools/oracle.sh` and
`tools/bench.sh --default` compare them on your machine; [docs/performance](docs/performance/README.md) has the details.

## Documentation

- [docs/differences.md](docs/differences.md): what differs from upstream on purpose
- [docs/open-work.md](docs/open-work.md): known gaps
- [docs/audit.md](docs/audit.md): which of upstream's tests are covered
- [docs/performance](docs/performance/README.md): how the speed was reached and measured
- [docs/porting.md](docs/porting.md): the design

## Build and run

```sh
. tools/env.sh                  # needs Blood 0.0.20, and lld for the fastest build
tools/build.sh --release        # builds the commands into build/release/
build/release/bluau script.luau # runs a script; without a file, starts an interactive session
```

To work on bluau, `tools/build.sh` builds into `build/`. It is much faster after an edit, and the commands are up to 10% slower.

On x64 Linux, `bluau` compiles functions that run a lot to machine code. `--no-codegen` turns that off. Everywhere else it interprets.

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
