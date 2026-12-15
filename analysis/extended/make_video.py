import os, sys, subprocess, time, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, 'g2048lib.py'), encoding='utf-8').read())
W, H, FPS = 1080, 1350, 30
OUTMP4 = os.path.join(OUT, 'g2048_video.mp4')
TMP = tempfile.gettempdir()
BEST = os.path.join(RUN, 'best_games')
ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', OUTMP4], stdin=subprocess.PIPE)
STILLS = {}
NF = [0]
def newfig():
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100); ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis('off'); return fig, ax
def emit(fig, tag=None):
    fig.canvas.draw(); buf = np.asarray(fig.canvas.buffer_rgba()); assert buf.shape[:2] == (H, W), buf.shape
    ff.stdin.write(buf.tobytes()); NF[0] += 1
    if tag: Image.fromarray(buf).resize((540, 675)).save(os.path.join(TMP, f'v2_{tag}.png'))
def badge_at(ax, lab, x, y, px):
    ax.add_artist(AnnotationBbox(bimg(lab, px / 128), (x, y), frameon=False, box_alignment=(.5, .5)))
def hdr(ax, small, big, sub):
    ax.text(40, 44, small, fontsize=14, color=MUTE, fontweight='bold', va='center')
# ---------------- section 1: best games, final moves
TC = {0: '#cdc1b4', 2: '#eee4da', 4: '#ede0c8', 8: '#f2b179', 16: '#f59563', 32: '#f67c5f', 64: '#f65e3b', 128: '#edcf72', 256: '#edcc61', 512: '#edc850', 1024: '#edc53f', 2048: '#edc22e'}
ARW = {'U': '↑', 'D': '↓', 'L': '←', 'R': '→'}
GAMES = [('qwen4-35b-a3b', 'results_many', 113), ('ternary-bonsai-2.5-27b', 'results', 102), ('spark-x2.6-4b-unc', 'results_many', 122), ('inkling-2-mini', 'results', 103), ('dhir-5b-a1.7b', 'results_many', 107)]
K = 14; BX0, BY0, CELL, GAP = 140, 300, 190, 8
def sec_games():
    for gi, (m, d, seed) in enumerate(GAMES):
        base = os.path.join(BEST, f'{m}_preview_s{seed}')
        L = [json.loads(x) for x in open(base + '.jsonl')]; dn = json.load(open(base + '.done.json')); tot = len(L)
        fig, ax = newfig()
        ax.text(40, 44, f"BEST GAMES  -  THEIR FINAL MOVES, SPED UP   ({gi + 1} of {len(GAMES)})", fontsize=14, color=MUTE, fontweight='bold', va='center')
        badge_at(ax, LAB[m], 78, 132, 84)
        ax.text(140, 118, nm(m), fontsize=33, fontweight='bold', va='center'); ax.text(140, 160, f"{LAB[m]}  -  {QU[m]}", fontsize=15, color=MUTE, va='center')
        ax.text(40, 232, f"Its best game: {dn['score']:,} points, biggest tile {dn['max_tile']}, {dn['moves']} moves", fontsize=17, fontweight='bold', va='center')
        rects = []; txts = []
        for i in range(16):
            r_, c_ = divmod(i, 4); x = BX0 + GAP + c_ * (CELL + GAP); y = BY0 + GAP + r_ * (CELL + GAP)
            ax.add_patch(mpatches.FancyBboxPatch((BX0, BY0), 4 * CELL + 5 * GAP, 4 * CELL + 5 * GAP, boxstyle='round,pad=0,rounding_size=14', fc='#bbada0', ec='none')) if i == 0 else None
            rc = mpatches.FancyBboxPatch((x, y), CELL, CELL, boxstyle='round,pad=0,rounding_size=10', fc=TC[0], ec='none'); ax.add_patch(rc); rects.append(rc)
            txts.append(ax.text(x + CELL / 2, y + CELL / 2 + 3, '', ha='center', va='center', fontsize=40, fontweight='bold'))
        sc = ax.text(540, 1140, '', fontsize=30, fontweight='bold', ha='center', va='center')
        mv = ax.text(140, 1205, '', fontsize=20, va='center', color=MUTE); ar = ax.text(940, 1205, '', fontsize=44, fontweight='bold', ha='right', va='center')
        ov = mpatches.FancyBboxPatch((BX0, BY0), 4 * CELL + 5 * GAP, 4 * CELL + 5 * GAP, boxstyle='round,pad=0,rounding_size=14', fc='#b02a30', ec='none', alpha=0, zorder=8); ax.add_patch(ov)
        go = ax.text(540, BY0 + (4 * CELL + 5 * GAP) / 2, 'NO MOVES LEFT', fontsize=50, fontweight='bold', color='white', ha='center', va='center', alpha=0, zorder=9)
        ax.text(40, 1315, "The model sees the board as text and answers with one letter", fontsize=11, color=MUTE, va='center')
        def show(board, score, move_txt, arrow):
            for i, v in enumerate(board):
                rects[i].set_facecolor(TC.get(v, '#3c3a32')); txts[i].set_text(str(v) if v else '')
                txts[i].set_color('#776e65' if v in (2, 4) else 'white'); txts[i].set_fontsize(46 if v < 100 else 40 if v < 1000 else 34)
            sc.set_text(f"Score {score:,}"); mv.set_text(move_txt); ar.set_text(arrow)
        first = L[-K]
        for f in range(int(0.9 * FPS)):
            show(first['board'], first['score'] - first['pts'], f"Move {first['n']} of {tot}", ''); emit(fig, f'g{gi}a' if f == 5 else None)
        for ln in L[-K:]:
            for f in range(7):
                show(ln['board'], ln['score'] - ln['pts'], f"Move {ln['n']} of {tot}", f"{ARW[ln['move']]} {ln['move']}"); emit(fig)
        for f in range(int(1.9 * FPS)):
            show(dn['final_board'], dn['score'], f"Final position after {tot} moves", '')
            a = ease(f / 9); ov.set_alpha(0.62 * a); go.set_alpha(a); emit(fig, f'g{gi}b' if f == 40 else None)
        plt.close(fig)
