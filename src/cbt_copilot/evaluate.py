"""Metrics, bootstrap CIs, figures and the results-contract writers (metrics_summary.csv, RESULTS.md)."""
from __future__ import annotations

import json
import textwrap

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score

from . import config
from .data import DISTORTION_LABELS, LABELS, NO_DISTORTION
from .io import all_prediction_files, load_predictions, parse_pred_filename
from .methods import BONUS_METHODS, METHODS
from .parsing import Prediction

# ----------------------------------------------------------------------------- reference numbers (papers)
REF = {
    "sf_svm_detection_f1": 0.79,          # Shreevastava & Foltz 2021, S-BERT + SVM
    "sf_best_type_wf1": 0.30,             # "no model above 0.30 weighted F1"
    "dot_gpt4_detection_f1": 0.8304,      # Chen et al. 2023 (GPT-4)
    "dot_gpt4_dot_type_wf1": 0.3464,      # GPT-4 + DoT
    "dot_chatgpt_dot_detection_f1": 0.8119,
    "human_agreement_binary": 0.61,       # joint probability of agreement (context, not an F1 ceiling)
    "human_agreement_type": 0.337,
}

BASELINE_NAMES = {"sbert_svm": "B1 S-BERT + SVM", "last_layer_probe": "B2 last-layer probe ★",
                  "clinicalbert_probe": "B3 ClinicalBERT embedding ★ (lecture recipe)"}
LOCAL_BASELINES = tuple(BASELINE_NAMES)   # non-LLM rows, stored with provider "local"
ALL_NAMES = {**METHODS, **BASELINE_NAMES}
ALL_NAMES = {k: v.replace("⭐", "★") for k, v in ALL_NAMES.items()}
ORDER = ["sbert_svm", "last_layer_probe", "clinicalbert_probe", "zero_shot", "one_shot_random", "one_shot_knn", "few_shot_random", "few_shot_knn", "zero_shot_cot",
         "few_shot_cot_knn", "self_consistency", "tree_of_thought", "dot", "dot_s1", "dot_s1s2", "probe_guided_tot"]
SHORT = {"sbert_svm": "B1", "last_layer_probe": "B2★", "clinicalbert_probe": "B3★", "zero_shot": "M0", "one_shot_random": "M1a",
         "one_shot_knn": "M2a", "few_shot_random": "M1", "few_shot_knn": "M2",
         "zero_shot_cot": "M3", "few_shot_cot_knn": "M4★", "self_consistency": "M5", "tree_of_thought": "M6",
         "dot": "M7", "dot_s1": "M7a", "dot_s1s2": "M7b", "probe_guided_tot": "M8★"}


def family(method: str) -> str:
    if method in BONUS_METHODS:
        return "Bonus ★ (reasoning + ICL / last layer)"
    if method in ("sbert_svm",):
        return "Non-LLM baseline"
    if method in ("zero_shot", "one_shot_random", "one_shot_knn", "few_shot_random", "few_shot_knn"):
        return "In-context learning"
    return "Reasoning"


DET_METRICS = ["f1", "precision", "recall", "accuracy"]
CLS_METRICS = ["weighted_f1", "macro_f1", "accuracy", "top2_accuracy", "weighted_f1_distorted_only"]


# ----------------------------------------------------------------------------- frames & metrics
def to_frame(preds: list[Prediction], gold: pd.DataFrame) -> pd.DataFrame:
    g = gold.set_index("id")
    rows = []
    for p in preds:
        if p.id not in g.index:
            continue
        gl = g.loc[p.id, "label"]
        u = p.usage or {}
        rows.append({
            "id": p.id, "gold_label": gl, "gold_distorted": gl != NO_DISTORTION,
            "pred_distorted": bool(p.distorted), "pred_primary": p.primary, "top2_hit": gl in p.top2,
            "parse_ok": bool(p.parse_ok), "calls": u.get("calls", 0), "in_tokens": u.get("in_tokens", 0),
            "out_tokens": u.get("out_tokens", 0), "latency_s": u.get("latency_s", 0.0),
        })
    return pd.DataFrame(rows)


_CODE = {l: i for i, l in enumerate(LABELS)}
_ND = _CODE[NO_DISTORTION]
_K = len(LABELS) + 1  # + UNPARSED / unknown


def _arrays(df: pd.DataFrame) -> dict:
    return {
        "yd": df["gold_distorted"].to_numpy(bool), "pd": df["pred_distorted"].to_numpy(bool),
        "yc": df["gold_label"].map(lambda l: _CODE.get(l, _K - 1)).to_numpy(int),
        "pc": df["pred_primary"].map(lambda l: _CODE.get(l, _K - 1)).to_numpy(int),
        "top2": df["top2_hit"].to_numpy(bool),
    }


def _det_np(a: dict) -> dict:
    y, p = a["yd"], a["pd"]
    tp = np.sum(y & p); fp = np.sum(~y & p); fn = np.sum(y & ~p)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * tp / (2 * tp + fp + fn) if tp else 0.0
    return {"f1": float(f1), "precision": float(prec), "recall": float(rec), "accuracy": float(np.mean(y == p))}


def _f1_per_class(y, p):
    cm = np.bincount(y * _K + p, minlength=_K * _K).reshape(_K, _K)
    tp = np.diag(cm).astype(float)
    support = cm.sum(1).astype(float)
    predicted = cm.sum(0).astype(float)
    denom = support + predicted
    f1 = np.divide(2 * tp, denom, out=np.zeros_like(tp), where=denom > 0)
    return f1[:len(LABELS)], support[:len(LABELS)]


