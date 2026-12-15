import csv, json, os, statistics as st, random as rnd, hashlib, collections
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
from matplotlib.offsetbox import OffsetImage, AnnotationBbox
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))              # repository root (HERE is set by the script that loads this file)
RUN = os.path.join(ROOT, 'results', '2026-12_extended')
OUT = os.environ.get('G2048_OUT', os.path.join(RUN, 'charts'))
os.makedirs(OUT, exist_ok=True)
G = [dict(model=r['model_id'], track=r['track'], seed=int(r['seed']), score=int(r['score']), tile=int(r['max_tile']), moves=int(r['moves']), src=r['source_folder']) for r in csv.DictReader(open(os.path.join(RUN, 'games.csv'), encoding='utf-8'))]
mj = [m for f in ('rock5b', 'windows-gpu') for m in json.load(open(os.path.join(ROOT, 'manifests', f + '.json')))['models']]
NAME = {m['id']: m['name'] for m in mj}
NAME.update({'nanbeige4.3-3b': 'Nanbeige4.3 3B', 'lfm3-1.7b': 'LFM3 1.7B', 'digby-dart-1': 'Digby Dart 1', 'qwen4-35b-a3b': 'Qwen4 35B-A3B',
             'nemotron-cascade-14b': 'Nemotron Cascade 14B (i1)'})
LAB = {'qwen4-35b-a3b': 'Qwen', 'ternary-bonsai-2.5-27b': 'prism-ml', 'spark-x2.6-4b-unc': 'electroglyph', 'dhir-5b-a1.7b': 'zenteiq-ai', 'ah-mechanic-4b': 'ahtx', 'cellgemma-e4b': 'google', 'dory-4b': 'nvidia', 'huginn-0125': 'tomg-group-umd', 'inkling-2-mini': 'thinkingmachines', 'loopie-6b': 'zitian-gao', 'lumi-4b': 'ceia-research', 'matilda-platypus-5b': 'Maincode', 'muse-glimmer-30b': 'meta-models', 'nemotron-bolt-e4b': 'nvidia', 'nemotron-cascade-14b': 'nvidia', 'spark-x2.6-4b': 'XHToken', 'dr-tulu2-4b': 'allenai', 'heretic-dsv4-4b': 'mradermacher', 'lfm2.5-2.6b': 'LiquidAI', 'lfm3-1.7b': 'LiquidAI', 'nanbeige4.3-3b': 'Nanbeige', 'phi4-mini': 'microsoft', 'qwen3-4b-2507': 'Qwen', 'qwen3.5-2b': 'Qwen', 'qwen3.5-4b': 'Qwen', 'r1-1.5b': 'deepseek-ai', 'digby-dart-1': 'CQL'}
NF4 = 'NF4 (bnb)'
QU = {'qwen4-35b-a3b': 'UD-IQ2_XXS', 'ternary-bonsai-2.5-27b': 'Q2_0', 'spark-x2.6-4b-unc': 'Q4_K_M', 'dhir-5b-a1.7b': 'Q4_K_M', 'ah-mechanic-4b': 'Q4_K_M', 'cellgemma-e4b': 'Q6_K', 'dory-4b': 'Q5_K_M', 'huginn-0125': NF4, 'inkling-2-mini': 'UD-IQ2_XXS', 'loopie-6b': NF4, 'lumi-4b': 'Q4_K_M', 'matilda-platypus-5b': NF4, 'muse-glimmer-30b': 'UD-IQ2_XXS', 'nemotron-bolt-e4b': 'Q4_K_XL', 'nemotron-cascade-14b': 'i1-Q4_K_M', 'spark-x2.6-4b': 'Q4_K_M', 'dr-tulu2-4b': 'Q4_K_M', 'heretic-dsv4-4b': 'Q4_K_M', 'lfm2.5-2.6b': 'Q4_K_M', 'lfm3-1.7b': 'Q4_K_M', 'nanbeige4.3-3b': 'Q4_K_M', 'phi4-mini': 'Q4_K_M', 'qwen3-4b-2507': 'Q4_K_M', 'qwen3.5-2b': 'Q4_K_M', 'qwen3.5-4b': 'Q4_K_M', 'r1-1.5b': 'Q4_K_M', 'digby-dart-1': 'hosted API'}
BOARD = {'qwen3.5-2b', 'qwen3.5-4b', 'qwen3-4b-2507', 'heretic-dsv4-4b', 'dr-tulu2-4b', 'lfm2.5-2.6b', 'phi4-mini', 'r1-1.5b', 'nanbeige4.3-3b', 'lfm3-1.7b'}
DIG = 'digby-dart-1'
hw = lambda m: 'api' if m == DIG else ('board' if m in BOARD else 'gpu')
COL = {'gpu': '#2a6f97', 'board': '#d98324', 'api': '#7a4fa3'}
BG = "#fbfaf7"; INK = "#1f2328"; GRID = "#e4e1d9"; RED = "#b02a30"; MUTE = "#6b6f76"; GOLD = "#e0a800"
RANDOM, CORNER, EXPECTI = 1024, 2961, 19782
plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK, "axes.edgecolor": "#b9b5aa", "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG})
GM = [g for g in G if g['model'] != DIG]
models = sorted({g['model'] for g in GM})
AVDIR = os.path.join(HERE, 'avatars')
PAL = ['#3b6ea5', '#c0504d', '#6a9a3c', '#8c5fb0', '#d2882a', '#2c9a9a', '#b5527a', '#5b6b7a']
_FB = os.path.join(matplotlib.get_data_path(), 'fonts', 'ttf', 'DejaVuSans-Bold.ttf')      # ships with matplotlib