# ---------------- section 2: ranking race
v3 = [avg3[m] for m in order]; v30 = [avg30[m] if m in bf else avg3[m] for m in order]; bst = [best3[m] for m in order]; n = len(order)
nbeat = sum(v > CORNER for v in v3)
X0, X1, XMAX = 330, 1040, 13000; scl = (X1 - X0) / XMAX; Y0, Y1 = 232, 1262; pitch = (Y1 - Y0) / n; BH = pitch * 0.66
def sec_race():
    fig, ax = newfig()
    ax.text(40, 62, "26 open models play 2048", fontsize=33, fontweight='bold', va='center'); ax.text(40, 106, "text prompt only, temperature 0, no tools", fontsize=15, color=MUTE, va='center')
    cap = ax.text(40, 162, "", fontsize=19, va='center', fontweight='bold'); cap2 = ax.text(40, 194, "", fontsize=13.5, va='center', color=MUTE)
    rects = []; vals = []; dias = []; ghost = []
    for i, m in enumerate(order):
        y = Y0 + pitch * (i + .5); badge_at(ax, LAB[m], 40, y, 32)
        ax.text(62, y - 7, nm(m), fontsize=11.5, va='center', fontweight='bold'); ax.text(62, y + 10, f"{LAB[m]}  -  {QU[m]}", fontsize=8.5, va='center', color=MUTE)
        r = mpatches.Rectangle((X0, y - BH / 2), 0, BH, color=COL[hw(m)], lw=0); ax.add_patch(r); rects.append(r)
        gh = mpatches.Rectangle((X0, y - BH / 2), v3[i] * scl, BH, fill=False, ec=INK, ls=(0, (3, 3)), lw=1.4, visible=False); ax.add_patch(gh); ghost.append(gh)
        vals.append(ax.text(X0 + 8, y, "", fontsize=10.5, va='center', ha='right', fontweight='bold', color='white'))
        d, = ax.plot([X0 + bst[i] * scl], [y], marker='D', color=INK, ms=0, ls='', zorder=5); dias.append(d)
    lines = []
    for v, c, lab, ha, dx in ((RANDOM, '#777', 'random 1,024', 'right', -5), (CORNER, RED, 'corner rule 2,961', 'left', 5)):
        l = ax.plot([X0 + v * scl] * 2, [Y0 - 6, Y1 + 6], color=c, ls='--', lw=1.6, alpha=0, zorder=4)[0]; tx = ax.text(X0 + v * scl + dx, Y1 + 22, lab, fontsize=10.5, color=c, alpha=0, va='center', ha=ha); lines.append((l, tx))
    ax.text(40, 1322, "Preview prompt, seeds 101-103.   Blue: Tesla M40 GPU    Orange: Radxa Rock 5B, CPU only", fontsize=10.5, color=MUTE, va='center')
    T = 14.5
    for f in range(int(T * FPS)):
        t = f / FPS
        if t < 0.8: c, c2 = "", ""
        elif t < 5.2: c, c2 = "Bar = average final score over 3 games", "Each model shown with its lab and quant"
        elif t < 7.3: c, c2 = "Diamond = best single game of the three", ""
        elif t < 10.5: c, c2 = f"Only {nbeat} of 26 beat a one-line corner rule", "Keep the biggest tile in a corner. No search."
        elif t < 13.6: c, c2 = "Rerun with 30 seeds instead of 3", "Qwen4: 8,144 on three games, 5,317 on thirty"
        else: c, c2 = "Three games are not enough", "Rank order of the top two held, the numbers did not"
        cap.set_text(c); cap2.set_text(c2)
        for i, m in enumerate(order):
            start = 0.8 + (n - 1 - i) * 0.1; dur = 1.1 if i > 2 else 2.0
            p = ease((t - start) / dur); mo = ease((t - 10.6) / 2.2); cur = (v3[i] + (v30[i] - v3[i]) * mo) * p
            rects[i].set_width(cur * scl); vals[i].set_x(X0 + cur * scl - 6); vals[i].set_text(f"{cur:,.0f}" if p > 0.2 else "")
            if 7.5 <= t < 10.6: a = 1 if v3[i] > CORNER else 0.28
            elif 10.6 <= t < 13.6: a = 1 if m in bf else 0.28
            else: a = 1
            k = ease((t - 7.5) / 0.5) if t < 10.6 else (ease((t - 10.6) / 0.4) if t < 13.6 else 1 - ease((t - 13.6) / 0.5))
            al = 1 - (1 - a) * k if t >= 7.5 else 1
            rects[i].set_alpha(al); vals[i].set_alpha(al)
            ghost[i].set_visible(10.6 <= t < 13.6 and m in bf and abs(v30[i] - v3[i]) > 1)
            dias[i].set_markersize(9 * ease((t - (5.3 + (n - 1 - i) * 0.04)) / 0.3)); dias[i].set_alpha(al)
        for l, tx in lines:
            a2 = ease((t - 6.2) / 0.6); l.set_alpha(a2 * 0.9); tx.set_alpha(a2)
        emit(fig, 'race' if f == 330 else None)
    plt.close(fig)
