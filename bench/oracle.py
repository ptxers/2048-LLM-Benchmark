"""Expectimax 2048 oracle (nneonneo-style row heuristic, 64-bit board). Used for the baseline and to grade LLM moves."""
MOVES = "UDLR"

def _row_tables():
    left, heur = [0] * 65536, [0.0] * 65536
    for row in range(65536):
        r = [(row >> (4 * i)) & 15 for i in range(4)]
        empty = r.count(0)
        merges, prev, run = 0, 0, 0
        for v in r:
            if v:
                if v == prev:
                    run += 1
                else:
                    if run: merges += 1 + run
                    run = 0
                    prev = v
        if run: merges += 1 + run
        ml = sum((r[i-1] ** 4 - r[i] ** 4) for i in range(1, 4) if r[i-1] > r[i])
        mr = sum((r[i] ** 4 - r[i-1] ** 4) for i in range(1, 4) if r[i-1] <= r[i])
        heur[row] = 200000.0 + 270.0 * empty + 700.0 * merges - 47.0 * min(ml, mr) - 11.0 * sum(v ** 3.5 for v in r)
        vals = [v for v in r if v]
        out, i = [], 0
        while i < len(vals):
            if i + 1 < len(vals) and vals[i] == vals[i+1]:
                out.append(min(vals[i] + 1, 15)); i += 2
            else:
                out.append(vals[i]); i += 1
        out += [0] * (4 - len(out))
        left[row] = sum(v << (4 * k) for k, v in enumerate(out))
    return left, heur

LEFT, HEUR = _row_tables()
REV = [((r & 15) << 12) | ((r & 0xF0) << 4) | ((r >> 4) & 0xF0) | (r >> 12) for r in range(65536)]
RIGHT = [REV[LEFT[REV[r]]] for r in range(65536)]

def transpose(x):
    a1 = x & 0xF0F00F0FF0F00F0F; a2 = x & 0x0000F0F00000F0F0; a3 = x & 0x0F0F00000F0F0000
    a = a1 | (a2 << 12) | (a3 >> 12)
    b1 = a & 0xFF00FF0000FF00FF; b2 = a & 0x00FF00FF00000000; b3 = a & 0x00000000FF00FF00
    return b1 | (b2 >> 24) | (b3 << 24)

def _rows(x, t):
    return t[x & 0xFFFF] | (t[(x >> 16) & 0xFFFF] << 16) | (t[(x >> 32) & 0xFFFF] << 32) | (t[x >> 48] << 48)

def move(x, m):
    if m == "L": return _rows(x, LEFT)
    if m == "R": return _rows(x, RIGHT)
    return transpose(_rows(transpose(x), LEFT if m == "U" else RIGHT))

def evaluate(x):
    t = transpose(x)
    return (HEUR[x & 0xFFFF] + HEUR[(x >> 16) & 0xFFFF] + HEUR[(x >> 32) & 0xFFFF] + HEUR[x >> 48]
            + HEUR[t & 0xFFFF] + HEUR[(t >> 16) & 0xFFFF] + HEUR[(t >> 32) & 0xFFFF] + HEUR[t >> 48])

def encode(board):
    x = 0
    for i, v in enumerate(board):
        if v:
            x |= (v.bit_length() - 1) << (4 * i)
    return x

def _chance(x, depth, p, cache):
    if depth == 0 or p < 0.002:
        return evaluate(x)
    key = (x, depth)
    hit = cache.get(key)
    if hit is not None:
        return hit
    empties = [s for s in range(0, 64, 4) if not (x >> s) & 15]
    pc = p / len(empties)
    total = 0.0
    for s in empties:
        total += 0.9 * _max(x | (1 << s), depth, pc * 0.9, cache)
        total += 0.1 * _max(x | (2 << s), depth, pc * 0.1, cache)
    total /= len(empties)
    cache[key] = total
    return total

def _max(x, depth, p, cache):
    best = 0.0
    for m in MOVES:
        y = move(x, m)
        if y != x:
            v = _chance(y, depth - 1, p, cache)
            if v > best:
                best = v
    return best

def values(board, depth=2):
    """{move: expectimax value} for every legal move."""
    x, cache = encode(board), {}
    out = {}
    for m in MOVES:
        y = move(x, m)
        if y != x:
            out[m] = _chance(y, depth - 1, 1.0, cache)
    return out
