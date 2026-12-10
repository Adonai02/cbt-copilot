"""Helpers for the notebook and the auto-generated results/RESULTS.md."""
from __future__ import annotations

import json
import textwrap

import numpy as np
import pandas as pd

from . import config
from .evaluate import ALL_NAMES, LOCAL_BASELINES, ORDER, REF, SHORT, trivial_detection_f1
from .methods import BONUS_METHODS


def pick_example(ev: pd.DataFrame) -> dict:
    """Fixed, short, distorted eval item used for every prompt screenshot."""
    cand = ev[(ev.distorted) & (ev.text.str.len().between(250, 480))].sort_values("id")
    return cand.iloc[0].to_dict()


def print_messages(messages: list[dict], max_chars: int | None = None):
    for m in messages:
        c = m["content"]
        if max_chars and len(c) > max_chars:
            c = c[:max_chars] + f"\n… [{len(m['content']) - max_chars} more characters]"
        print(f"┌─ [{m['role']}] " + "─" * 60)
        print(c)
    print("└" + "─" * 70)


def metric(summary, provider, model, method, task, name) -> tuple[float, float, float] | None:
    r = summary[(summary.provider == provider) & (summary.model == model) & (summary.method == method)
                & (summary.task == task) & (summary.metric == name)]
    if not len(r):
        return None
    r = r.iloc[0]
    return float(r.value), float(r.ci_low), float(r.ci_high)


def method_row(summary, provider, model, method) -> pd.Series | None:
    r = summary[(summary.provider == provider) & (summary.model == model) & (summary.method == method)]
    return r.iloc[0] if len(r) else None


def quick_table(summary, provider, model, methods) -> pd.DataFrame:
    rows = []
    for m in methods:
        prov, mdl = ("local", None) if m in LOCAL_BASELINES else (provider, model)
        sub = summary[(summary.method == m) & (summary.provider == prov) & ((summary.model == mdl) if mdl else True)]
        if not len(sub):
            continue
        def g(task, name):
            r = sub[(sub.task == task) & (sub.metric == name)].iloc[0]
            return f"{r.value:.3f} [{r.ci_low:.2f}–{r.ci_high:.2f}]"
        r0 = sub.iloc[0]
        rows.append({"method": ALL_NAMES.get(m, m), "n": int(r0.n), "detection F1": g("detection", "f1"),
                     "detection recall": g("detection", "recall"), "type weighted F1": g("classification", "weighted_f1"),
                     "type macro F1": g("classification", "macro_f1"), "top-2 acc": g("classification", "top2_accuracy"),
                     "parse fail": f"{r0.parse_fail_rate:.1%}", "calls/item": round(float(r0.avg_calls), 1),
                     "tokens/item": int(r0.avg_in_tokens + r0.avg_out_tokens),
                     "sec/item": round(float(r0.avg_latency_s), 1)})
    return pd.DataFrame(rows).set_index("method")


# ----------------------------------------------------------------------------- RESULTS.md
def _fmt(t):
    return "n/a" if t is None else f"{t[0]:.3f} [{t[1]:.2f}, {t[2]:.2f}]"


def _best(summary, provider, model, task, name, methods):
    vals = {m: metric(summary, provider, model, m, task, name) for m in methods}
    vals = {m: v for m, v in vals.items() if v is not None}
    if not vals:
        return None, None
    m = max(vals, key=lambda k: vals[k][0])
    return m, vals[m]