# ---------------- section 3: top 10 / bottom 10
def sec_focus(ids, ranks, big, sub, note, T=6.0):
    fig, ax = newfig(); XA, XB = 540, 1040; sc2 = (XB - XA - 70) / 13000
    ax.text(40, 78, big, fontsize=46, fontweight='bold', va='center'); ax.text(40, 132, sub, fontsize=20, va='center', fontweight='bold', color=INK); ax.text(40, 170, note, fontsize=13, va='center', color=MUTE)
    Ya, Yb = 250, 1275; ph = (Yb - Ya) / len(ids); rr = []; vv = []; dd = []
    for i, m in enumerate(ids):
        y = Ya + ph * (i + .5)
        ax.text(26, y, (f"#{ranks[i]}" if ranks[i] else "rule"), fontsize=(14 if ranks[i] else 10.5), color=MUTE, va='center', ha='left', fontweight='bold'); badge_at(ax, LAB[m], 112, y, 60)
        ax.text(152, y - 13, nm(m), fontsize=15.5, fontweight='bold', va='center'); ax.text(152, y + 14, (f"{LAB[m]}  -  {QU[m]}" if m != 'random' else "no model, rule-based  -  30 games"), fontsize=11.5, color=MUTE, va='center')
        r = mpatches.Rectangle((XA, y - 22), 0, 44, color=('#8a8f98' if m == 'random' else COL[hw(m)]), lw=0); ax.add_patch(r); rr.append(r)
        vv.append(ax.text(XB + 28, y, "", fontsize=16, fontweight='bold', va='center', ha='right'))
        d, = ax.plot([XA + best3[m] * sc2], [y], marker='D', color=INK, ms=0, ls='', zorder=5); dd.append(d)
    ax.text(XA, 218, "bar: 3-game average     diamond: best game", fontsize=11.5, color=MUTE, va='center')
    for f in range(int(T * FPS)):
        t = f / FPS
        for i, m in enumerate(ids):
            p = ease((t - 0.4 - i * 0.18) / 1.0); rr[i].set_width(avg3[m] * sc2 * p); vv[i].set_text(f"{avg3[m] * p:,.0f}" if p > 0.05 else "")
            dd[i].set_markersize(11 * ease((t - 3.0 - i * 0.07) / 0.3))
        emit(fig, 'focus' + ('T' if ranks[0] == 1 else 'B') if f == 150 else None)
    plt.close(fig)
