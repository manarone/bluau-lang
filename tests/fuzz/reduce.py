"""Shrinks a failing program: whole lines first, then blocks, tokens and the insides of tokens."""
import time

from mutate import tokens


def remove_chunks(parts, join, fails, deadline):
    """Delta debugging: takes out runs of parts, long ones first, for as long as the program still fails."""
    size = max(1, len(parts) // 2)
    while True:
        i, changed = 0, False
        while i < len(parts):
            if time.time() > deadline:
                return parts
            candidate = parts[:i] + parts[i + size:]
            if candidate and fails(join(candidate)):
                parts, changed = candidate, True
            else:
                i += size
        if size == 1 and not changed:
            return parts
        size = max(1, size // 2)


OPENERS = (b"function", b"do", b"then", b"repeat", b"(", b"{", b"[")
CLOSERS = (b"end", b"until", b")", b"}", b"]")


def unwrap(parts, fails, deadline):
    """Takes out an opening token together with its closing one, or everything between them."""
    i = 0
    while i < len(parts):
        if time.time() > deadline:
            return parts
        if parts[i] in OPENERS:
            depth, j = 0, i
            while j < len(parts):
                if parts[j] in OPENERS:
                    depth += 1
                elif parts[j] in CLOSERS:
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if j < len(parts):
                options = [parts[:i] + parts[j + 1:], parts[:i] + parts[i + 1:j] + parts[j + 1:], parts[:i + 1] + [b" "] + parts[j:]]
                for candidate in options:
                    if len(candidate) < len(parts) and fails(b"".join(candidate)):
                        parts = candidate
                        i = max(-1, i - 2)
                        break
        i += 1
    return parts


def simplify(parts, fails, deadline):
    """Shorter names, numbers and strings."""
    seen = {}
    for i, t in enumerate(list(parts)):
        if time.time() > deadline:
            return parts
        options = []
        if t[0:1].isdigit() and t not in (b"0", b"1"):
            options = [b"0", b"1"]
        elif t[0:1] in b"\"'`" and len(t) > 2:
            options = [t[:1] + t[:1], t[:1] + b"a" + t[:1], t[: len(t) // 2] + t[:1]]
        elif t.isspace() and t not in (b" ", b"\n"):
            options = [b" ", b"\n"]
        for o in options:
            candidate = parts[:i] + [o] + parts[i + 1:]
            if fails(b"".join(candidate)):
                parts = candidate
                break
    # rename all uses of a name at once
    for t in sorted({t for t in parts if t[0:1].isalpha() and len(t) > 1 and any(c in b"0123456789" for c in t)}):
        if time.time() > deadline:
            break
        for new in (b"a", b"b", b"c", b"d", b"e", b"x", b"y", b"z"):
            if new not in seen and new not in parts:
                candidate = [new if x == t else x for x in parts]
                if fails(b"".join(candidate)):
                    parts = candidate
                    seen[new] = True
                break
    return parts


def reduce_source(source, fails, seconds):
    deadline = time.time() + seconds
    if not fails(source):
        return source
    before = None
    while before != source and time.time() < deadline:
        before = source
        source = b"\n".join(remove_chunks(source.split(b"\n"), b"\n".join, fails, deadline))
        parts = tokens(source)
        if len(parts) < 6000:
            parts = unwrap(parts, fails, deadline)
            parts = remove_chunks(parts, b"".join, fails, deadline)
            parts = simplify(parts, fails, deadline)
        source = b"".join(parts)
    return source