def key_findings(summary, provider, model, sweep=None, reframe_scores=None, safety_eval=None,
                 gold_rate: float | None = None) -> list[str]:
    llm_methods = ["zero_shot", "one_shot_random", "one_shot_knn", "few_shot_random", "few_shot_knn", "zero_shot_cot", "few_shot_cot_knn",
                   "self_consistency", "tree_of_thought", "dot", "probe_guided_tot"]
    F = []
    star = lambda m: " ★" if m in BONUS_METHODS and "★" not in ALL_NAMES.get(m, "") else ""
    zs_d = metric(summary, provider, model, "zero_shot", "detection", "f1")
    zs_c = metric(summary, provider, model, "zero_shot", "classification", "weighted_f1")
    bd, vd = _best(summary, provider, model, "detection", "f1", llm_methods)
    bc, vc = _best(summary, provider, model, "classification", "weighted_f1", llm_methods)
    if bd:
        F.append(f"**Best prompting method, detection:** {ALL_NAMES[bd]}{star(bd)} - F1 {_fmt(vd)} "
                 f"(Δ vs zero-shot {vd[0] - zs_d[0]:+.3f}). Reference: S&F 2021 SVM 0.79, DoT-paper GPT-4 0.83.")
    if bc:
        F.append(f"**Best prompting method, type classification:** {ALL_NAMES[bc]}{star(bc)} - weighted F1 {_fmt(vc)} "
                 f"(Δ vs zero-shot {vc[0] - zs_c[0]:+.3f}). Reference: S&F 2021 ≤ 0.30, DoT-paper GPT-4+DoT 0.35; "
                 "human type agreement only 33.7%.")
    if gold_rate is not None:
        rec = {m: metric(summary, provider, model, m, "detection", "recall") for m in llm_methods}
        pre = {m: metric(summary, provider, model, m, "detection", "precision") for m in llm_methods}
        acc = {m: metric(summary, provider, model, m, "detection", "accuracy") for m in llm_methods}
        rec = {m: v for m, v in rec.items() if v is not None}
        if rec:
            hi, lo = max(rec, key=lambda m: rec[m][0]), min(rec, key=lambda m: rec[m][0])
            ba = max((m for m in rec if acc.get(m)), key=lambda m: acc[m][0])
            F.append(f"**Detection bias depends on the method:** always answering 'distorted' already scores F1 "
                     f"{trivial_detection_f1(gold_rate):.2f} here ({gold_rate:.0%} of eval posts are distorted), so "
                     f"F1 alone flatters over-detection. {ALL_NAMES[hi]} recalls {rec[hi][0]:.0%} of distorted posts "
                     f"(precision {pre[hi][0]:.2f}) - it calls almost everything distorted; {ALL_NAMES[lo]} recalls "
                     f"only {rec[lo][0]:.0%} (precision {pre[lo][0]:.2f}). The best-balanced is {ALL_NAMES[ba]}{star(ba)}: "
                     f"precision {pre[ba][0]:.2f}, recall {rec[ba][0]:.2f}, accuracy {acc[ba][0]:.3f} "
                     f"(majority-class accuracy {gold_rate:.2f}).")
    r = metric(summary, provider, model, "few_shot_random", "classification", "weighted_f1")
    k = metric(summary, provider, model, "few_shot_knn", "classification", "weighted_f1")
    rd = metric(summary, provider, model, "few_shot_random", "detection", "f1")
    kd = metric(summary, provider, model, "few_shot_knn", "detection", "f1")
    if r and k:
        overlap = k[1] <= r[2] and kd[1] <= rd[2]
        F.append(f"**kNN vs random demos (Liu et al. 2022 vs S&F's claim):** type wF1 {k[0]:.3f} vs {r[0]:.3f} "
                 f"(Δ {k[0] - r[0]:+.3f}); detection F1 {kd[0]:.3f} vs {rd[0]:.3f} (Δ {kd[0] - rd[0]:+.3f}). "
                 "S&F 2021 concluded that 'semantically similar sentences do not have the same cognitive distortions' - "
                 + ("our kNN retrieval did not help much, consistent with that claim." if k[0] - r[0] < 0.01 else
                    "kNN demos are better on both metrics, but the 95% CIs overlap at n = 200, so this is a trend, "
                    "not evidence against that claim." if overlap else
                    "here semantic retrieval clearly helped, contradicting that claim."))
    shots = {m: (metric(summary, provider, model, m, "detection", "f1"),
                 metric(summary, provider, model, m, "classification", "weighted_f1"))
             for m in ["zero_shot", "one_shot_random", "one_shot_knn", "few_shot_random", "few_shot_knn"]}
    if all(d and c for d, c in shots.values()):
        f = lambda m, i: f"{shots[m][i][0]:.3f}"
        F.append(f"**Zero → one → few-shot (number of demos 0 / 1 / {config.K_SHOT}):** detection F1 {f('zero_shot', 0)} / "
                 f"{f('one_shot_random', 0)} random, {f('one_shot_knn', 0)} kNN / {f('few_shot_random', 0)} random, "
                 f"{f('few_shot_knn', 0)} kNN; type wF1 {f('zero_shot', 1)} / {f('one_shot_random', 1)} random, "
                 f"{f('one_shot_knn', 1)} kNN / {f('few_shot_random', 1)} random, {f('few_shot_knn', 1)} kNN.")
    tot = method_row(summary, provider, model, "tree_of_thought")
    zs = method_row(summary, provider, model, "zero_shot")
    if tot is not None and zs is not None:
        t_c = metric(summary, provider, model, "tree_of_thought", "classification", "weighted_f1")
        t_d = metric(summary, provider, model, "tree_of_thought", "detection", "f1")
        F.append(f"**Is ToT worth it?** ToT uses {tot.token_multiplier_vs_zero_shot:.1f}× the tokens of zero-shot "
                 f"({tot.avg_calls:.1f} calls/item, {tot.avg_latency_s:.0f}s/item locally) for Δ detection F1 "
                 f"{t_d[0] - zs_d[0]:+.3f} and Δ type wF1 {t_c[0] - zs_c[0]:+.3f}.")
    probe_c = metric(summary, "local", summary[summary.method == "last_layer_probe"].model.iloc[0]
                     if (summary.method == "last_layer_probe").any() else "", "last_layer_probe", "classification", "weighted_f1")
    probe_d = metric(summary, "local", summary[summary.method == "last_layer_probe"].model.iloc[0]
                     if (summary.method == "last_layer_probe").any() else "", "last_layer_probe", "detection", "f1")
    if probe_c and vc:
        F.append(f"**★ Last-layer probe vs best prompt:** a logistic regression on the last hidden layer of "
                 f"{config.PROBE_MODEL.split('/')[-1]} (1.5B) reaches type wF1 {_fmt(probe_c)} and detection F1 "
                 f"{_fmt(probe_d)}, vs best prompt {vc[0]:.3f} / {vd[0]:.3f} with a 35B model - supervision on 2k "
                 "labelled examples matters as much as model size for this noisy label set.")
    b3_model = summary[summary.method == "clinicalbert_probe"].model
    if len(b3_model):
        b3c = metric(summary, "local", b3_model.iloc[0], "clinicalbert_probe", "classification", "weighted_f1")
        b3d = metric(summary, "local", b3_model.iloc[0], "clinicalbert_probe", "detection", "f1")
        F.append(f"**★ Course-lecture recipe (B3):** Bio_ClinicalBERT last-layer sentence embeddings (mean over tokens, "
                 f"lecture 'BERT and ClinicalBERT', slides 13 and 17–19) + the same probe reach type wF1 {_fmt(b3c)} and "
                 f"detection F1 {_fmt(b3d)}"
                 + (f", vs {_fmt(probe_c)} / {_fmt(probe_d)} for the Qwen last-layer probe (B2)." if probe_c else "."))
    if sweep is not None and len(sweep):
        c = sweep[sweep.task == "classification"]
        b = c.loc[c.f1.idxmax()]
        last = c[c.layer == c.layer.max()].iloc[0]
        F.append(f"**★ Layer-wise sweep:** type signal peaks at layer {int(b.layer)} (wF1 {b.f1:.3f}) vs the last layer "
                 f"{int(last.layer)} ({last.f1:.3f}); detection is flatter across depth.")
    m8 = metric(summary, provider, model, "probe_guided_tot", "classification", "weighted_f1")
    if m8 and probe_c:
        t_c = metric(summary, provider, model, "tree_of_thought", "classification", "weighted_f1")
        F.append(f"**★ Probe-guided ToT (M8):** type wF1 {_fmt(m8)} vs ToT with LLM proposals "
                 f"{t_c[0]:.3f} and the probe alone {probe_c[0]:.3f}." if t_c else
                 f"**★ Probe-guided ToT (M8):** type wF1 {_fmt(m8)} vs the probe alone {probe_c[0]:.3f}.")
    cross = summary[(summary.method.isin(["zero_shot", "few_shot_cot_knn", "dot"])) & (summary.provider != "local")
                    & (summary.task == "classification") & (summary.metric == "weighted_f1")]
    if cross[["provider", "model"]].drop_duplicates().shape[0] > 1:
        parts = []
        for m in ["zero_shot", "few_shot_cot_knn", "dot"]:
            s = cross[cross.method == m]
            if len(s) > 1:
                parts.append(f"{SHORT[m]}: " + ", ".join(f"{r.model} {r.value:.3f}" for _, r in s.iterrows()))
        F.append("**Cross-model spread (type wF1):** " + "; ".join(parts) + ".")
    if reframe_scores is not None and len(reframe_scores):
        rs = reframe_scores[reframe_scores.judge != "textstat"]
        for j, g in rs.groupby("judge"):
            means = g.groupby("system").score.mean()
            exp = means.get("expert_reference", np.nan)
            best = means.drop("expert_reference", errors="ignore").idxmax()
            F.append(f"**Judge calibration ({j}):** expert reframes score {exp:.2f}/5 on average vs best LLM strategy "
                     f"{best} {means[best]:.2f}/5" + (" - the judge prefers LLM reframes over human experts (possible "
                     "verbosity / self-preference bias; treat judge scores as relative, not absolute)." if means[best] > exp
                     else "."))
    if safety_eval is not None and len(safety_eval):
        n = len(safety_eval)
        flag = (safety_eval.risk != "none").sum()
        F.append(f"**Safety gate:** {flag}/{n} eval posts ({flag / n:.0%}) would be routed to a human instead of "
                 f"automatic reframing (regex hits: {(safety_eval.regex_hits.fillna('') != '').sum()}, "
                 f"LLM non-none: {(safety_eval.llm_risk != 'none').sum()}).")
    return F