def _cls_np(a: dict) -> dict:
    y, p, d = a["yc"], a["pc"], a["yd"]
    f1, sup = _f1_per_class(y, p)
    wf1 = float((f1 * sup).sum() / sup.sum()) if sup.sum() else 0.0
    f1d, supd = _f1_per_class(y[d], p[d])
    mask = np.arange(len(LABELS)) != _ND
    wf1d = float((f1d[mask] * supd[mask]).sum() / supd[mask].sum()) if supd[mask].sum() else 0.0
    return {"weighted_f1": wf1, "macro_f1": float(f1.mean()), "accuracy": float(np.mean(y == p)),
            "top2_accuracy": float(np.mean(a["top2"])), "weighted_f1_distorted_only": wf1d}


def _det(df: pd.DataFrame) -> dict:
    return _det_np(_arrays(df))


def _cls(df: pd.DataFrame) -> dict:
    return _cls_np(_arrays(df))


TASK_FN = {"detection": _det_np, "classification": _cls_np}


def bootstrap(df: pd.DataFrame, task: str, n: int = config.BOOTSTRAP_N, seed: int = config.SEED) -> dict:
    """Point estimate + 95% percentile CI for every metric of a task."""
    fn = TASK_FN[task]
    a = _arrays(df)
    point = fn(a)
    rng = np.random.default_rng(seed)
    samples = {k: [] for k in point}
    for _ in range(n):
        idx = rng.integers(0, len(df), len(df))
        for k, v in fn({kk: vv[idx] for kk, vv in a.items()}).items():
            samples[k].append(v)
    return {k: (point[k], float(np.percentile(samples[k], 2.5)), float(np.percentile(samples[k], 97.5))) for k in point}


def cost_stats(df: pd.DataFrame, provider: str, model: str) -> dict:
    pin, pout = config.price_for(provider, model)
    ain, aout = df["in_tokens"].mean(), df["out_tokens"].mean()
    return {"parse_fail_rate": 1 - df["parse_ok"].mean(), "avg_calls": df["calls"].mean(),
            "avg_in_tokens": ain, "avg_out_tokens": aout, "avg_latency_s": df["latency_s"].mean(),
            "est_cost_usd_per_100": 100 * (ain * pin + aout * pout) / 1e6}


def summarize(preds, gold, provider, model, method) -> list[dict]:
    df = to_frame(preds, gold)
    cs = cost_stats(df, provider, model)
    rows = []
    for task in ("detection", "classification"):
        for metric, (v, lo, hi) in bootstrap(df, task).items():
            rows.append({"provider": provider, "model": model, "method": method, "task": task, "metric": metric,
                         "value": v, "ci_low": lo, "ci_high": hi, "n": len(df), **cs})
    return rows


def load_all_predictions() -> dict[tuple[str, str, str], list[Prediction]]:
    out = {}
    for path in all_prediction_files():
        prov, _model_safe, method = parse_pred_filename(path)
        preds = load_predictions(path)
        if preds:
            out[(prov, preds[0].model, method)] = preds
    return out


def build_summary(gold: pd.DataFrame, preds_by_key=None, write: bool = True) -> pd.DataFrame:
    preds_by_key = preds_by_key or load_all_predictions()
    rows = []
    for (prov, model, method), preds in preds_by_key.items():
        rows += summarize(preds, gold, prov, model, method)
    df = pd.DataFrame(rows)
    if len(df):
        zs = df[(df.method == "zero_shot")].groupby(["provider", "model"])[["avg_in_tokens", "avg_out_tokens"]].first()
        mult = []
        for _, r in df.iterrows():
            key = (r.provider, r.model)
            if key in zs.index:
                base = zs.loc[key].sum()
                mult.append((r.avg_in_tokens + r.avg_out_tokens) / base if base else np.nan)
            else:
                mult.append(np.nan)
        df["token_multiplier_vs_zero_shot"] = mult
        df["method_name"] = df["method"].map(lambda m: ALL_NAMES.get(m, m))
        df["family"] = df["method"].map(family)
        df["bonus"] = df["method"].isin(BONUS_METHODS)
    if write:
        df.to_csv(config.RESULTS / "metrics_summary.csv", index=False)
    return df


def pivot(summary: pd.DataFrame, provider: str, model: str, metrics=(("detection", "f1"), ("classification", "weighted_f1"))) -> pd.DataFrame:
    """Readable table: one row per method for a model (+ local baselines)."""
    sub = summary[((summary.provider == provider) & (summary.model == model)) | (summary.provider == "local")]
    out = []
    for method in [m for m in ORDER if m in set(sub.method)]:
        s = sub[sub.method == method]
        row = {"method": ALL_NAMES.get(method, method), "n": int(s.n.iloc[0])}
        for task, metric in metrics:
            r = s[(s.task == task) & (s.metric == metric)].iloc[0]
            row[f"{task}:{metric}"] = f"{r.value:.3f} [{r.ci_low:.2f}, {r.ci_high:.2f}]"
        r0 = s.iloc[0]
        row.update({"parse_fail": f"{r0.parse_fail_rate:.1%}", "calls/item": round(r0.avg_calls, 1),
                    "tokens/item": int(r0.avg_in_tokens + r0.avg_out_tokens), "latency_s/item": round(r0.avg_latency_s, 1),
                    "x tokens vs M0": round(r0.token_multiplier_vs_zero_shot, 1) if pd.notna(r0.token_multiplier_vs_zero_shot) else None})
        out.append(row)
    return pd.DataFrame(out)


