# extra sections: preview vs raw, thinking vs non-thinking (exec'd from video2.py; uses its globals)
MONO = 'DejaVu Sans Mono'
TT = collections.defaultdict(lambda: collections.defaultdict(dict))
for _g in G: TT[_g['model']][_g['track']].setdefault(_g['seed'], []).append(_g['score'])
def _m3(m, t):
    s = [x for v in TT[m][t].values() for x in v]; return sum(s) / len(s)
PVv = {m: avg3[m] for m in models}; RWv = {m: _m3(m, 'raw') for m in models}
S101 = lambda m, t: TT[m][t][101][0]

def card(ax, x, y, w, h, title, tcol, lines, mono=True, fs=15):
    ax.add_patch(mpatches.FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=16', fc='white', ec=tcol, lw=2.4))
    ax.text(x + 24, y + 36, title, fontsize=21, fontweight='bold', color=tcol, va='center')
    for i, ln in enumerate(lines):
        ax.text(x + 24, y + 84 + i * (fs * 1.75), ln, fontsize=fs, family=(MONO if mono else None), va='center', color=INK)

def sec_intro(big, sub, cards, T=6.0, tag=None):
    # cards: list of (title, color, lines, height)
    for f in range(int(T * FPS)):
        t = f / FPS; fig, ax = newfig()
        ax.text(40, 62, big, fontsize=33, fontweight='bold', va='center'); ax.text(40, 104, sub, fontsize=15, color=MUTE, va='center')
        y = 170
        for k, (title, col, lines, h) in enumerate(cards):
            a = ease((t - 0.3 - k * 1.1) / 0.6)
            if a > 0.01:
                fig2 = None
                n0 = len(ax.patches) + len(ax.texts)
                card(ax, 40, y, 1000, h, title, col, lines)
                for p in ax.patches[len([1]):]: pass
                # fade: set alpha of the newly added artists
                for art in list(ax.patches)[-1:] + list(ax.texts)[-(len(lines) + 1):]: art.set_alpha(a)
            y += h + 24
        emit(fig, tag if (tag and f == int(T * FPS) - 5) else None); plt.close(fig)

def dumbbell(big, sub, ids, A, B, la, lb, caps, axmax, ticks, T, tag, ca='#9a9a9a', note=''):
    ids = sorted(ids, key=lambda m: -(B[m] - A[m])); n = len(ids)
    X0, X1 = 360, 950; scl = (X1 - X0) / axmax; Y0, Y1 = 262, 1262; pitch = (Y1 - Y0) / n
    fig, ax = newfig()
    ax.text(40, 62, big, fontsize=31, fontweight='bold', va='center'); ax.text(40, 104, sub, fontsize=15, color=MUTE, va='center')
    cap = ax.text(40, 162, "", fontsize=19, va='center', fontweight='bold'); cap2 = ax.text(40, 194, "", fontsize=13.5, va='center', color=MUTE)
    ax.plot([X0 + 4], [232], marker='o', ms=10, mfc='white', mec=ca, mew=2.4, ls=''); ax.text(X0 + 20, 232, la, fontsize=12.5, va='center', color=MUTE)
    ax.plot([X0 + 230], [232], marker='o', ms=11, color=COL['gpu'], mec='white', ls=''); ax.text(X0 + 246, 232, lb, fontsize=12.5, va='center', color=MUTE)
    for tv in ticks:
        ax.plot([X0 + tv * scl] * 2, [Y0 - 6, Y1 + 4], color=GRID, lw=1.1, zorder=0); ax.text(X0 + tv * scl, Y1 + 22, f"{tv:,}", fontsize=10, color=MUTE, ha='center', va='center')
    ra = []; rb = []; rl = []; rt = []
    for i, m in enumerate(ids):
        y = Y0 + pitch * (i + .5); badge_at(ax, LAB[m], 40, y, 30)
        ax.text(62, y - 7, nm(m), fontsize=11, va='center', fontweight='bold'); ax.text(62, y + 10, f"{LAB[m]}  -  {QU[m]}", fontsize=8.3, va='center', color=MUTE)
        up = B[m] > A[m]; lc = '#2e8b57' if up else RED
        l, = ax.plot([X0 + A[m] * scl] * 2, [y, y], color=lc, lw=4, alpha=0, solid_capstyle='round', zorder=2); rl.append(l)
        da, = ax.plot([X0 + A[m] * scl], [y], marker='o', ms=0, mfc='white', mec=ca, mew=2.2, ls='', zorder=3); ra.append(da)
        db, = ax.plot([X0 + A[m] * scl], [y], marker='o', ms=0, color=COL[hw(m)], mec='white', mew=1.0, ls='', zorder=4); rb.append(db)
        rt.append(ax.text(X1 + 22, y, f"{B[m] - A[m]:+,.0f}", fontsize=10.5, fontweight='bold', color=lc, va='center', ha='left', alpha=0))
    if note: ax.text(40, 1322, note, fontsize=10.5, color=MUTE, va='center')
    for f in range(int(T * FPS)):
        t = f / FPS
        for (te, c, c2) in caps:
            if t < te: break
        cap.set_text(c); cap2.set_text(c2)
        for i, m in enumerate(ids):
            pa = ease((t - 0.3 - i * 0.05) / 0.35); ra[i].set_markersize(10 * pa)
            pb = ease((t - 3.2 - i * 0.06) / 0.9); x = X0 + (A[m] + (B[m] - A[m]) * pb) * scl
            rb[i].set_markersize(11.5 * (1 if pb > 0 else 0)); rb[i].set_xdata([x])
            rl[i].set_alpha(0.85 if pb > 0 else 0); rl[i].set_xdata([X0 + A[m] * scl, x]); rt[i].set_alpha(ease((t - 4.6 - i * 0.06) / 0.5))
        emit(fig, tag if (tag and f == int((T - 1.5) * FPS)) else None)
    plt.close(fig)
    return ids

def sec_pr():
    sec_intro("Raw prompt vs preview prompt", "Same models, same games. Only what the prompt shows changes.", [
        ("RAW: the board and the legal letters", '#7a7f87', ["board:", "  .   2   .   4", "  .   .   8   .", "  .   2   .   .", "  4   .   .   .", "", "legal moves: U L D R", "answer with one letter"], 330),
        ("PREVIEW: the same, plus what each move would do", COL['gpu'], ["board:", "  .   2   .   4", "  .   .   8   .", "  .   2   .   .", "  4   .   .   .", "", "U: points gained, board after", "L: points gained, board after", "D: points gained, board after", "R: points gained, board after", "answer with one letter"], 450)], T=7.0, tag='pr_intro')
    gain = {m: PVv[m] - RWv[m] for m in models}; w = sum(g > 0 for g in gain.values()); tie = sum(abs(g) < 1 for g in gain.values()); lose = sum(g < -1 for g in gain.values())
    best = max(gain, key=gain.get); mp = st.mean(PVv.values()); mr = st.mean(RWv.values())
    caps = [(3.0, "Raw score, one dot per model", "Average of 3 games per model on the raw prompt"),
            (7.5, f"Preview beat raw for {w} of 26 models", f"Average {mr:,.0f} points raw, {mp:,.0f} with preview"),
            (11.5, f"Biggest jump: {nm(best)}", f"{RWv[best]:,.0f} raw to {PVv[best]:,.0f} with preview"),
            (99, f"Raw won for {lose}, one tied", "Dory, Huginn, qwen3.5-2b and r1-1.5b did better flying blind")]
    ids = dumbbell("Does seeing the outcome help?", "Average score over 3 games per model, sorted by how much preview helped", models, RWv, PVv,
                   "raw prompt", "preview prompt", caps, 9000, [0, 2000, 4000, 6000, 8000], 15.0, 'pr_chart', note="3 games per model (seeds 101-103), temperature 0. Dot colour: blue GPU, orange board CPU.")
    print('pr', w, tie, lose, round(mp), round(mr), nm(best))

def sec_think():
    sec_intro("Thinking vs non-thinking", "Does letting a model reason before it moves help?", [
        ("NON-THINKING (everything so far)", '#7a7f87', ["The model reads the board and", "answers with one letter at once.", "", "Temperature 0, no scratchpad."], 230),
        ("THINKING", COL['gpu'], ["The model first writes a short scratchpad,", "then gives its move as one letter.", "", "Budget: 256 tokens for the open models,", "1,024 tokens for Digby.", "", "Slow: one Muse 30B game took 7.4 hours."], 330),
        ("Sample size warning", RED, ["Open models: 1 thinking game each (seed 101),", "compared with their own seed 101 game.", "Treat these as anecdotes, not rankings."], 230)], T=8.0, tag='th_intro')
    for kind, a_t, b_t, bigx in (('preview', 'preview', 'think', "Thinking, preview prompt"), ('raw', 'raw', 'think_raw', "Thinking, raw prompt")):
        A = {m: S101(m, a_t) for m in models}; B = {m: S101(m, b_t) for m in models}
        w = sum(B[m] > A[m] for m in models); ma = st.mean(A.values()); mb_ = st.mean(B.values()); d = mb_ - ma
        caps = [(3.0, "Same game, seed 101, no thinking", "One finished game per model"),
                (99, f"Thinking helped {w} of 26 models", f"Average {ma:,.0f} without, {mb_:,.0f} with thinking ({d:+,.0f})")]
        dumbbell(bigx, "Seed 101 game with and without thinking, sorted by change", models, A, B, "no thinking", "thinking (256 tokens)", caps, 5600 if kind == 'preview' else 3400, ([0, 1000, 2000, 3000, 4000, 5000] if kind == 'preview' else [0, 1000, 2000, 3000]), 11.0, 'th_' + kind,
                 note="One game per model per mode, so single-game luck dominates. Blue GPU, orange board CPU.")
        print('think', kind, w, round(ma), round(mb_), round(d))
    # digby with a real sample
    D = TT[DIG]
    def pair(a, b):
        ks = sorted(set(D[a]) & set(D[b])); return [D[a][k][0] for k in ks], [D[b][k][0] for k in ks]
    px, py = pair('preview', 'think1024'); rx, ry = pair('raw', 'think1024_raw')
    items = [("Preview prompt", len(px), st.mean(px), st.mean(py), sum(b > a for a, b in zip(px, py))), ("Raw prompt", len(rx), st.mean(rx), st.mean(ry), sum(b > a for a, b in zip(rx, ry)))]
    PY0, PY1, VM = 1040, 420, 8000; ys = lambda v: PY0 - v * (PY0 - PY1) / VM
    T = 12.0
    fig, ax = newfig()
    ax.text(40, 62, "Digby Dart 1: a bigger sample", fontsize=31, fontweight='bold', va='center'); ax.text(40, 104, "Paired seeds, same games with and without a 1,024-token thinking budget", fontsize=15, color=MUTE, va='center')
    cap = ax.text(40, 162, "", fontsize=19, va='center', fontweight='bold'); cap2 = ax.text(40, 194, "", fontsize=13.5, va='center', color=MUTE)
    for gv in (0, 2000, 4000, 6000, 8000):
        ax.plot([90, 990], [ys(gv)] * 2, color=GRID, lw=1.2, zorder=0); ax.text(80, ys(gv), f"{gv:,}", ha='right', va='center', fontsize=11, color=MUTE)
    bars = []; vts = []
    cx0 = [300, 740]
    for k, (nmx, n, a, b, wins) in enumerate(items):
        ax.text(cx0[k], 1100, nmx, fontsize=17, fontweight='bold', ha='center', va='center'); ax.text(cx0[k], 1130, f"{n} paired games", fontsize=12, color=MUTE, ha='center', va='center')
        for j, (v, c) in enumerate(((a, '#9a9a9a'), (b, COL['api']))):
            x = cx0[k] - 70 + j * 140; r = mpatches.Rectangle((x - 50, ys(0)), 100, 0, color=c, lw=0); ax.add_patch(r)
            vt = ax.text(x, ys(v) - 18, "", fontsize=16, fontweight='bold', ha='center', va='center'); bars.append((r, v, x)); vts.append(vt)
        ax.text(cx0[k] - 70, 1170, "no thinking", fontsize=11.5, color=MUTE, ha='center', va='center'); ax.text(cx0[k] + 70, 1170, "thinking", fontsize=11.5, color=MUTE, ha='center', va='center')
    dl = [ax.text(cx0[k], 1215, f"{items[k][3] - items[k][2]:+,.0f} points\nthinking won {items[k][4]} of {items[k][1]}", fontsize=16, fontweight='bold', color=RED, ha='center', va='center', alpha=0) for k in range(2)]
    ax.text(40, 1320, "Digby is a hosted API. This is the one model with enough thinking games to compare fairly.", fontsize=10.5, color=MUTE, va='center')
    for f in range(int(T * FPS)):
        t = f / FPS
        c, c2 = ("Thinking made Digby worse", "On both prompts, and on most individual seeds") if t > 6 else ("Average score per game", "Gray: answer straight away. Purple: think first")
        cap.set_text(c); cap2.set_text(c2)
        for i, ((r, v, x), vt) in enumerate(zip(bars, vts)):
            p = ease((t - 0.4 - (i % 2) * 0.5 - (i // 2) * 0.4) / 1.0); r.set_y(ys(v * p)); r.set_height(ys(0) - ys(v * p)); vt.set_y(ys(v * p) - 18); vt.set_text(f"{v * p:,.0f}" if p > 0.05 else "")
        for d_ in dl: d_.set_alpha(ease((t - 6.0) / 0.6))
        emit(fig, 'th_digby' if f == int(10 * FPS) else None)
    plt.close(fig)
    print('digby', items)
    # verdict
    dg = st.mean(PVv[m] - RWv[m] for m in models)
    for f in range(int(7.0 * FPS)):
        t = f / FPS; fig, ax = newfig()
        ax.text(40, 62, "The verdict", fontsize=33, fontweight='bold', va='center'); ax.text(40, 104, "What actually moved the score", fontsize=15, color=MUTE, va='center')
        rows = [("Showing each move's outcome", f"{dg:+,.0f} points on average", f"preview beat raw for {sum(PVv[m] > RWv[m] for m in models)} of 26 models, 3 games each", '#2e8b57'),
                ("Letting open models think (256 tokens)", "within noise", "1 game each: up on the preview prompt, down on the raw prompt", '#c98a00'),
                ("Letting Digby think (1,024 tokens)", f"{items[0][3] - items[0][2]:+,.0f} / {items[1][3] - items[1][2]:+,.0f} points", "preview / raw prompt, 13 and 8 paired games", RED)]
        for k, (h, v, s, col) in enumerate(rows):
            a = ease((t - 0.4 - k * 1.3) / 0.6); y = 230 + k * 330
            ax.add_patch(mpatches.FancyBboxPatch((40, y), 1000, 280, boxstyle='round,pad=0,rounding_size=16', fc='white', ec=col, lw=2.6, alpha=a))
            ax.text(70, y + 62, h, fontsize=21, fontweight='bold', va='center', alpha=a); ax.text(70, y + 150, v, fontsize=44, fontweight='bold', color=col, va='center', alpha=a); ax.text(70, y + 228, s, fontsize=14, color=MUTE, va='center', alpha=a)
        ax.text(40, 1250, "In these runs, telling a small model what its moves do beat making it think.", fontsize=17, fontweight='bold', va='center', alpha=ease((t - 4.2) / 0.6))
        emit(fig, 'th_verdict' if f == int(6 * FPS) else None); plt.close(fig)
