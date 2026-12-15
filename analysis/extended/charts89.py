import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, 'g2048lib.py'), encoding='utf-8').read())
import matplotlib.ticker
vals = {m: (avg30[m] if m in bf else avg3[m]) for m in models}
R = RULES; print({k: (round(v['avg']), v['t2048'], v['n']) for k, v in R.items()})
cnt = lambda x: sum(v < x for v in vals.values())
print('models below random/greedy/corner/expectimax:', cnt(R['random']['avg']), cnt(R['greedy']['avg']), cnt(R['corner']['avg']), cnt(R['expectimax']['avg']))
# ---- 8: rules vs models ruler
fig, ax = plt.subplots(figsize=(16, 8.5)); fig.subplots_adjust(left=0.1, right=0.97, top=0.86, bottom=0.12)
rnd.seed(3)
for m in models:
    ax.scatter(vals[m], 1 + rnd.uniform(-.22, .22), s=120, color=COL[hw(m)], alpha=.7, edgecolor='white', lw=.8, zorder=3)
topm = sorted(models, key=lambda m: -vals[m])[:2]
for k, m in enumerate(topm):
    dy = -48 - k * 62
    ax.add_artist(AnnotationBbox(bimg(LAB[m], 0.2), (vals[m], 1.0), xybox=(0, dy), boxcoords='offset points', frameon=False, arrowprops=dict(arrowstyle='-', color='#999', lw=.8)))
    ax.annotate(f"{nm(m)}  {vals[m]:,.0f}", (vals[m], 1.0), xytext=(22, dy), textcoords='offset points', ha='left', va='center', fontsize=11)
rules = [('random', "Random moves", '#888', (0, -22), 'center'), ('greedy', "Greedy: best merge now", '#8a6d3b', (0, 150), 'center'), ('corner', "Corner rule", RED, (40, 42), 'left'), ('expectimax', "Depth-2 expectimax", '#0b6e4f', (0, 40), 'center')]
for key, lab, c, off, ha in rules:
    v = R[key]['avg']; ax.scatter(v, 2.0, s=380, marker='*' if key == 'expectimax' else 'D', color=c, edgecolor=INK, zorder=4)
    extra = f"\n2048 in {R[key]['t2048']} of {R[key]['n']} games" if key == 'expectimax' else ""
    ax.annotate(f"{lab}\n{v:,.0f}{extra}\nbeaten by {26 - cnt(v)} of 26 models", (v, 2.0), xytext=off, textcoords='offset points', ha=ha, va=('top' if key == 'random' else 'bottom'), fontsize=11.5, color=c, fontweight='bold', arrowprops=dict(arrowstyle='-', color=c, lw=1))
ax.set_ylim(-0.1, 3.7); ax.set_xlim(0, 22000); ax.set_yticks([1, 2]); ax.set_yticklabels(['26 language\nmodels', 'Rule-based\nplayers'], fontsize=14); clean(ax, 'x')
ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: f"{x:,.0f}"))
ax.set_xlabel("Average final score per game", fontsize=14)
title(ax, "A small search player beats every model; a one-line corner rule beats most", "Rule players: seeds 101-130 (30 games each). Models: 30 games for the four brute-force models, otherwise 3 games. Blue = GPU, orange = board.", 19)
fig.savefig(os.path.join(OUT, 'g2048_8_rules_vs_models.png'), dpi=110); plt.close(fig)
# ---- 9: Digby 1024
cnts = {m: (sum(g['tile'] >= 1024 for g in G if g['model'] == m), sum(1 for g in G if g['model'] == m)) for m in [DIG, 'qwen4-35b-a3b', 'ternary-bonsai-2.5-27b']}
print(cnts)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(16, 8), gridspec_kw={'width_ratios': [1, 1.25]}); fig.subplots_adjust(left=0.06, right=0.97, top=0.80, bottom=0.14, wspace=0.28)
ms = list(cnts); pct = [100 * cnts[m][0] / cnts[m][1] for m in ms]
a1.bar(range(3), pct, 0.6, color=[COL['api'], COL['gpu'], COL['gpu']])
for i, m in enumerate(ms): a1.text(i, pct[i] + 0.3, f"{cnts[m][0]} of {cnts[m][1]}\n({pct[i]:.1f}%)", ha='center', fontsize=13, fontweight='bold')
a1.set_xticks(range(3)); a1.set_xticklabels(['Digby Dart 1\n(hosted API)', 'Qwen4 35B-A3B\nUD-IQ2_XXS', 'Ternary-Bonsai 27B\nQ2_0'], fontsize=12); a1.set_ylim(0, 14)
a1.set_ylabel("Share of all games that made a 1024 tile (%)", fontsize=12); clean(a1, 'y'); a1.set_title("Share of games that reached 1024", loc='left', fontsize=15, fontweight='bold')
for m, c, lab in ((DIG, COL['api'], 'Digby (13 games)'), ('qwen4-35b-a3b', COL['gpu'], 'Qwen4 (30 games)'), ('ternary-bonsai-2.5-27b', '#6aa5c9', 'Bonsai (30 games)')):
    s = np.sort([g['score'] for g in sel(m, 'preview')]); a2.step(np.r_[s, s[-1]], np.arange(0, len(s) + 1) / len(s), where='post', color=c, lw=3, label=lab)
a2.axvline(CORNER, color=RED, ls='--', lw=1.3); a2.text(CORNER + 150, 0.62, 'corner rule 2,961', color=RED, fontsize=11, rotation=90, va='bottom')
a2.set_xlabel("Final score (preview prompt)", fontsize=12); a2.set_ylabel("Share of games at or below this score", fontsize=12); clean(a2, 'y'); a2.legend(frameon=False, fontsize=12, loc='lower right')
a2.set_title("Score distributions, same prompt", loc='left', fontsize=15, fontweight='bold')
fig.suptitle("Digby Dart 1 reached a 1024 tile more often than any other model", x=0.06, ha='left', fontsize=21, fontweight='bold', y=0.97)
fig.text(0.06, 0.875, "Counts use every game each model played, all prompt modes: Digby 54 games, Qwen4 and Bonsai 35 each. Digby is a hosted API, paid per token. No other model made one.", fontsize=11.5, color='#555')
fig.savefig(os.path.join(OUT, 'g2048_9_digby_1024.png'), dpi=110); plt.close(fig)
