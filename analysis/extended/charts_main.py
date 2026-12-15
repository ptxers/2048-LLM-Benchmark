import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, 'g2048lib.py'), encoding='utf-8').read())
def rowlabels(ax, ids, names=None, xb=-0.010, xt=-0.058, zoom=0.26, fs=13):
    yt = ax.get_yaxis_transform(); ax.set_yticks([])
    for i, m in enumerate(ids):
        ax.add_artist(AnnotationBbox(bimg(LAB[m], zoom), (xb, i), xycoords=yt, frameon=False, box_alignment=(1, .5), annotation_clip=False))
        ax.text(xt, i - 0.14, (names or {}).get(m, nm(m)), transform=yt, ha='right', va='center', fontsize=fs)
        ax.text(xt, i + 0.26, f"{LAB[m]}  -  {QU[m]}", transform=yt, ha='right', va='center', fontsize=fs - 3.5, color=MUTE)
def xlabels(ax, ids, zoom=0.34):
    xs = list(range(len(ids))); xt = ax.get_xaxis_transform()
    ax.set_xticks(xs); ax.set_xticklabels([f"{nm(m)}\n{QU[m]}" for m in ids], fontsize=13); ax.tick_params(axis='x', length=0, pad=52)
    for x, m in zip(xs, ids):
        ax.add_artist(AnnotationBbox(bimg(LAB[m], zoom), (x, 0), xycoords=xt, xybox=(0, -8), boxcoords='offset points', frameon=False, box_alignment=(.5, 1), annotation_clip=False))
# 1
fig, ax = plt.subplots(figsize=(16, 15)); fig.subplots_adjust(left=0.27, right=0.97, top=0.93, bottom=0.06)
for i, m in enumerate(order):
    ax.barh(i, avg3[m], 0.7, color=COL[hw(m)]); ax.plot(best3[m], i, marker='D', color=INK, ms=7, ls='')
    ax.text(avg3[m] - 90, i, f"{avg3[m]:,.0f}", va='center', ha='right', fontsize=12, color='white', fontweight='bold')
ax.set_ylim(len(order) + 0.3, -0.6); rowlabels(ax, order)
ax.axvline(RANDOM, color="#777", ls='--', lw=1.5); ax.axvline(CORNER, color=RED, ls='--', lw=1.5)
ax.text(RANDOM + 60, len(order) - 0.05, 'random 1,024', color="#555", fontsize=12, va='center'); ax.text(CORNER + 60, len(order) - 2.0, 'simple corner rule 2,961', color=RED, fontsize=12, va='bottom')
ax.set_xlim(0, 13500); ax.set_xlabel("Average final score over 3 games (bar)  and  best of those 3 games (diamond)", fontsize=13); clean(ax)
title(ax, "26 open models play 2048 from a text prompt", "Preview prompt, seeds 101-103, temperature 0, one-letter answers. Labels: model lab - quant.")
ax.legend(handles=[Patch(color=COL['gpu'], label='PC GPU (Tesla M40 / GTX 1080 Ti)'), Patch(color=COL['board'], label='Radxa Rock 5B, CPU only'), Line2D([], [], marker='D', color=INK, ls='', label='best single game')], loc='lower right', frameon=False, fontsize=13, bbox_to_anchor=(1, 0.03))
fig.savefig(os.path.join(OUT, 'g2048_1_leaderboard.png'), dpi=110); plt.close(fig)
# 2
rnd.seed(7); shade = ['#a9c3d6', '#6f9bbd', '#17405c']
fig, ax = plt.subplots(figsize=(16, 9.5)); fig.subplots_adjust(left=0.07, right=0.97, top=0.86, bottom=0.2)
for i, m in enumerate(bf):
    v = sel(m, 'preview'); s = [g['score'] for g in v]
    ax.scatter([i + rnd.uniform(-.22, .22) for _ in s], s, s=70, color=COL[hw(m)], alpha=.55, edgecolor='white', lw=.6, zorder=3)
    mu = st.mean(s); ax.hlines(mu, i - .34, i + .34, color=INK, lw=3, zorder=4); ax.text(i + .38, mu, f"avg {mu:,.0f}", va='center', fontsize=14, fontweight='bold')
    b = max(v, key=lambda g: g['score']); ax.annotate(f"best {b['score']:,} (tile {b['tile']})", (i, b['score']), xytext=(0, 14), textcoords='offset points', ha='center', fontsize=12, color="#444")
    ax.text(i, -1900, f"{len(s)} games", ha='center', fontsize=12, color="#555")
for v, lab, c in ((EXPECTI, 'depth-2 expectimax search: 19,782', RED), (CORNER, 'corner rule: 2,961', "#555"), (RANDOM, 'random: 1,024', "#888")):
    ax.axhline(v, color=c, ls='--', lw=1.4); ax.text(3.55, v + 250, lab, color=c, fontsize=12, ha='right')
