"""Compare rule-based proxy flags with analyst labels on the validation sample (data/validation_sample.json, drawn by validation_sample.py).
Labels were assigned by the analyst (the AI assistant that built this system) from the visible text only (tagline, built-with tags, first ~1100 characters of
the description). They are NOT independent human annotations and the text was truncated, so recall of description-based features is understated.
Label string order: agentic_impl, persistent_memory, human_in_loop, real_api, multimodal, specific_problem, scope_narrow, has_numeric_claims."""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import DATA
from common_analysis import RES
F = ["agentic_impl", "persistent_memory", "human_in_loop", "real_api", "multimodal", "specific_problem", "scope_narrow", "has_numeric_claims"]
LAB = """10010110 11010110 10110111 11011000 10010010 11011010 10010001 10011110 10010110 10100010
10011000 11011000 11010000 10010110 10110110 00001001 10010111 11011110 00001110 10010010
10110110 00010010 10100110 00010111 00010010 00010010 11010110 00011110 00000000 10011110
11010110 10010110 00011110 00000010 00010110 00000110 11010110 10010111 00010011 10110110""".split()
S = json.load(open(f"{DATA}/validation_sample.json"))
# the sample file is ordered: winners first then non-winners; the labels above follow the printed order of validation_sample.py (seeded, identical order)
assert len(LAB) == len(S) == 40
rows = []
def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)); return (c - h) / d, (c + h) / d
for j, f in enumerate(F):
    y = np.array([int(l[j]) for l in LAB]); p = np.array([s["predicted"][f] for s in S])
    tp, fp, fn, tn = int(((p == 1) & (y == 1)).sum()), int(((p == 1) & (y == 0)).sum()), int(((p == 0) & (y == 1)).sum()), int(((p == 0) & (y == 0)).sum())
    n = len(y); po = (tp + tn) / n; pe = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / n ** 2; kappa = (po - pe) / (1 - pe) if pe < 1 else np.nan
    lo, hi = wilson(tp + tn, n)
    rows.append(dict(feature=f, n=n, labelled_pos=int(y.sum()), predicted_pos=int(p.sum()), TP=tp, FP=fp, FN=fn, TN=tn, precision=tp / (tp + fp) if tp + fp else np.nan, recall=tp / (tp + fn) if tp + fn else np.nan,
                     accuracy=po, acc_lo=lo, acc_hi=hi, kappa=kappa))
R = pd.DataFrame(rows); R.to_csv(f"{RES}/validation.csv", index=False); pd.set_option("display.width", 220); print(R.round(2).to_string())