# ---------------- section 4: classic strategies vs models
def sec_rules():
    vals = [(m, avg30[m] if m in bf else avg3[m]) for m in models]; vals.sort(key=lambda x: -x[1]); cnt = lambda x: sum(v < x for _, v in vals)
    R = RULES; fig, ax = newfig(); PX0, PX1, PY0, PYT = 150, 860, 1230, 300; ys = lambda v: PY0 - v * (PY0 - PYT) / 21000
    ax.text(40, 62, "Where do classic strategies land?", fontsize=31, fontweight='bold', va='center'); ax.text(40, 104, "Average score per game, models vs rule-based players", fontsize=15, color=MUTE, va='center')
    cap = ax.text(40, 162, "", fontsize=19, va='center', fontweight='bold'); cap2 = ax.text(40, 194, "", fontsize=13.5, va='center', color=MUTE)
    for gv in (0, 5000, 10000, 15000, 20000):
        ax.plot([PX0 - 12, PX1 + 8], [ys(gv)] * 2, color=GRID, lw=1.2, zorder=0); ax.text(PX0 - 20, ys(gv), f"{gv:,}", ha='right', va='center', fontsize=11, color=MUTE)
    pts = []; xs = np.linspace(PX0 + 14, PX1 - 14, len(vals))
    for i, (m, v) in enumerate(vals):
        d, = ax.plot([xs[i]], [ys(0)], marker='o', ms=12, color=COL[hw(m)], mec='white', mew=1.2, ls='', zorder=4); pts.append((d, v, xs[i]))
    bd = []
    for i, (m, v) in enumerate(vals[:3]):
        ab = AnnotationBbox(bimg(LAB[m], 0.2), (xs[i], ys(v) - 34), frameon=False); ab.set_alpha(0); ax.add_artist(ab); bd.append(ab)
    ax.text(PX0, 1262, "models, best on the left     (top four: 30 games, others: 3 games)", fontsize=11, color=MUTE, va='center')
    spec = [('random', 'Random moves', '#888', 1172, 3.6), ('greedy', 'Greedy rule', '#8a6d3b', 1112, 5.7), ('corner', 'Corner rule', RED, 1052, 7.8), ('expectimax', 'Depth-2 expectimax', '#0b6e4f', ys(R['expectimax']['avg']), 9.8)]
    ln = []; lt = []
    for key, lab, c, ly, ts in spec:
        yy = ys(R[key]['avg']); l, = ax.plot([PX0 - 12, PX1 + 8], [yy] * 2, color=c, lw=2.6, alpha=0, zorder=3); ln.append(l)
        extra = f"\n2048 in {R[key]['t2048']} of {R[key]['n']}" if key == 'expectimax' else f" (beaten by {26 - cnt(R[key]['avg'])})"
        tx = ax.text(PX1 + 24, ly, (f"{lab}\n{R[key]['avg']:,.0f}{extra}" if key == 'expectimax' else f"{lab} {R[key]['avg']:,.0f}\n{extra.strip()}"), fontsize=10.5, color=c, fontweight='bold', va='center', alpha=0); lt.append(tx)
    T = 15.0
    for f in range(int(T * FPS)):
        t = f / FPS
        if t < 3.4: c, c2 = "Each dot is one model's average", "Blue: GPU    Orange: board CPU"
        elif t < 5.5: c, c2 = f"Random moves score {R['random']['avg']:,.0f}", f"{cnt(R['random']['avg']) and 26 - cnt(R['random']['avg'])} of 26 models beat random play"
        elif t < 7.6: c, c2 = f"Greedy rule (best merge now): {R['greedy']['avg']:,.0f}", f"only {26 - cnt(R['greedy']['avg'])} of 26 models beat it"
        elif t < 9.6: c, c2 = f"Corner rule: {R['corner']['avg']:,.0f}", f"only {26 - cnt(R['corner']['avg'])} of 26 models beat a one-line corner rule"
        else: c, c2 = f"Depth-2 expectimax: {R['expectimax']['avg']:,.0f}", f"Made a 2048 tile in {R['expectimax']['t2048']} of 30 games. No model has made one."
        cap.set_text(c); cap2.set_text(c2)
        for i, (d, v, x) in enumerate(pts):
            p = ease((t - 0.3 - i * 0.07) / 1.2); d.set_ydata([ys(v * p)])
        for i, ab in enumerate(bd): ab.set_alpha(ease((t - 2.6) / 0.6))
        for (key, lab, c_, ly, ts), l, tx in zip(spec, ln, lt):
            a = ease((t - ts) / 0.6); l.set_alpha(a * 0.95); tx.set_alpha(a)
        emit(fig, 'rules' if f == 400 else None)
    plt.close(fig)