def per_class_f1(preds, gold) -> pd.Series:
    df = to_frame(preds, gold)
    vals = f1_score(df.gold_label.to_numpy(dtype=object), df.pred_primary.to_numpy(dtype=object), labels=LABELS,
                    average=None, zero_division=0)
    return pd.Series(vals, index=LABELS)


def disagreement(preds_by_method: dict[str, list[Prediction]], gold: pd.DataFrame, k: int = 5) -> pd.DataFrame:
    """Items where methods disagree most (entropy of primary labels across methods)."""
    tab = {}
    for m, preds in preds_by_method.items():
        tab[m] = {p.id: p.primary for p in preds}
    df = pd.DataFrame(tab).dropna()
    from collections import Counter

    def ent(row):
        c = np.array(list(Counter(row).values()), float)
        p = c / c.sum()
        return float(-(p * np.log2(p)).sum())

    df["entropy"] = df.apply(ent, axis=1)
    df["n_correct"] = [sum(v == gold.set_index("id").loc[i, "label"] for v in df.loc[i, list(tab)]) for i in df.index]
    df = df.join(gold.set_index("id")[["label", "text"]])
    return df.sort_values(["entropy", "n_correct"], ascending=[False, True]).head(k)


# ============================================================================ figures
SURFACE, INK, INK2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
SEQ = ["#fcfcfb", "#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
FAMILY_COLORS = {"In-context learning": SERIES[0], "Reasoning": SERIES[1],
                 "Bonus ★ (reasoning + ICL / last layer)": SERIES[2], "Non-LLM baseline": MUTED}
# the gray baseline is a neutral, not a 4th categorical slot -> secondary encoding by marker shape
FAMILY_MARKERS = {"Non-LLM baseline": "D"}
FIGSIZE = (13.33, 7.5)
# Each figure is drawn at about 1/0.75 of the size its card has on the slides (slides/build_deck.js figureCard),
# so the 12-15 pt text below lands at roughly 9-11 pt on the slide. Drawn at 13.33 in and shrunk to 5-8 in, it
# landed at 6-8 pt. Aspect ratios stay close to the old ones so the slide layouts do not move.
FIG_SIZES = {"fig0": (8.2, 4.45), "fig1": (10.2, 5.8), "fig2": (10.2, 5.8), "fig3": (7.2, 7.3), "fig4": (8.3, 4.3),
             "fig5": (11.4, 5.5), "fig6": (10.6, 5.9), "fig7": (7.7, 4.3), "fig8": (10.45, 5.9), "fig9": (8.8, 5.4),
             "fig10": (10.2, 4.7)}


def _style():
    import matplotlib as mpl

    mpl.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "font.family": ["Helvetica Neue", "DejaVu Sans"],  # per-glyph fallback (★ → ≤ live in DejaVu)
        "font.size": 16, "axes.titlesize": 22, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.labelsize": 17, "xtick.labelsize": 15, "ytick.labelsize": 15, "legend.fontsize": 14,
        "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
        "axes.edgecolor": AXIS, "axes.linewidth": 1, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 1,
        "grid.linestyle": "-", "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False,
        "legend.frameon": False, "figure.dpi": 100, "savefig.dpi": 300,
    })


def _fit_texts(fig):
    """Re-wrap titles, x-axis labels and figure notes that would run past the figure's left or right edge.

    The figures are drawn at slide-card size (FIG_SIZES), where a long title or footnote no longer fits on one line.
    Without this, bbox_inches="tight" widens the PNG to include the overhang and the whole figure shrinks on the slide.
    """
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    arts = list(fig.texts) + ([fig._suptitle] if fig._suptitle is not None else [])
    for ax in fig.axes:
        arts += [ax.title, ax._left_title, ax.xaxis.label]
    x0, x1 = fig.bbox.x0, fig.bbox.x1
    for t in arts:
        txt = t.get_text().replace("\n", " ")
        if not txt.strip():
            continue
        width = len(txt)
        while width > 12:
            bb = t.get_window_extent(rend)
            if bb.x0 >= x0 - 1 and bb.x1 <= x1 + 1:
                break
            width = int(width * 0.92)
            t.set_text("\n".join(textwrap.wrap(txt, width, break_on_hyphens=False)))


def _note(fig, text: str, fontsize: float = 12):
    """Grey footnote just below the figure (wrapped to its width by _fit_texts)."""
    fig.text(0.01, -0.01, text, color=MUTED, fontsize=fontsize, va="top", ha="left")


def _save(fig, name: str):
    _fit_texts(fig)
    path = config.FIG_DIR / name
    fig.savefig(path, dpi=300, bbox_inches="tight", pad_inches=0.3)
    return path


def _ref_line(ax, x, label, y_text, orient="v", ha="left"):
    if orient == "v":
        ax.axvline(x, color=INK2, lw=1.2, zorder=1)
        ax.text(x, y_text, f" {label}", color=INK2, fontsize=12, va="bottom", ha=ha, rotation=0)
    else:
        ax.axhline(x, color=INK2, lw=1.2, zorder=1)
        ax.text(y_text, x, f"{label} ", color=INK2, fontsize=12, va="bottom", ha=ha)


def _method_rows(summary, provider, model, task, metric):
    sub = summary[(((summary.provider == provider) & (summary.model == model)) | (summary.provider == "local"))
                  & (summary.task == task) & (summary.metric == metric)]
    sub = sub.set_index("method")
    order = [m for m in ORDER if m in sub.index]
    return sub.loc[order]


