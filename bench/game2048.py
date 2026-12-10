"""Deterministic 2048 engine (stdlib only). Board = list of 16 ints (0 = empty), row-major."""
import random

MOVES = "UDLR"
NAMES = {"U": "up", "D": "down", "L": "left", "R": "right"}
LINES = {
    "L": [[r * 4 + c for c in range(4)] for r in range(4)],
    "R": [[r * 4 + c for c in range(3, -1, -1)] for r in range(4)],
    "U": [[r * 4 + c for r in range(4)] for c in range(4)],
    "D": [[r * 4 + c for r in range(3, -1, -1)] for c in range(4)],
}


def slide(board, move):
    """Return (new_board, points, changed) without spawning."""
    new, pts = board[:], 0
    for line in LINES[move]:
        vals = [board[i] for i in line if board[i]]
        out, i = [], 0
        while i < len(vals):
            if i + 1 < len(vals) and vals[i] == vals[i + 1]:
                out.append(vals[i] * 2)
                pts += vals[i] * 2
                i += 2
            else:
                out.append(vals[i])
                i += 1
        out += [0] * (4 - len(out))
        for idx, v in zip(line, out):
            new[idx] = v
    return new, pts, new != board


def legal_moves(board):
    return [m for m in MOVES if slide(board, m)[2]]


class Game:
    def __init__(self, seed, target=2048):
        self.seed, self.target = seed, target
        self.rng = random.Random(seed)
        self.board = [0] * 16
        self.score = 0
        self.moves = 0
        self._spawn()
        self._spawn()

    def _spawn(self):
        empty = [i for i, v in enumerate(self.board) if not v]
        cell = empty[int(self.rng.random() * len(empty))]
        self.board[cell] = 2 if self.rng.random() < 0.9 else 4

    def step(self, move):
        new, pts, changed = slide(self.board, move)
        if not changed:
            raise ValueError("illegal move " + move)
        self.board = new
        self.score += pts
        self.moves += 1
        self._spawn()
        return pts

    @property
    def max_tile(self):
        return max(self.board)

    @property
    def won(self):
        return self.max_tile >= self.target

    @property
    def over(self):
        return self.won or not legal_moves(self.board)
