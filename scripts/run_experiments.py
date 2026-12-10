#!/usr/bin/env python
"""Heavy runs: fill the SQLite LLM cache and write the results contract.

Examples
--------
python scripts/run_experiments.py --task baselines
python scripts/run_experiments.py --provider ollama --methods zero_shot --n 5          # smoke test
python scripts/run_experiments.py --provider ollama --methods primary                  # M0-M8 on EVAL_N
python scripts/run_experiments.py --provider ollama --methods ablation --n 100         # DoT ablation subset
python scripts/run_experiments.py --provider ollama --model gemma3:4b --methods cross  # M0/M4/M7
python scripts/run_experiments.py --task reframe --provider ollama
python scripts/run_experiments.py --task judge
python scripts/run_experiments.py --task safety --provider ollama
"""
from __future__ import annotations

import argparse
import sys
import time

from cbt_copilot import config, data, methods
from cbt_copilot.io import save_predictions

GROUPS = {"primary": methods.PRIMARY_METHODS, "ablation": methods.DOT_ABLATION, "cross": methods.CROSS_METHODS,
          "all": methods.PRIMARY_METHODS + methods.DOT_ABLATION}


def log(msg: str):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def task_baselines(train, test, ev):
    from cbt_copilot import baselines

    preds = baselines.sbert_svm(train, test)
    keep = set(ev["id"])
    save_predictions([p for p in preds if p.id in keep], "local", "all-MiniLM-L6-v2+SVC", "sbert_svm")
    ftr, fte = baselines.probe_features(train, test)
    preds, top3, info = baselines.last_layer_probe(train, test, ftr, fte)
    save_predictions([p for p in preds if p.id in keep], "local", preds[0].model, "last_layer_probe")
    baselines.save_probe_top(top3)
    log(f"probe info: {info}")
    sweep = baselines.layerwise_sweep(train, test, ftr, fte, eval_ids=keep)
    sweep.to_csv(config.PROBE_DIR / "layerwise_probe.csv", index=False)
    log("\n" + sweep.pivot(index="layer", columns="task", values="f1").round(3).to_string())


def task_detect(args, train, ev):
    from cbt_copilot import baselines

    provider = args.provider
    model = args.model or config.model_for(provider)
    names = []
    for tok in args.methods.split(","):
        names += GROUPS.get(tok, [tok])
    sub = data.eval_subset(ev, args.n)
    probe_top = {}
    if "probe_guided_tot" in names:
        probe_top = baselines.load_probe_top()
    ctx = methods.build_context(train, sub, probe_top)
    n_err = 0
    for m in names:
        t0 = time.time()
        log(f"{provider}:{model} {m} on n={len(sub)} ...")
        preds = methods.run_method(m, ctx, provider, model, workers=args.workers)
        errs = [p for p in preds if p.raw.startswith("ERROR")]
        n_err += len(errs)
        path = save_predictions(preds, provider, model, m)
        acc = sum(p.primary == g for p, g in zip(preds, sub["label"])) / len(preds)
        det = sum(p.distorted == g for p, g in zip(preds, sub["distorted"])) / len(preds)
        pok = sum(p.parse_ok for p in preds) / len(preds)
        log(f"  done {m}: {time.time()-t0:.0f}s, det-acc={det:.3f} type-acc={acc:.3f} parse_ok={pok:.3f} "
            f"errors={len(errs)} -> {path.name}")
        for e in errs[:3]:
            log("  " + e.raw.splitlines()[0])
    return n_err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", default="detect", choices=["detect", "baselines", "reframe", "judge", "safety"])
    ap.add_argument("--provider", default=config.PRIMARY_PROVIDER)
    ap.add_argument("--model", default=None)
    ap.add_argument("--methods", default="primary")
    ap.add_argument("--n", type=int, default=None, help="nested stratified subset of the EVAL_N sample")
    ap.add_argument("--workers", type=int, default=None)
    args = ap.parse_args()

    train, test = data.load_distortions()
    ev = data.stratified_eval_sample(test)
    n_err = 0
    if args.task == "baselines":
        task_baselines(train, test, ev)
    elif args.task == "detect":
        n_err = task_detect(args, train, ev)
    elif args.task == "reframe":
        from cbt_copilot import reframe

        reframe.run_all(provider=args.provider, model=args.model or config.model_for(args.provider), n=args.n)
    elif args.task == "judge":
        from cbt_copilot import reframe

        reframe.judge_all()
    elif args.task == "safety":
        from cbt_copilot import safety

        safety.run_eval_screen(ev, provider=args.provider, model=args.model or config.model_for(args.provider))
    log(f"finished task={args.task} errors={n_err}")
    sys.exit(1 if n_err else 0)


if __name__ == "__main__":
    main()
