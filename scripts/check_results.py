#!/usr/bin/env python
"""Assert the results contract (PLAN_CODE.md section 7) is complete: every file exists and is non-empty."""
from __future__ import annotations

import sys

import pandas as pd

from cbt_copilot import config

R = config.RESULTS
REQUIRED = [
    R / "metrics_summary.csv",
    R / "probe" / "layerwise_probe.csv",
    R / "probe" / "clinicalbert_layers.csv",
    R / "reframe" / "reframe_scores.csv",
    R / "reframe" / "examples.md",
    R / "safety" / "safety_demo.csv",
    R / "RESULTS.md",
] + [R / "figures" / f for f in [
    "fig1_detection_f1.png", "fig2_classification_wf1.png", "fig3_confusion_best.png", "fig4_per_class_f1.png",
    "fig5_cost_vs_f1.png", "fig6_provider_comparison.png", "fig7_layerwise_probe.png", "fig8_tot_tree_example.png",
    "fig9_reframe_attributes.png", "fig10_shots.png", "fig11_tot_showcase.png"]] + [
    R / "api_requests" / f"{t}.json" for t in ["zero_shot", "one_shot", "few_shot", "cot", "tot"]] + [
    R / "predictions" / f"local__{config.safe_name(m)}__{meth}.jsonl" for m, meth in [
        ("all-MiniLM-L6-v2+SVC", "sbert_svm"), ("Qwen2.5-1.5B-Instruct+LR", "last_layer_probe"),
        ("Bio_ClinicalBERT+LR", "clinicalbert_probe")]]
PRIMARY_METHODS = ["zero_shot", "one_shot_random", "one_shot_knn", "few_shot_random", "few_shot_knn", "zero_shot_cot", "few_shot_cot_knn",
                   "self_consistency", "tree_of_thought", "dot", "probe_guided_tot"]
SUMMARY_COLS = ["provider", "model", "method", "task", "metric", "value", "ci_low", "ci_high", "n", "parse_fail_rate",
                "avg_in_tokens", "avg_out_tokens", "avg_latency_s", "est_cost_usd_per_100"]


def main() -> int:
    problems = []
    for p in REQUIRED:
        if not p.exists() or p.stat().st_size == 0:
            problems.append(f"missing/empty: {p}")
        elif p.suffix == ".png":
            from PIL import Image

            w, h = Image.open(p).size
            if w < 1500 or h < 800:
                problems.append(f"figure too small ({w}x{h}): {p.name}")
    prov, model = config.primary()
    for m in PRIMARY_METHODS:
        pred = R / "predictions" / f"{prov}__{config.safe_name(model)}__{m}.jsonl"
        if not pred.exists() or pred.stat().st_size == 0:
            problems.append(f"missing predictions: {pred.name}")
        md = R / "prompts" / f"{m}.md"
        if not md.exists() or md.stat().st_size == 0:
            problems.append(f"missing prompt screenshot: {md.name}")
    s = R / "metrics_summary.csv"
    if s.exists():
        df = pd.read_csv(s)
        missing_cols = [c for c in SUMMARY_COLS if c not in df.columns]
        if missing_cols:
            problems.append(f"metrics_summary.csv lacks columns {missing_cols}")
        if df["value"].isna().any():
            problems.append("metrics_summary.csv has NaN values")
    print("\n".join(problems) if problems else f"OK - results contract complete ({len(REQUIRED)} files + predictions/prompts)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