ax.set_ylim(-2400, 21500); ax.set_xlim(-.6, 3.6); ax.set_ylabel("Final score of each game", fontsize=14); clean(ax, 'y'); xlabels(ax, bf)
title(ax, "Three games can lie: Qwen4 averaged 8,144 on 3 seeds, 5,317 on 30", "Every dot is one game. Same preview prompt, no reasoning, 30 seeds each.")
fig.savefig(os.path.join(OUT, 'g2048_2_brute_force.png'), dpi=110); plt.close(fig)
# 3
fig, ax = plt.subplots(figsize=(16, 9.5)); fig.subplots_adjust(left=0.07, right=0.97, top=0.86, bottom=0.2)
for i, m in enumerate(bf):
    v = sel(m, 'preview')
    for k, t in enumerate((256, 512, 1024)):
        p = 100 * sum(g['tile'] >= t for g in v) / len(v); x = i + (k - 1) * 0.27
        ax.bar(x, p, 0.25, color=shade[k]); ax.text(x, p + 1.5, f"{p:.0f}%", ha='center', fontsize=12)
ax.set_ylim(0, 105); ax.set_xlim(-.6, 3.6); ax.set_ylabel("Share of games", fontsize=14); clean(ax, 'y'); xlabels(ax, bf)
ax.legend(handles=[Patch(color=c, label=f"made a {t}") for c, t in zip(shade, (256, 512, 1024))], frameon=False, fontsize=13, loc='upper right')
n1024_all = sum(g['tile'] >= 1024 for g in GM)
title(ax, "A 1024 tile is rare, and nobody has made a 2048", f"Share of preview games reaching each tile. Best in {len(GM)} open-model games: 1024, reached {n1024_all} times.")
fig.savefig(os.path.join(OUT, 'g2048_3_tiles.png'), dpi=110); plt.close(fig)
# 4
top = sorted(GM, key=lambda g: -g['score'])[:10]; ids = [g['model'] for g in top]; n1024 = sum(g['tile'] >= 1024 for g in top)
fig, ax = plt.subplots(figsize=(16, 9.5)); fig.subplots_adjust(left=0.31, right=0.97, top=0.88, bottom=0.09)
for i, g in enumerate(top):
    ax.barh(i, g['score'], 0.7, color=COL[hw(g['model'])]); ax.text(g['score'] + 200, i, f"{g['score']:,}   (tile {g['tile']}, {g['moves']} moves)", va='center', fontsize=13)
ax.set_ylim(9.6, -0.6); ax.set_xlim(0, 27000); clean(ax)
rowlabels(ax, ids, names={m: f"{nm(m)} - seed {g['seed']}" for m, g in zip(ids, top)}, fs=13)
ax.axvline(EXPECTI, color=RED, ls='--', lw=1.5); ax.text(EXPECTI + 250, 9.4, 'expectimax\naverage\n19,782', color=RED, ha='left', va='bottom', fontsize=12)
ax.set_xlabel("Final score", fontsize=14)
title(ax, f"The ten best open-model games: {n1024} reached 1024, none near 2048", f"Out of {len(GM)} finished games across {len(models)} open models. All preview prompt, no reasoning.", 20)
fig.savefig(os.path.join(OUT, 'g2048_4_top_games.png'), dpi=110); plt.close(fig)
# 6
def a3(m, tr):
    v = sel(m, tr, 103); return st.mean(g['score'] for g in v) if len(v) >= 3 else None
rows = [(m, a3(m, 'preview'), a3(m, 'raw')) for m in models]; rows = [r for r in rows if r[1] is not None and r[2] is not None]
rows.sort(key=lambda r: -(r[1] - r[2])); nn = len(rows); win = sum(r[1] > r[2] for r in rows)
fig, ax = plt.subplots(figsize=(16, 15)); fig.subplots_adjust(left=0.27, right=0.97, top=0.93, bottom=0.06)
for i, (m, p, r) in enumerate(rows):
    ax.plot([r, p], [i, i], color='#b9b5aa', lw=2.5, zorder=1); ax.scatter([r], [i], s=90, color='#c9c4b8', edgecolor=INK, zorder=3); ax.scatter([p], [i], s=110, color=COL[hw(m)], edgecolor=INK, zorder=4)
ax.set_ylim(nn - 0.4, -0.6); rowlabels(ax, [r[0] for r in rows]); clean(ax); ax.set_xlabel("Average final score over 3 games", fontsize=13)
ax.legend(handles=[Line2D([], [], marker='o', color='w', markerfacecolor='#c9c4b8', markeredgecolor=INK, ms=10, label='raw prompt (board + legal letters)'), Line2D([], [], marker='o', color='w', markerfacecolor=COL['gpu'], markeredgecolor=INK, ms=11, label='preview prompt (board + each move outcome); orange = board CPU')], loc='lower right', frameon=False, fontsize=13)
title(ax, f"Showing the outcome of each move helps {win} of {nn} models", "Same seeds 101-103, temperature 0. Sorted by the size of the gain from the preview prompt.")
fig.savefig(os.path.join(OUT, 'g2048_6_preview_vs_raw.png'), dpi=110); plt.close(fig)
print('charts done', win, nn, n1024_all)