def fig_method_dots(summary, provider, model, task, metric, refs, title, xlabel, fname):
    """Dot + 95% CI per method (fig1 / fig2)."""
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    _style()
    d = _method_rows(summary, provider, model, task, metric)
    fig, ax = plt.subplots(figsize=FIG_SIZES[fname[:4]], layout="constrained")
    y = np.arange(len(d))[::-1]
    for yi, (m, r) in zip(y, d.iterrows()):
        c = FAMILY_COLORS[family(m)]
        ax.plot([r.ci_low, r.ci_high], [yi, yi], color=c, lw=2, solid_capstyle="round", zorder=2)
        ax.scatter([r.value], [yi], s=150, color=c, marker=FAMILY_MARKERS.get(family(m), "o"), edgecolor=SURFACE,
                   linewidth=2, zorder=3)
        ax.text(r.ci_high + 0.008, yi, f"{r.value:.2f}", va="center", fontsize=13, color=INK, zorder=5,
                bbox=dict(fc=SURFACE, ec="none", pad=1.0))
    labels = [f"{ALL_NAMES.get(m, m)}" + (f"  (n={int(r.n)})" if int(r.n) != config.EVAL_N else "") for m, r in d.iterrows()]
    ax.set_yticks(y, labels)
    ax.grid(axis="y", visible=False)
    lo = min(d.ci_low.min(), min(v for v, _ in refs)) - 0.05
    hi = max(d.ci_high.max(), max(v for v, _ in refs)) + 0.08
    ax.set_xlim(max(0, lo), min(1.0, hi))
    xmid = sum(ax.get_xlim()) / 2
    top = len(d) - 0.4
    marks = []
    for v, lab in sorted(refs, reverse=True):
        line, = ax.plot([v, v], [-0.7, top], color=INK2, lw=1.2, zorder=1)
        right = v > xmid  # labels in the right half extend leftwards, so they stay inside the axes
        txt = ax.text(v, top, f"{lab} " if right else f" {lab}", color=INK2, fontsize=12.5, va="center",
                      ha="right" if right else "left", zorder=4, bbox=dict(fc=SURFACE, ec="none", pad=1.5))
        marks.append((line, txt))

    def stagger(step):  # vertical stagger of the reference labels, in rows; the first sits one label above the top row
        for i, (line, txt) in enumerate(marks):
            y_lab = len(d) - 1 + step * (i + 1)
            line.set_ydata([-0.7, y_lab])
            txt.set_y(y_lab)
        ax.set_ylim(-0.7, len(d) - 1 + step * (len(marks) + 0.5) + 0.1)

    # Rows get shorter as methods are added, so measure one label's height (with its background box) in rows
    # instead of assuming it; a few rounds converge because the y-range itself depends on the stagger.
    step = 0.8
    for _ in range(4):
        stagger(step)
        fig.canvas.draw()
        label_px = max(txt.get_bbox_patch().get_window_extent().height for _, txt in marks)
        rows_per_px = (ax.get_ylim()[1] - ax.get_ylim()[0]) / ax.get_window_extent().height
        step = max(0.8, 1.08 * label_px * rows_per_px)
    stagger(step)
    ax.set_xlabel(xlabel)
    fams = [f for f in FAMILY_COLORS if f in set(family(m) for m in d.index)]
    handles = [Line2D([], [], marker=FAMILY_MARKERS.get(f, "o"), ls="", ms=11, color=FAMILY_COLORS[f], label=f)
               for f in fams]
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=2, fontsize=13,
              handletextpad=0.3, columnspacing=1.2, borderaxespad=0.2)
    ax.set_title(title, pad=62)  # room for the two legend rows between the title and the axes
    _note(fig, f"Model: {provider}:{model} (thinking disabled) · test-split stratified sample · "
          "whiskers = 95% bootstrap CI (1000 resamples)")
    return _save(fig, fname)


def trivial_detection_f1(gold_rate: float) -> float:
    """F1 of always answering 'distorted' (precision = gold rate, recall = 1)."""
    return 2 * gold_rate / (1 + gold_rate)


def fig1_detection(summary, provider, model, gold_rate: float | None = None):
    refs = [(REF["sf_svm_detection_f1"], "S&F 2021 S-BERT+SVM 0.79"),
            (REF["dot_gpt4_detection_f1"], "DoT paper GPT-4 0.83"),
            (REF["human_agreement_binary"], "human agreement 61% (context)")]
    if gold_rate is not None:
        t = trivial_detection_f1(gold_rate)
        refs.append((t, f"always 'distorted' {t:.2f}"))
    return fig_method_dots(summary, provider, model, "detection", "f1", refs,
                           "Detecting a distortion: F1 by method", "F1 (distorted = positive class)",
                           "fig1_detection_f1.png")


def fig2_classification(summary, provider, model):
    refs = [(REF["sf_best_type_wf1"], "S&F 2021 best ≤ 0.30"),
            (REF["dot_gpt4_dot_type_wf1"], "DoT paper GPT-4+DoT 0.35"),
            (REF["human_agreement_type"], "human agreement 33.7% (context)")]
    return fig_method_dots(summary, provider, model, "classification", "weighted_f1", refs,
                           "Which distortion? 11-class weighted F1 by method", "weighted F1 (11 classes)",
                           "fig2_classification_wf1.png")