# ---------------- section 5: Digby
def sec_digby():
    cols = [(DIG, 250), ('qwen4-35b-a3b', 540), ('ternary-bonsai-2.5-27b', 830)]; PY0, PY1 = 1090, 400; ys = lambda v: PY0 - v * (PY0 - PY1) / 17000
    fig, ax = newfig(); rs = rnd.Random(11)
    ax.text(40, 62, "Digby Dart 1 vs the open models", fontsize=31, fontweight='bold', va='center'); ax.text(40, 104, "Every finished game, all prompt modes. Gold = reached a 1024 tile.", fontsize=15, color=MUTE, va='center')
    cap = ax.text(40, 162, "", fontsize=19, va='center', fontweight='bold'); cap2 = ax.text(40, 194, "", fontsize=13.5, va='center', color=MUTE)
    for gv in (0, 5000, 10000, 15000):
        ax.plot([90, 990], [ys(gv)] * 2, color=GRID, lw=1.2, zorder=0); ax.text(80, ys(gv), f"{gv:,}", ha='right', va='center', fontsize=11, color=MUTE)
    dots = []; cts = {}
    allg = []
    for m, cx in cols:
        gs = [g for g in G if g['model'] == m]; cts[m] = (sum(g['tile'] >= 1024 for g in gs), len(gs))
        badge_at(ax, LAB[m], cx, 268, 62); ax.text(cx, 322, nm(m) if m != DIG else 'Digby Dart 1', fontsize=14, fontweight='bold', ha='center', va='center'); ax.text(cx, 345, 'hosted API' if m == DIG else QU[m], fontsize=11, color=MUTE, ha='center', va='center')
        for g in gs: allg.append((rs.random(), g, cx, m))
    allg.sort(key=lambda x: x[0])
    for k, (_, g, cx, m) in enumerate(allg):
        x = cx + rs.uniform(-70, 70); big = g['tile'] >= 1024
        d, = ax.plot([x], [ys(g['score'])], marker='o', ms=0, mfc=GOLD if big else COL[hw(m)], mec=INK if big else 'white', mew=2.2 if big else 0.8, ls='', alpha=1 if big else 0.75, zorder=6 if big else 4); dots.append((d, 1.2 + k * 0.035, 17 if big else 9))
    other = sum(1 for g in G if g['model'] not in (DIG, 'qwen4-35b-a3b', 'ternary-bonsai-2.5-27b')); oth_hit = sum(1 for g in G if g['model'] not in (DIG, 'qwen4-35b-a3b', 'ternary-bonsai-2.5-27b') and g['tile'] >= 1024)
    tt = {}
    for m, cx in cols:
        tt[m] = ax.text(cx, 1150, f"{cts[m][0]} of {cts[m][1]} games\nreached 1024", fontsize=17, fontweight='bold', ha='center', va='center', alpha=0, color=COL['api'] if m == DIG else COL['gpu'])
    ot = ax.text(540, 1232, f"Every other open model: {oth_hit} of {other} games reached 1024", fontsize=15, ha='center', va='center', alpha=0, color=INK)
    ax.text(40, 1320, "Digby is a hosted API, paid per token, and not confirmed open weights. It played more game modes, so counts are shown with totals.", fontsize=10.5, color=MUTE, va='center')
    T = 13.0
    for f in range(int(T * FPS)):
        t = f / FPS
        if t < 5: c, c2 = "Each dot is one finished game", "Score on the vertical axis"
        elif t < 9: c, c2 = "Digby made a 1024 tile most often", f"{cts[DIG][0]} of {cts[DIG][1]} games ({100 * cts[DIG][0] / cts[DIG][1]:.0f}%), Qwen4 {cts['qwen4-35b-a3b'][0]} of {cts['qwen4-35b-a3b'][1]}, Bonsai {cts['ternary-bonsai-2.5-27b'][0]} of {cts['ternary-bonsai-2.5-27b'][1]}"
        else: c, c2 = "Still no 2048 from any model", "The best open game: Qwen4 at 16,856 points, tile 1024"
        cap.set_text(c); cap2.set_text(c2)
        for d, t0, ms_ in dots: d.set_markersize(ms_ * ease((t - t0) / 0.3))
        for m, cx in cols: tt[m].set_alpha(ease((t - 5.4) / 0.6))
        ot.set_alpha(ease((t - 6.6) / 0.6))
        emit(fig, 'digby' if f == 330 else None)
    plt.close(fig)