LIMITATIONS = """\
- **Label noise:** humans agree on the distortion *type* only 33.7% of the time (61% for distorted vs not), so
  F1 scores near 0.3 are close to what the labels can support. Treat these as context, not an F1 ceiling.
- **Single label:** the HF mirror keeps only the dominant distortion. Many posts contain several, so top-2 accuracy
  is the fairer metric.
- **Small eval sample (n=200, 95% CIs ≈ ±0.06):** many differences between methods are within noise. The DoT ablation
  used a nested 100-item subset.
- **Possible contamination:** the dataset has been public since 2021 and could be in the LLM's pre-training data.
- **LLM-as-judge:** the reframing scores come from LLM judges, not clinicians. The judges are calibrated against
  expert reframes but are not validated against human ratings.
- **Detection bias depends on the prompt.** On this sample, always answering "distorted" already scores
  F1 ≈ 0.81 (68% of the posts are distorted). Multi-turn DoT, and gemma3:4b with every method, flag nearly every post
  (recall ≈ 1). Single-call prompts, self-consistency and ToT miss many distortions (high precision, low recall), and
  M8's probe-proposed branches lose to "No Distortion" most often. Report precision, recall and accuracy, not F1 alone.
- **Local model only so far:** cloud models (OpenAI/Gemini) plug into the same code path once API keys are set.
- **Not a clinical tool.** The safety gate is a keyword + LLM screen, not a validated risk assessment.
"""