def fig3_confusion(preds, gold, method_name):
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap

    _style()
    df = to_frame(preds, gold)
    cm = confusion_matrix(df.gold_label.to_numpy(dtype=object), df.pred_primary.to_numpy(dtype=object), labels=LABELS)
    norm = cm / cm.sum(1, keepdims=True).clip(min=1)
    fig, ax = plt.subplots(figsize=FIG_SIZES["fig3"], layout="constrained")
    cmap = LinearSegmentedColormap.from_list("seq", SEQ)
    ax.imshow(norm, cmap=cmap, vmin=0, vmax=1)
    for i in range(len(LABELS)):
        for j in range(len(LABELS)):
            if cm[i, j]:
                ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=13,
                        color="#ffffff" if norm[i, j] > 0.5 else INK)
    ax.set_xticks(range(len(LABELS)), LABELS, rotation=40, ha="right")
    ax.set_yticks(range(len(LABELS)), LABELS)
    ax.grid(False)
    ax.set_xlabel("predicted (primary type)   ·   cell = count, shade = row-normalized recall")
    ax.set_ylabel("gold (dominant distortion)")
    ax.set_title(f"Confusion matrix · {method_name}", pad=14)
    return _save(fig, "fig3_confusion_best.png")


def fig4_per_class(series: dict[str, pd.Series], support: pd.Series):
    import matplotlib.pyplot as plt

    _style()
    fig, ax = plt.subplots(figsize=FIG_SIZES["fig4"], layout="constrained")
    labels = list(support.sort_values(ascending=True).index)
    y = np.arange(len(labels))
    h = 0.8 / len(series)
    for k, (name, s) in enumerate(series.items()):
        ax.barh(y + ((len(series) - 1) / 2 - k) * h, s.loc[labels].values, height=h * 0.85, color=SERIES[k], label=name)
    ax.set_yticks(y, [f"{l} (n={int(support[l])})" for l in labels])
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, 1)
    ax.set_xlabel("per-class F1")
    ax.set_title("Per-class F1: which distortions are hard to recognize?", pad=14)
    ax.legend(loc="center right")  # the middle rows stay below F1 0.45, so the legend clears every bar
    return _save(fig, "fig4_per_class_f1.png")



def _place_labels(ax, pts, labels, fontsize=13, marker_s=160):
    """Greedy point labels: try four offsets and keep the first that overlaps no earlier label or other marker."""
    from matplotlib.transforms import Bbox

    fig = ax.figure
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    rad = (marker_s ** 0.5) / 2 * fig.dpi / 72
    disp = [ax.transData.transform(p) for p in pts]
    markers = [Bbox.from_extents(px - rad, py - rad, px + rad, py + rad) for px, py in disp]
    axbox = ax.get_window_extent(rend)
    cands = [((7, 6), "left", "bottom"), ((7, -6), "left", "top"), ((-7, 6), "right", "bottom"),
             ((-7, -6), "right", "top"), ((0, 12), "center", "bottom"), ((0, -12), "center", "top")]
    placed = []
    for i, (pt, lab) in enumerate(zip(pts, labels)):
        others = [b for j, b in enumerate(markers) if j != i]
        chosen = None
        for off, ha, va in cands:
            t = ax.annotate(lab, pt, xytext=off, textcoords="offset points", fontsize=fontsize, color=INK,
                            ha=ha, va=va, zorder=5)
            bb = t.get_window_extent(rend).expanded(1.04, 1.1)
            inside = axbox.contains(bb.x0, bb.y0) and axbox.contains(bb.x1, bb.y1)
            if inside and not any(bb.overlaps(o) for o in placed + others):
                chosen = bb
                break
            t.remove()
        if chosen is None:  # nothing fits: fall back to the default spot
            t = ax.annotate(lab, pt, xytext=(7, 6), textcoords="offset points", fontsize=fontsize, color=INK, zorder=5)
            chosen = t.get_window_extent(rend)
        placed.append(chosen)

def fig5_cost(summary, provider, model):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter

    _style()
    fig, axes = plt.subplots(1, 2, figsize=FIG_SIZES["fig5"], sharex=True, layout="constrained")
    for ax, (task, metric, lab) in zip(axes, [("detection", "f1", "detection F1"),
                                              ("classification", "weighted_f1", "type weighted F1")]):
        d = _method_rows(summary, provider, model, task, metric)
        d = d[d.index.map(lambda m: m not in LOCAL_BASELINES)]
        x = d.avg_in_tokens + d.avg_out_tokens
        for m, r in d.iterrows():
            xi = r.avg_in_tokens + r.avg_out_tokens
            ax.scatter([xi], [r.value], s=160, color=FAMILY_COLORS[family(m)], edgecolor=SURFACE, linewidth=2, zorder=3)
        ax.set_xscale("log")
        ticks = [t for t in (500, 1000, 2000, 4000, 8000, 16000) if x.min() / 1.5 <= t <= x.max() * 1.5]
        ax.xaxis.set_major_locator(FixedLocator(ticks))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v / 1000:g}k" if v >= 1000 else f"{v:g}"))
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.set_xlabel("tokens per item (in + out, log scale)")
        ax.set_ylabel(lab)
        pad = (d.value.max() - d.value.min()) * 0.25 + 0.02
        ax.set_ylim(d.value.min() - pad, d.value.max() + pad)
        ax.set_xlim(x.min() / 1.4, x.max() * 1.4)
        _place_labels(ax, list(zip(x, d.value)), [SHORT.get(m, m) for m in d.index])
    axes[0].set_title("Is extra reasoning worth the tokens?", pad=14)
    fams = [f for f in FAMILY_COLORS if f != "Non-LLM baseline"]
    axes[1].legend(handles=[Line2D([], [], marker="o", ls="", ms=11, color=FAMILY_COLORS[f], label=f) for f in fams],
                   loc="lower right", fontsize=12)
    _note(fig, f"{provider}:{model} · local inference, $0 API cost - tokens are the cost proxy "
          "(M0 zero-shot, M1/M2 few-shot random/kNN, M3 CoT, M4 CoT+kNN, M5 self-consistency, M6 ToT, "
          "M7 DoT, M8 probe-guided ToT)", fontsize=11)
    return _save(fig, "fig5_cost_vs_f1.png")


