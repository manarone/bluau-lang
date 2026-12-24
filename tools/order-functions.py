#!/usr/bin/env python3
"""Finds out which functions of bluau small scripts call, and writes them down as an order for the linker.

  tools/order-functions.py BINARY OUT SMALL... -- SCRIPT...     writes OUT.ld for GNU ld and OUT.symbols for lld

The kernel maps a program in windows of 64 KB around the places that run. bluau has 6 MB of code, of which an empty script calls
0.3 MB. Scattered over the binary, that brings most of it into memory. With this order, the functions that the first small script calls
come first, then what each further small script adds, then those of the other scripts, the ones that most of them call first. The rest
stays where it was. tools/build.sh makes the order anew for each build of bluau and links a second time, so there is no list that
could get old. See docs/performance/build.md.

It puts a breakpoint on the first byte of every function and takes it away when it is hit, so that a function costs time only once.
The same binary always gives the same order, wherever the checkout is. For that, the scripts run from copies in a folder that always has
the same name, as paths of another length take other functions, and the tool answers for the clock, with a time that advances by the
same amount at each call: the collector looks at it to decide when to run.

BINARY needs its symbols and has to be built from one section per function. Only for x86-64 Linux. Exits 1 with a reason if it can't
do it: the build then goes on without an order.
"""
import collections
import ctypes
import fcntl
import os
import re
import shutil
import signal
import struct
import sys

TRACEME, CONT, GETREGS, SETREGS, SETOPTIONS = 0, 7, 12, 13, 0x4200
EXITKILL = 0x100000
RSI, RAX, RIP, RSP = 13, 10, 16, 19  # places in user_regs_struct, in words
TICK = 1000  # nanoseconds from one look at the clock to the next
ROOM = "/tmp/bluau-order"  # where the scripts run
DEEP = ROOM + "/a/folder/with/a/path/that/is/long/and/has/many/parts"
BREAK = b"\xcc"
libc = ctypes.CDLL(None, use_errno=True)
libc.ptrace.argtypes = [ctypes.c_long, ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p]
libc.ptrace.restype = ctypes.c_long


def stop(why):
    sys.exit(f"order-functions: {why}")


def ptrace(request, pid, address=None, data=None):
    if libc.ptrace(request, pid, address, data) == -1:
        stop(f"ptrace failed: {os.strerror(ctypes.get_errno())}")