def badge(lab, px=128):
    S = px * 4; im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    p = next((os.path.join(AVDIR, lab + e) for e in ('.png', '.jpg', '.webp') if os.path.exists(os.path.join(AVDIR, lab + e))), None)
    if p:
        a = Image.open(p).convert('RGBA').resize((S, S), Image.LANCZOS); mask = Image.new('L', (S, S), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, S - 1, S - 1), fill=255); im.paste(a, (0, 0), mask)
    else:
        c = PAL[int(hashlib.md5(lab.encode()).hexdigest(), 16) % len(PAL)]; d.ellipse((0, 0, S - 1, S - 1), fill=c)
        t = lab[:2].capitalize(); f = ImageFont.truetype(_FB, int(S * 0.42)); b = d.textbbox((0, 0), t, font=f)
        d.text(((S - (b[2] - b[0])) / 2 - b[0], (S - (b[3] - b[1])) / 2 - b[1]), t, font=f, fill='white')
    return im.resize((px, px), Image.LANCZOS)


BADGE = {}
def getbadge(lab):
    if lab not in BADGE: BADGE[lab] = badge(lab)
    return BADGE[lab]
def bimg(lab, zoom):
    return OffsetImage(np.asarray(getbadge(lab)), zoom=zoom)

sel = lambda m, tr, ms=999: [g for g in G if g['model'] == m and g['track'] == tr and g['seed'] <= ms]
nm = lambda m: NAME.get(m, m)
avg3 = {m: st.mean(g['score'] for g in sel(m, 'preview', 103)) for m in models}
best3 = {m: max(g['score'] for g in sel(m, 'preview', 103)) for m in models}
order = sorted(models, key=lambda m: -avg3[m])
bf = ['qwen4-35b-a3b', 'ternary-bonsai-2.5-27b', 'spark-x2.6-4b-unc', 'dhir-5b-a1.7b']
avg30 = {m: st.mean(g['score'] for g in sel(m, 'preview')) for m in bf}
# rule based players, seeds 101-130
_b = collections.defaultdict(list)
_bl = json.load(open(os.path.join(ROOT, 'reference', 'baselines.json')))
for r in (_bl['games'] if isinstance(_bl, dict) else _bl): _b[r['model']].append(r)
RULES = {k: dict(avg=st.mean(x['score'] for x in v), n=len(v), t2048=sum(x['max_tile'] >= 2048 for x in v), best=max(x['score'] for x in v)) for k, v in _b.items()}
ease = lambda x: 1 - (1 - min(max(x, 0), 1)) ** 3


def clean(ax, grid='x'):
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    (ax.xaxis if grid == 'x' else ax.yaxis).grid(True, color=GRID); ax.set_axisbelow(True)


def title(ax, t, sub, size=22):
    ax.set_title(t, loc='left', fontsize=size, fontweight='bold', pad=34)
    ax.text(0, 1.012, sub, transform=ax.transAxes, fontsize=12.5, color="#555")
