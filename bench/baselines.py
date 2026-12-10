#!/usr/bin/env python3
"""Reference players for the same seeds the models play: random, greedy, corner heuristic, depth-2 expectimax.
usage: python bench/baselines.py [--seeds 101-130] [--out reference/baselines.json] [--procs 2]
These are not models; they show what a trivial strategy scores on the exact same games (same seeds, same random spawns)."""
import argparse, json, os, random, sys, time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from game2048 import Game, slide, legal_moves   # noqa: E402
import oracle                                    # noqa: E402


def agent(name, g, rng):
    legal = legal_moves(g.board)
    if name == "random":
        return rng.choice(legal)
    if name == "corner":                         # always prefer Down, then Left, Right, Up
        return next(m for m in "DLRU" if m in legal)
    if name == "greedy":                         # biggest immediate merge score, then most empty cells
        return max(legal, key=lambda m: (slide(g.board, m)[1], slide(g.board, m)[0].count(0), -"DLRU".index(m)))
    v = oracle.values(g.board, 2)                # expectimax, depth 2
    return max(v, key=v.get)


def play(job):
    name, seed = job
    g, rng, t = Game(seed), random.Random(seed * 7 + 1), time.time()
    while not g.over:
        g.step(agent(name, g, rng))
    return {"model": name, "seed": seed, "moves": g.moves, "score": g.score, "max_tile": g.max_tile, "won": g.won}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="101-130")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "reference", "baselines.json"))
    ap.add_argument("--procs", type=int, default=2)
    a = ap.parse_args()
    lo, hi = map(int, a.seeds.split("-"))
    jobs = [(n, s) for n in ("random", "greedy", "corner", "expectimax") for s in range(lo, hi + 1)]
    with Pool(a.procs) as p:
        games = list(p.imap(play, jobs))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump({"games": games}, open(a.out, "w"))
    for n in ("random", "greedy", "corner", "expectimax"):
        g = [x for x in games if x["model"] == n]
        print(f"{n:10s} games {len(g)}  avg score {sum(x['score'] for x in g)/len(g):8.0f}  best tile {max(x['max_tile'] for x in g)}"
              f"  wins {sum(x['won'] for x in g)}")