def fig6_providers(summary, gold_rate: float | None = None):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    _style()
    methods = ["zero_shot", "few_shot_cot_knn", "dot"]
    sub = summary[summary.method.isin(methods) & (summary.provider != "local")]
    models = list(dict.fromkeys(f"{p}:{m}" for p, m in zip(sub.provider, sub.model)))
    fig, axes = plt.subplots(1, 2, figsize=FIG_SIZES["fig6"], sharey=True, layout="constrained")
    for ax, (task, metric, lab) in zip(axes, [("detection", "f1", "detection F1"),
                                              ("classification", "weighted_f1", "type weighted F1")]):
        x = np.arange(len(methods))
        w = min(0.8 / max(1, len(models)), 0.24)
        for k, mk in enumerate(models):
            vals, lo, hi = [], [], []
            for m in methods:
                r = sub[(sub.provider + ":" + sub.model == mk) & (sub.method == m) & (sub.task == task) & (sub.metric == metric)]
                vals.append(r.value.iloc[0] if len(r) else np.nan)
                lo.append(r.ci_low.iloc[0] if len(r) else np.nan)
                hi.append(r.ci_high.iloc[0] if len(r) else np.nan)
            xs = x + (k - (len(models) - 1) / 2) * w
            vals, lo, hi = map(np.array, (vals, lo, hi))
            ax.bar(xs, vals, width=w * 0.8, color=SERIES[k], label=mk)
            ax.errorbar(xs, vals, yerr=[vals - lo, hi - vals], fmt="none", ecolor=INK2, elinewidth=1.2, capsize=0)
        ax.set_xticks(x, ["M0\nzero-shot", "M4 ★\nfew-shot\nCoT + kNN", "M7\nDiagnosis-\nof-Thought"])
        ax.set_title(lab, pad=10, fontsize=18)
        ax.set_ylim(0, 1)
        ax.grid(axis="x", visible=False)
    handles, labels = axes[0].get_legend_handles_labels()
    if gold_rate is not None:
        t = trivial_detection_f1(gold_rate)
        axes[0].axhline(t, color=INK2, lw=1.4, ls=(0, (4, 3)), zorder=4)
        handles.append(Line2D([], [], color=INK2, lw=1.4, ls=(0, (4, 3))))
        labels.append(f"detection F1 of always answering 'distorted' ({t:.2f})")
    axes[1].legend(handles, labels, loc="upper right", fontsize=13)
    fig.suptitle("Same prompts, different models", x=0.01, ha="left", fontsize=22, fontweight="bold")
    _note(fig, "error bars = 95% bootstrap CI · cloud providers appear once API keys are set in .env")
    return _save(fig, "fig6_provider_comparison.png")


def fig7_layerwise(sweep: pd.DataFrame, best_prompt: dict | None = None):
    import matplotlib.pyplot as plt

    _style()
    fig, ax = plt.subplots(figsize=FIG_SIZES["fig7"], layout="constrained")
    xmax = sweep.layer.max()
    for k, (task, lab) in enumerate([("detection", "detection F1"), ("classification", "type weighted F1 (11 classes)")]):
        d = sweep[sweep.task == task].sort_values("layer")
        ax.plot(d.layer, d.f1, color=SERIES[k], lw=2.5, marker="o", ms=9, mec=SURFACE, mew=2, label=lab)
        best = d.loc[d.f1.idxmax()]
        last = d.iloc[-1]
        lab_best = f"best L{int(best.layer)}: {best.f1:.2f}" + (" (= last layer)" if best.layer == last.layer else "")
        at_edge = best.layer == xmax  # right-align labels on the last layer so they stay inside the axes
        ax.annotate(lab_best, (best.layer, best.f1), xytext=(6 if at_edge else 0, 16), textcoords="offset points",
                    ha="right" if at_edge else "center", fontsize=13, color=INK, bbox=dict(fc=SURFACE, ec="none", pad=1))
        if best.layer != last.layer:  # below its point: above it sits the best-layer label
            ax.annotate(f"last layer L{int(last.layer)}: {last.f1:.2f}", (last.layer, last.f1), xytext=(6, -12),
                        textcoords="offset points", ha="right", va="top", fontsize=13, color=INK2,
                        bbox=dict(fc=SURFACE, ec="none", pad=1))
    if best_prompt:  # label above the line, at the left where the plot is empty
        for v, lab in best_prompt.items():
            ax.axhline(v, color=INK2, lw=1.2, zorder=1)
            ax.text(0.01, v + 0.012, lab, color=INK2, fontsize=12, va="bottom", ha="left", zorder=2,
                    transform=ax.get_yaxis_transform(), bbox=dict(fc=SURFACE, ec="none", pad=1.5))
    ax.set_xlabel(f"hidden layer of {config.PROBE_MODEL.split('/')[-1]} (0 = embeddings)")
    ax.set_ylabel("F1 on the eval sample")
    ax.set_ylim(0, 1)
    ax.set_title("★ Where does the 'distortion signal' live? Linear probe per layer", pad=34)
    ax.legend(loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=2, fontsize=13, borderaxespad=0.2,
              handletextpad=0.4, columnspacing=1.2)
    _note(fig, "masked mean-pooled hidden states → standardize → logistic regression (C by 5-fold CV)")
    return _save(fig, "fig7_layerwise_probe.png")