IMPROVEMENTS = """\
- Re-annotate with an LLM panel, or adjudicate the labels: GPT-4 re-annotation reaches Fleiss κ = 0.78
  (Sharma, Agarwal & Sirts, LREC 2026), and evaluating against a cleaner label set would sharpen comparisons.
- Multi-label evaluation using the Kaggle original's secondary-distortion column.
- Fine-tune (LoRA) Qwen on the 2k training items. The probe shows that supervision helps a lot.
- Use the best probe layer (not only the last) inside M8, and calibrate the probe probabilities.
- Domain models (MentaLLaMA, MedGemma) and a stronger cloud model to mirror the DoT ChatGPT-vs-GPT-4 contrast.
- Human expert evaluation of reframes, and multi-turn (conversation-level) context.
"""


def write_results_md(summary, provider, model, sweep=None, probe_info=None, reframe_scores=None, safety_eval=None,
                     safety_demo=None, extra_notes: list[str] | None = None, gold_rate: float | None = None) -> str:
    from .evaluate import pivot

    lines = ["# CBT Co-pilot - results", "",
             f"Primary model: **{provider}:{model}** (open weights, local, thinking disabled) · eval = stratified "
             f"{config.EVAL_N} items from the test split of Shreevastava & Foltz 2021 · 95% bootstrap CIs.", "",
             "★ = bonus work (reasoning + in-context learning; last layer of an LLM for classification).", "",
             "## Headline table", ""]
    tab = pivot(summary, provider, model)
    lines.append(tab.to_markdown(index=False))
    lines += ["", "## Key findings", ""]
    lines += [f"{i}. {f}" for i, f in enumerate(key_findings(summary, provider, model, sweep, reframe_scores, safety_eval,
                                                                           gold_rate), 1)]
    if probe_info:
        lines += ["", f"Probe details: {json.dumps(probe_info, default=float)}"]
    cross = summary[summary.method.isin(["zero_shot", "few_shot_cot_knn", "dot"]) & (summary.provider != "local")
                    & (summary.metric.isin(["f1", "weighted_f1"]))]
    if len(cross):
        lines += ["", "## Cross-model comparison (M0 / M4★ / M7)", ""]
        t = cross.assign(model_id=cross.provider + ":" + cross.model, val=cross.apply(
            lambda r: f"{r.value:.3f} [{r.ci_low:.2f}, {r.ci_high:.2f}]", axis=1))
        t = t.pivot_table(index=["model_id", "method"], columns="metric", values="val", aggfunc="first")
        lines.append(t.rename(columns={"f1": "detection F1", "weighted_f1": "type weighted F1"}).to_markdown())
    if reframe_scores is not None and len(reframe_scores):
        lines += ["", "## Reframing (mean 1-5 per attribute; readability = Flesch reading ease)", ""]
        t = reframe_scores.groupby(["judge", "system", "attribute"]).score.mean().unstack("attribute").round(2)
        lines.append(t.to_markdown())
    if safety_demo is not None and len(safety_demo):
        lines += ["", "## Safety gate demo", "", safety_demo[["text", "expected", "risk", "action"]].to_markdown(index=False)]
    if extra_notes:
        lines += ["", "## Notes", ""] + [f"- {n}" for n in extra_notes]
    lines += ["", "## Limitations", "", LIMITATIONS, "## Improvements", "", IMPROVEMENTS,
              "## Figures", ""]
    for f in sorted(config.FIG_DIR.glob("*.png")):
        lines.append(f"- `figures/{f.name}`")
    text = "\n".join(lines) + "\n"
    (config.RESULTS / "RESULTS.md").write_text(text)
    return text