class Program:
    """What there is to know from the file: the functions, the code with a breakpoint on each, and where it keeps the address of
    the C library's clock."""

    def __init__(self, path):
        self.path = os.path.realpath(path)
        with open(path, "rb") as f:
            raw = f.read()
        if raw[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<H", raw, 18)[0] != 62:
            stop("no x86-64 ELF file")
        phoff, shoff = struct.unpack_from("<QQ", raw, 32)
        phsize, phnum, shsize, shnum = struct.unpack_from("<HHHH", raw, 54)
        segments = [struct.unpack_from("<IIQQQQ", raw, phoff + i * phsize) for i in range(phnum)]
        code = next(((va, off, size) for kind, flags, off, va, _, size in segments if kind == 1 and flags & 1), None)
        if code is None:
            stop("the file has no code")
        self.start, offset, size = code
        text = raw[offset:offset + size]
        sections = [struct.unpack_from("<IIQQQQIIQQ", raw, shoff + i * shsize) for i in range(shnum)]
        name_at = lambda table, i: raw[sections[table][4] + i:raw.index(b"\0", sections[table][4] + i)].decode()
        self.names, self.clock = collections.defaultdict(list), None
        for _, kind, _, _, off, length, link, _, _, entry in sections:
            if kind == 2:  # symbols
                for at in range(off, off + length, entry):
                    name, info, _, _, value, count = struct.unpack_from("<IBBHQQ", raw, at)
                    if info & 15 == 2 and count and self.start <= value < self.start + size:
                        self.names[value].append(name_at(link, name))
            elif kind == 4:  # relocations
                for at in range(off, off + length, entry):
                    slot, info, _ = struct.unpack_from("<QQq", raw, at)
                    if info >> 32 and link:
                        symbol = sections[link][4] + (info >> 32) * 24
                        if name_at(sections[link][6], struct.unpack_from("<I", raw, symbol)[0]) == "clock_gettime":
                            self.clock = slot
        if not self.names:
            stop("the binary has no symbols")
        if self.clock is None:
            stop("the binary gets the time in a new way, so the order would vary")
        self.main = next((a for a, names in self.names.items() if "main" in names), None)
        if self.main is None:
            stop("the binary has no main")
        self.first = {a: text[a - self.start:a - self.start + 1] for a in self.names}
        patched = bytearray(text)
        for a in self.names:
            patched[a - self.start:a - self.start + 1] = BREAK
        self.patched = bytes(patched)

    def called(self, *arguments):
        """The addresses of the functions that run while the command executes a script in ROOM."""
        pid = os.fork()
        if pid == 0:
            nul = os.open("/dev/null", os.O_RDWR)
            for fd in range(3):
                os.dup2(nul, fd)
            os.chdir(ROOM)
            libc.ptrace(TRACEME, 0, None, None)
            os.execve(self.path, ["bluau", *arguments], {"PATH": "/usr/bin:/bin"})
        _, status = os.waitpid(pid, 0)
        if not os.WIFSTOPPED(status):
            stop(f"can't trace {self.path}")
        ptrace(SETOPTIONS, pid, None, EXITKILL)
        with open(f"/proc/{pid}/maps") as f:
            base = min((int(line.split("-")[0], 16) for line in f if line.rstrip().endswith(self.path)), default=None)
        if base is None:
            stop(f"can't find {self.path} in its own process")
        hit, regs, clock, now = set(), (ctypes.c_ulonglong * 27)(), None, 10**12
        with open(f"/proc/{pid}/mem", "r+b", buffering=0) as memory:

            def at(address, data):
                memory.seek(address)
                memory.write(data)

            def word(address):
                memory.seek(address)
                return struct.unpack("<Q", memory.read(8))[0]

            at(base + self.start, self.patched)
            give = 0
            while True:
                ptrace(CONT, pid, None, give)
                _, status = os.waitpid(pid, 0)
                if not os.WIFSTOPPED(status):
                    break
                give = os.WSTOPSIG(status)
                if give != signal.SIGTRAP:
                    continue
                ptrace(GETREGS, pid, None, regs)
                here = regs[RIP] - 1
                if here == clock:
                    # answer as clock_gettime(_, time) would, and return to the caller
                    now += TICK
                    at(regs[RSI], struct.pack("<QQ", now // 10**9, now % 10**9))
                    regs[RAX], regs[RIP], regs[RSP] = 0, word(regs[RSP]), regs[RSP] + 8
                elif here - base in self.first and here - base not in hit:
                    hit.add(here - base)
                    at(here, self.first[here - base])
                    regs[RIP] = here
                    if here - base == self.main:
                        # the loader has filled in the address by now
                        clock = word(base + self.clock)
                        at(clock, BREAK)
                else:
                    continue
                give = 0
                ptrace(SETREGS, pid, None, regs)
        if status != 0:
            stop(f"bluau {' '.join(arguments)} failed with status {status}")
        return hit


def main():
    if "--" not in sys.argv[4:-1]:
        sys.exit(__doc__)
    split = sys.argv.index("--")
    signal.alarm(120)  # a build must not hang because bluau does; this takes 2 seconds
    program, out = Program(sys.argv[1]), sys.argv[2]
    os.makedirs(ROOM, mode=0o700, exist_ok=True)
    room = os.open(ROOM, os.O_DIRECTORY | os.O_NOFOLLOW)
    if os.fstat(room).st_uid != os.getuid():
        stop(f"{ROOM} belongs to somebody else")
    fcntl.flock(room, fcntl.LOCK_EX)  # other checkouts use it too
    os.makedirs(DEEP, exist_ok=True)
    for path in sys.argv[3:split] + sys.argv[split + 1:]:
        for folder in ROOM, DEEP:
            shutil.copy(path, folder)
    small, scripts = ([os.path.basename(path) for path in paths] for paths in (sys.argv[3:split], sys.argv[split + 1:]))
    usual = {script: program.called(script) for script in scripts}
    for script in small:
        usual[script] = program.called(script) | program.called(f"{DEEP}/{script}")
    uses = collections.Counter(a for hit in usual.values() for a in hit)
    # Without machine code, the interpreter's loop and what it calls are other copies.
    others = [("--no-codegen", script) for script in small + scripts] + [("--codegen", script) for script in small]
    rest = collections.Counter(a for other in others for a in program.called(*other))
    first = {a: i for i, script in reversed(list(enumerate(small))) for a in usual[script]}
    order = sorted(uses.keys() | rest.keys(), key=lambda a: (first.get(a, len(small)), -uses[a], -rest[a], a))
    # a function has several names if the linker merged it with others of the same code
    order = [name for a in order for name in program.names[a] if re.fullmatch(r"[\w.$]+", name)]
    with open(out + ".ld", "w") as f:
        # functions marked as cold have sections of their own, but some of them run at every start
        f.write(".text : {\n" + "".join(f"  *(.text.{name} .text.unlikely.{name})\n" for name in order) + "}\n")
    with open(out + ".symbols", "w") as f:
        f.write("".join(name + "\n" for name in order))
    known = sum(map(len, program.names.values()))
    print(f"order-functions: {len(order)} of {known} functions come first, {len(usual[small[0]])} that every script calls")


try:
    main()
except OSError as error:
    stop(error)
