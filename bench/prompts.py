"""The observation an agent sees. Two tracks:
  preview - current board plus the board each legal move would produce (before the random spawn)
  raw     - current board and the legal move letters only
"""
from game2048 import slide, legal_moves, NAMES

SYSTEM = (
    "You are an expert 2048 player. The board is 4x4 and 0 means an empty cell. "
    "A move (U=up, D=down, L=left, R=right) slides all tiles that way; two equal tiles that collide merge into their sum. "
    "Then a new 2 or 4 appears in an empty cell. Goal: make a 2048 tile in as few moves as possible. "
    "Good play keeps the largest tile in a corner, keeps rows ordered, merges often and keeps many cells empty. "
    "Reply with one letter only."
)


def grid(b, sep="\n"):
    return sep.join(" ".join(str(b[r * 4 + c]) for c in range(4)) for r in range(4))


def user_prompt(board, track):
    legal = legal_moves(board)
    s = "Board:\n" + grid(board) + "\n"
    if track == "preview":
        s += "Result of each possible move (rows top to bottom, separated by /):\n"
        for m in legal:
            new, pts, _ = slide(board, m)
            s += f"{m} ({NAMES[m]}): {grid(new, ' / ')} | gain {pts}, empty {new.count(0)}\n"
    else:
        s += "Possible moves: " + ", ".join(f"{m} ({NAMES[m]})" for m in legal) + "\n"
    s += "Best move? One letter."
    return s