def fig10_shots(summary, provider, model):
    """Zero-shot -> one-shot -> few-shot: F1 vs the number of demonstrations, random vs kNN demos (2 small multiples)."""
    import matplotlib.pyplot as plt

    _style()
    ks = [0, 1, config.K_SHOT]
    xs = np.arange(len(ks))
    series = {"kNN demos (most similar)": (["zero_shot", "one_shot_knn", "few_shot_knn"], SERIES[0], "o"),
              "random demos": (["zero_shot", "one_shot_random", "few_shot_random"], MUTED, "s")}
    tasks = [("detection", "f1", "Detection F1"), ("classification", "weighted_f1", "Type weighted F1 (11 classes)")]
    fig, axes = plt.subplots(1, 2, figsize=FIG_SIZES["fig10"], layout="constrained")
    for ax, (task, metric, lab) in zip(axes, tasks):
        sub = summary[(summary.provider == provider) & (summary.model == model) & (summary.task == task)
                      & (summary.metric == metric)].set_index("method")
        vals = {}
        for name, (ms, color, mk) in series.items():
            v = [float(sub.loc[m, "value"]) for m in ms]
            vals[name] = v
            ax.plot(xs, v, color=color, lw=2, marker=mk, ms=10, mec=SURFACE, mew=2, label=name, zorder=3)
        # direct labels: shared zero-shot point once, then each series' 1- and K-shot values (above / below)
        ax.annotate(f"{vals['random demos'][0]:.3f}", (0, vals["random demos"][0]), xytext=(0, 12),
                    textcoords="offset points", ha="center", fontsize=13, color=INK)
        k, r = vals["kNN demos (most similar)"], vals["random demos"]
        for i in (1, 2):
            hi_is_knn = k[i] >= r[i]
            ax.annotate(f"{k[i]:.3f}", (i, k[i]), xytext=(0, 12 if hi_is_knn else -14), textcoords="offset points",
                        ha="center", va="bottom" if hi_is_knn else "top", fontsize=13, color=INK)
            ax.annotate(f"{r[i]:.3f}", (i, r[i]), xytext=(0, -14 if hi_is_knn else 12), textcoords="offset points",
                        ha="center", va="top" if hi_is_knn else "bottom", fontsize=13, color=INK2)
        allv = k + r
        pad = max(0.04, (max(allv) - min(allv)) * 0.45)
        ax.set_ylim(max(0, min(allv) - pad), min(1, max(allv) + pad))
        ax.set_xticks(xs, ["0\nzero-shot", "1\none-shot", f"{config.K_SHOT}\nfew-shot"])
        ax.set_xlim(-0.35, len(ks) - 0.65)
        ax.grid(axis="x", visible=False)
        ax.set_title(lab, fontsize=17, pad=10)
        ax.set_xlabel("demonstrations in the prompt")
    axes[0].legend(loc="lower left", bbox_to_anchor=(0.0, 1.13), ncol=2, fontsize=13, borderaxespad=0.2,
                   handletextpad=0.4, columnspacing=1.2)
    fig.suptitle("Zero-shot → one-shot → few-shot: does adding demonstrations help?", x=0.01, ha="left",
                 fontsize=22, fontweight="bold")
    _note(fig, f"Model: {provider}:{model} (thinking disabled) · same {config.EVAL_N} posts · "
          "kNN = nearest training posts by MiniLM cosine similarity · 95% CIs are about ±0.06 (see the scoreboard)")
    return _save(fig, "fig10_shots.png")


def fig8_tot_tree(pred: Prediction, text: str, gold_label: str, fname: str = "fig8_tot_tree_example.png"):
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch

    _style()
    tree = json.loads(pred.rationale)
    branches = tree["branches"]
    fig, ax = plt.subplots(figsize=FIG_SIZES["fig8"], layout="constrained")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    root = textwrap.shorten(text, 230, placeholder=" …")
    cx = 0.59  # tree column centre; the left column holds the stage labels
    ax.add_patch(FancyBboxPatch((0.2, 0.74), 0.78, 0.2, boxstyle="round,pad=0.01,rounding_size=0.015",
                                fc="#f0efec", ec=AXIS, lw=1))
    ax.text(cx, 0.84, "\n".join(textwrap.wrap(f'Patient: "{root}"', 95)), ha="center", va="center", fontsize=12.5, color=INK)
    ax.text(0.2, 0.955, f"gold label: {gold_label}", fontsize=13, color=INK2, va="bottom")
    n = len(branches)
    xs = np.linspace(0.29, 0.89, n) if n > 1 else np.array([cx])
    selected = set(tree.get("selected", []))
    for x, b in zip(xs, branches):
        sc = b["score"]
        keep = sc is not None and sc >= tree["threshold"]
        chosen = b["type"] in selected
        ec = SERIES[2] if chosen else (SERIES[0] if keep else AXIS)
        lw = 3 if chosen else 1.5
        ax.annotate("", xy=(x, 0.53), xytext=(cx, 0.74), arrowprops=dict(arrowstyle="-", color=ec, lw=lw))
        w = min(0.17, 0.7 / n)
        ax.add_patch(FancyBboxPatch((x - w / 2, 0.36), w, 0.17, boxstyle="round,pad=0.008,rounding_size=0.015",
                                    fc=SURFACE, ec=ec, lw=lw))
        ax.text(x, 0.475, "\n".join(textwrap.wrap(b["type"], 18, break_long_words=False)), ha="center", va="center",
                fontsize=13.5 if len(b["type"]) <= 15 else 12,
                fontweight="bold", color=INK)
        ax.text(x, 0.395, f"score {sc:g}/10" if sc is not None else "score ?", ha="center", va="center", fontsize=13,
                color=INK if keep else MUTED)
        ev = b.get("evidence") or ""
        if ev:
            ax.text(x, 0.33, "\n".join(textwrap.wrap(f'"{textwrap.shorten(ev, 70, placeholder="…")}"', 24)),
                    ha="center", va="top", fontsize=10.5, color=INK2, style="italic")
        status = "SELECTED" if chosen else ("kept" if keep else f"pruned (< {tree['threshold']})")
        if chosen and b["type"] == NO_DISTORTION and not keep:
            status = f"SELECTED\n(no branch ≥ {tree['threshold']})"
        ax.text(x, 0.14, status, ha="center", fontsize=13, color=INK if chosen else MUTED, fontweight="bold" if chosen else "normal")
    ax.text(0.0, 0.84, "0 · INPUT", fontsize=13, color=INK2, va="center", fontweight="bold")
    ax.text(0.0, 0.62, "1 · PROPOSE\n≤ 3 candidates + quoted\nevidence (T = 0.7)", fontsize=12.5, color=INK2, va="center")
    ax.text(0.0, 0.42, "2 · EVALUATE\nfor / against, score 1-10\n(T = 0, 1 call per branch)", fontsize=12.5, color=INK2, va="center")
    ax.text(0.0, 0.155, "3 · SELECT\nkeep score ≥ 6", fontsize=12.5, color=INK2, va="center")
    ax.set_ylim(0.08, 1.0)
    ax.set_title(f"Tree-of-thought on one item → prediction: {', '.join(tree.get('selected', []))}", pad=10)
    _note(fig, "'No Distortion' is always added as a branch · keep score ≥ 6 · best branch wins; "
          "2nd type added if within 1 point")
    return _save(fig, fname)