exec(open(os.path.join(HERE, 'video_sections.py'), encoding='utf-8').read())
t0 = time.time()
sec_games(); print('games', NF[0], round(time.time() - t0)); sec_race(); print('race', NF[0]); 
avg3['random'] = RULES['random']['avg']; best3['random'] = RULES['random']['best']; NAME['random'] = 'Random agent'; LAB['random'] = 'random'; QU['random'] = '30 games'
_im = Image.new('RGBA', (512, 512), (0, 0, 0, 0)); _d = ImageDraw.Draw(_im); _d.ellipse((0, 0, 511, 511), fill='#8a8f98'); _f = ImageFont.truetype(_FB, 190)
for _k, _t in enumerate(('RND',)):
    _b = _d.textbbox((0, 0), _t, font=_f); _d.text(((512 - (_b[2] - _b[0])) / 2 - _b[0], (512 - (_b[3] - _b[1])) / 2 - _b[1]), _t, font=_f, fill='white')
BADGE['random'] = _im.resize((128, 128), Image.LANCZOS)
topids = order[:10]; botids = order[-10:]
mt = st.mean(avg3[m] for m in topids); mb = st.mean(avg3[m] for m in botids); print('top10 mean', mt, 'bottom10 mean', mb)
sec_focus(topids, list(range(1, 11)), "TOP 10", f"Group average {mt:,.0f} points", "3-game averages, preview prompt")
_bot = sorted(botids + ['random'], key=lambda m: -avg3[m]); _rk = []; _c = 17
for _m in _bot:
    if _m == 'random': _rk.append(None)
    else: _rk.append(_c); _c += 1
print('bottom order', _bot)
sec_focus(_bot, _rk, "BOTTOM 10", f"Model average {mb:,.0f} points", "3-game averages, preview prompt. Random agent: 30 games")
print('focus', NF[0]); sec_rules(); print('rules', NF[0]); sec_pr(); print('pr', NF[0]); sec_think(); print('think', NF[0]); sec_digby(); print('digby', NF[0], round(time.time() - t0))
ff.stdin.close(); ff.wait(); print('size', os.path.getsize(OUTMP4), 'dur s', NF[0] / FPS)