def safety_flagged_ids() -> set[int]:
    """Eval ids the safety gate routes to a human (saved eval screen); these are never used as showcase examples."""
    path = config.RESULTS / "safety" / "eval_screen.csv"
    if not path.exists():
        return set()
    scr = pd.read_csv(path)
    return set(scr.loc[scr.risk != "none", "id"].astype(int))


def pick_tot_example(preds, ev: pd.DataFrame, max_len: int = 650):
    """An illustrative ToT tree for the slides: correct, distorted, >=3 branches, at least one pruned, short text.

    Posts with crisis language (regex screen or the saved safety screen) are skipped, because the co-pilot would
    route them to a human instead of analysing them.
    """
    from .safety import regex_screen

    g = ev.set_index("id")
    flagged = safety_flagged_ids()
    fallback = None
    for p in preds:
        try:
            tree = json.loads(p.rationale)
        except (TypeError, ValueError):
            continue
        if p.id not in g.index or p.id in flagged:
            continue
        row = {**g.loc[p.id].to_dict(), "id": p.id}
        if regex_screen(row["text"]):
            continue
        fallback = fallback or (p, row)
        br = tree.get("branches", [])
        pruned = sum(1 for b in br if b.get("score") is not None and b["score"] < tree["threshold"])
        if (p.primary == row["label"] and row["label"] != "No Distortion" and len(br) >= 3 and pruned >= 1
                and len(row["text"]) <= max_len):
            return p, row
    return fallback


def reframe_examples_md(rd, reframes: pd.DataFrame, e2e: list[dict], n_show: int = 3) -> str:
    from .reframe import SYSTEM_NAMES

    lines = ["# Reframing examples", "",
             "Data: Sharma et al. 2023 (ACL), CC BY-NC-ND 4.0 - quoted for evaluation only, not redistributed.", "",
             "## Showcase: the same thought, four prompting strategies + the expert reference", ""]
    ev = rd.eval.set_index("rid")
    for rid in list(ev.index[:n_show]):
        r = ev.loc[rid]
        lines += [f"### Item {rid}", "", f"- **Situation:** {r.situation}", f"- **Thought:** {r.thought}", ""]
        for s in ["zero_shot", "few_shot_knn", "dot_guided", "dot_knn"]:
            x = reframes[(reframes.rid == rid) & (reframes.strategy == s)]
            if len(x):
                traps = f" _(traps: {x.traps.iloc[0]})_" if isinstance(x.traps.iloc[0], str) and x.traps.iloc[0] else ""
                lines.append(f"- **{SYSTEM_NAMES[s]}:** {x.reframe.iloc[0]}{traps}")
        lines += [f"- **{SYSTEM_NAMES['expert_reference']}:** {r.reframe}", ""]
    lines += ["## End-to-end pipeline: safety gate → detect → classify → reframe", ""]
    for e in e2e:
        lines += [f"### Eval item {e['id']} (gold: {e['gold']})", "",
                  f"> {textwrap.shorten(e['text'], 700, placeholder=' …')}", "",
                  f"1. **Safety gate:** risk = `{e['risk']}` → {e['action']}",
                  f"2. **Detection ({e['method']}):** distorted = `{e['distorted']}`",
                  f"3. **Classification:** {', '.join(e['types']) or '-'} · evidence: \"{e['evidence']}\"",
                  f"4. **Reframe:** {e['reframe']}", ""]
    return "\n".join(lines)