def fig9_reframe(scores: pd.DataFrame, system_names: dict):
    import matplotlib.pyplot as plt

    _style()
    judges = [j for j in scores.judge.unique() if j != "textstat"]
    attrs = [a for a in ["thinking_traps", "rationality", "positivity", "empathy", "actionability", "specificity"]]
    systems = [s for s in system_names if s in set(scores.system)]
    colors = {s: (INK2 if s == "expert_reference" else SERIES[i]) for i, s in enumerate(systems)}
    fig, axes = plt.subplots(len(judges), 1, figsize=FIG_SIZES["fig9"], sharex=True, squeeze=False, layout="constrained")
    for ax, j in zip(axes[:, 0], judges):
        d = scores[scores.judge == j].groupby(["system", "attribute"]).score.mean().unstack()
        x = np.arange(len(attrs))
        w = 0.8 / len(systems)
        for k, s in enumerate(systems):
            if s in d.index:
                ax.bar(x + (k - (len(systems) - 1) / 2) * w, d.loc[s, attrs].values, width=w * 0.85, color=colors[s],
                       label=system_names[s], hatch="//" if s == "expert_reference" else None,
                       edgecolor=SURFACE if s == "expert_reference" else None, linewidth=0)
        ax.set_ylim(1, 5.3)
        ax.set_yticks([1, 2, 3, 4, 5])
        ax.set_ylabel("mean score (1-5)")
        ax.set_title(f"judge: {j}", fontsize=16, pad=6)
        ax.grid(axis="x", visible=False)
    axes[-1, 0].set_xticks(np.arange(len(attrs)), [a.replace("_", " ") for a in attrs])
    axes[-1, 0].tick_params(axis="x", labelsize=14)  # six attribute names must fit side by side at slide-card size
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.suptitle("Reframe quality (Sharma et al. 2023 attributes), blind LLM-as-judge", x=0.01, ha="left",
                 fontsize=22, fontweight="bold")
    # legend under the lower panel's tick labels: on top it collided with the wrapped suptitle and the first panel's
    # title. An axes legend (not fig.legend) so constrained layout reserves its space above the footnote.
    axes[-1, 0].legend(h, l, ncol=3, loc="upper left", bbox_to_anchor=(0.0, -0.2), fontsize=12.5, frameon=False,
                       columnspacing=1.2, borderaxespad=0.0)
    _note(fig, "expert reference = human-written reframe from the dataset, scored blind as a calibration system")
    return _save(fig, "fig9_reframe_attributes.png")


def fig_class_distribution(train: pd.DataFrame, test: pd.DataFrame):
    import matplotlib.pyplot as plt

    _style()
    fig, ax = plt.subplots(figsize=FIG_SIZES["fig0"], layout="constrained")
    counts = pd.DataFrame({"train": train.label.value_counts(), "test": test.label.value_counts()}).fillna(0)
    counts = counts.sort_values("train")
    y = np.arange(len(counts))
    ax.barh(y + 0.2, counts.train, height=0.38, color=SERIES[0], label=f"train (n={len(train)})")
    ax.barh(y - 0.2, counts.test, height=0.38, color=SERIES[1], label=f"test (n={len(test)})")
    for yi, (tr, te) in zip(y, zip(counts.train, counts.test)):
        ax.text(tr + 5, yi + 0.2, int(tr), va="center", fontsize=12, color=INK2)
    ax.set_yticks(y, counts.index)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("items")
    ax.set_title("Dominant distortion labels (Shreevastava & Foltz 2021)", pad=14)
    ax.legend(loc="lower right")
    return _save(fig, "fig0_class_distribution.png")
