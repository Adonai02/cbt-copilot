"""Prompting methods M0-M8 for distortion detection + classification. Each returns list[Prediction]."""
from __future__ import annotations

import hashlib
import json
import traceback
from collections import Counter
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import config, prompts
from .data import DEFINITIONS, DISTORTION_LABELS, NO_DISTORTION
from .embeddings import KNNRetriever, sbert_encode
from .llm import Usage, chat, run_parallel
from .parsing import UNPARSED, Prediction, extract_json, normalize_label, parse_detection, parse_score

METHODS = {
    "zero_shot": "M0 zero-shot",
    "one_shot_random": "M1a one-shot (random)",
    "one_shot_knn": "M2a one-shot (kNN)",
    "few_shot_random": "M1 few-shot (random)",
    "few_shot_knn": "M2 few-shot (kNN)",
    "zero_shot_cot": "M3 zero-shot CoT",
    "few_shot_cot_knn": "M4 few-shot CoT + kNN ⭐",
    "self_consistency": "M5 self-consistency",
    "tree_of_thought": "M6 tree-of-thought",
    "dot": "M7 Diagnosis-of-Thought",
    "dot_s1": "M7a DoT (S1 only)",
    "dot_s1s2": "M7b DoT (S1+S2)",
    "probe_guided_tot": "M8 probe-guided ToT ⭐",
}
PRIMARY_METHODS = ["zero_shot", "one_shot_random", "one_shot_knn", "few_shot_random", "few_shot_knn", "zero_shot_cot", "few_shot_cot_knn",
                   "self_consistency", "tree_of_thought", "dot", "probe_guided_tot"]
DOT_ABLATION = ["dot_s1", "dot_s1s2"]
CROSS_METHODS = ["zero_shot", "few_shot_cot_knn", "dot"]
BONUS_METHODS = {"few_shot_cot_knn", "probe_guided_tot", "last_layer_probe", "clinicalbert_probe"}


# ----------------------------------------------------------------------------- context
@dataclass
class Context:
    train: pd.DataFrame
    eval_df: pd.DataFrame
    knn: KNNRetriever
    eval_emb: dict[int, np.ndarray]
    probe_top: dict[int, list[str]] = field(default_factory=dict)

    def train_rows(self, idx) -> list[dict]:
        return [self.train.iloc[int(i)].to_dict() for i in idx]


def build_context(train: pd.DataFrame, eval_df: pd.DataFrame, probe_top: dict | None = None) -> Context:
    tr_emb = sbert_encode(train["text"].tolist(), tag="train")
    ev_emb = sbert_encode(eval_df["text"].tolist(), tag="eval")
    return Context(train=train, eval_df=eval_df, knn=KNNRetriever(tr_emb),
                   eval_emb={int(i): e for i, e in zip(eval_df["id"], ev_emb)}, probe_top=probe_top or {})


def stable_seed(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


def random_demos(ctx: Context, item_id: int, k: int = config.K_SHOT) -> list[dict]:
    rng = np.random.default_rng(stable_seed(config.SEED, item_id))
    return ctx.train_rows(rng.choice(len(ctx.train), size=k, replace=False))


def knn_demos(ctx: Context, item_id: int, k: int = config.K_SHOT) -> list[dict]:
    return ctx.train_rows(ctx.knn.topk(ctx.eval_emb[int(item_id)], k))


# ----------------------------------------------------------------------------- helpers
class Runner:
    """Per-item call helper: tracks usage and (optionally) a transcript for prompt screenshots."""

    def __init__(self, provider: str, model: str, method: str, item_id: int, trace: list | None = None):
        self.p, self.m, self.method, self.item_id = provider, model, method, item_id
        self.usage = Usage()
        self.trace = trace

    def __call__(self, messages, temperature=0.0, sample_idx=0, max_tokens=config.MAX_TOKENS) -> str:
        r = chat(messages, provider=self.p, model=self.m, temperature=temperature, sample_idx=sample_idx,
                 max_tokens=max_tokens, method=self.method, item_id=self.item_id)
        self.usage.add(r)
        if self.trace is not None:
            self.trace.append({"messages": messages, "output": r.text, "temperature": temperature, "sample_idx": sample_idx})
        return r.text

    def pred(self, parsed: dict, raw: str, rationale: str = "") -> Prediction:
        return Prediction(id=int(self.item_id), distorted=parsed["distorted"], types=parsed["types"],
                          primary=parsed["primary"], evidence=parsed.get("evidence", ""), rationale=rationale,
                          raw=raw, parse_ok=parsed["parse_ok"], method=self.method, provider=self.p,
                          model=self.m, usage=self.usage.to_dict())


def _reasoning_part(raw: str) -> str:
    """Text before the final JSON object (the CoT rationale)."""
    i = raw.rfind("{")
    return raw[:i].strip() if i > 0 else ""


def multi_turn(run: Runner, system: str, turns: list[str]) -> tuple[list[dict], list[str]]:
    messages = [{"role": "system", "content": system}]
    outs = []
    for t in turns:
        messages = messages + [{"role": "user", "content": t}]
        out = run(messages)
        messages = messages + [{"role": "assistant", "content": out}]
        outs.append(out)
    return messages, outs


def ask_json(run: Runner, messages, extraction: str = prompts.ANSWER_EXTRACTION, temperature: float = 0.0,
             sample_idx: int = 0) -> tuple[str, str]:
    """Call the model; if the answer contains no JSON object (e.g. reasoning cut off by the token limit), ask once
    more - with the model's own reasoning in context - for the JSON only (two-stage extraction, Kojima et al. 2022).
    Returns (raw text to store, text to parse)."""
    raw = run(messages, temperature=temperature, sample_idx=sample_idx)
    if extract_json(raw) is not None:
        return raw, raw
    follow = messages + [{"role": "assistant", "content": raw}, {"role": "user", "content": extraction}]
    ans = run(follow, temperature=0.0, sample_idx=sample_idx, max_tokens=300)
    return f"{raw}\n\n[answer extraction] {ans}", ans


# ----------------------------------------------------------------------------- per-item methods
def m_zero_shot(row, ctx, run: Runner) -> Prediction:
    raw, ans = ask_json(run, prompts.zero_shot(row["text"]))
    return run.pred(parse_detection(ans), raw)


def m_one_shot_random(row, ctx, run):
    raw, ans = ask_json(run, prompts.one_shot(row["text"], random_demos(ctx, row["id"], k=1)[0]))
    return run.pred(parse_detection(ans), raw)


def m_one_shot_knn(row, ctx, run):
    raw, ans = ask_json(run, prompts.one_shot(row["text"], knn_demos(ctx, row["id"], k=1)[0]))
    return run.pred(parse_detection(ans), raw)


def m_few_shot_random(row, ctx, run):
    raw, ans = ask_json(run, prompts.few_shot(row["text"], random_demos(ctx, row["id"])))
    return run.pred(parse_detection(ans), raw)


def m_few_shot_knn(row, ctx, run):
    raw, ans = ask_json(run, prompts.few_shot(row["text"], knn_demos(ctx, row["id"])))
    return run.pred(parse_detection(ans), raw)


def m_zero_shot_cot(row, ctx, run):
    raw, ans = ask_json(run, prompts.zero_shot_cot(row["text"]))
    return run.pred(parse_detection(ans), raw, _reasoning_part(raw))


def m_few_shot_cot_knn(row, ctx, run):
    raw, ans = ask_json(run, prompts.few_shot_cot(row["text"], knn_demos(ctx, row["id"])))
    return run.pred(parse_detection(ans), raw, _reasoning_part(raw))


def m_self_consistency(row, ctx, run):
    msgs = prompts.zero_shot_cot(row["text"])
    samples = []
    for i in range(config.SC_N):
        raw, ans = ask_json(run, msgs, temperature=config.SC_TEMPERATURE, sample_idx=i)
        samples.append((raw, parse_detection(ans)))
    votes = [p["distorted"] for _, p in samples]
    n_yes = sum(votes)
    distorted = n_yes > len(votes) - n_yes if n_yes != len(votes) - n_yes else votes[0]  # tie -> earliest sample
    agreeing = [p for _, p in samples if p["distorted"] == distorted]
    types: list[str] = []
    if distorted:
        prim = Counter(p["primary"] for p in agreeing if p["primary"] != NO_DISTORTION)
        if prim:
            best = max(prim.values())
            primary = next(p["primary"] for p in agreeing if prim.get(p["primary"]) == best)  # tie -> earliest
            all_types = Counter(t for p in agreeing for t in p["types"] if t != primary)
            types = [primary] + ([all_types.most_common(1)[0][0]] if all_types and all_types.most_common(1)[0][1] >= 2 else [])
    parsed = {"distorted": distorted, "types": types, "primary": types[0] if (distorted and types) else NO_DISTORTION,
              "evidence": next((p["evidence"] for p in agreeing if p["evidence"]), ""),
              "parse_ok": all(p["parse_ok"] for _, p in samples)}
    rationale = json.dumps([{"distorted": p["distorted"], "types": p["types"]} for _, p in samples])
    return run.pred(parsed, samples[0][0], rationale)


def _tot_search(row, run: Runner, branches: list[dict], proposal_raw: str = "") -> Prediction:
    """Evaluate each branch (T=0), keep score >= threshold, select best (+2nd type within margin)."""
    branches = branches + [{"type": NO_DISTORTION, "evidence": ""}]
    evaluated = []
    for b in branches:
        raw, ans = ask_json(run, prompts.tot_evaluate(row["text"], b["type"], b.get("evidence", "")),
                            prompts.SCORE_EXTRACTION)
        s = parse_score(ans)
        evaluated.append({**b, "score": s, "argument": _reasoning_part(raw) or raw})
    ok = all(e["score"] is not None for e in evaluated)
    ranked = sorted([e for e in evaluated if e["score"] is not None], key=lambda e: -e["score"])  # stable: proposal order breaks ties
    passing = [e for e in ranked if e["score"] >= config.TOT_THRESHOLD]
    if not passing or passing[0]["type"] == NO_DISTORTION:
        distorted, types, evidence = False, [], ""
    else:
        best = passing[0]
        distorted, types, evidence = True, [best["type"]], best.get("evidence", "")
        second = [e for e in passing[1:] if e["type"] != NO_DISTORTION
                  and best["score"] - e["score"] <= config.TOT_SECOND_TYPE_MARGIN]
        if second:
            types.append(second[0]["type"])
    tree = {"proposal_raw": proposal_raw, "branches": evaluated, "threshold": config.TOT_THRESHOLD,
            "selected": types if distorted else [NO_DISTORTION]}
    parsed = {"distorted": distorted, "types": types, "primary": types[0] if distorted else NO_DISTORTION,
              "evidence": evidence, "parse_ok": ok}
    return run.pred(parsed, json.dumps(evaluated, ensure_ascii=False), json.dumps(tree, ensure_ascii=False))


def m_tree_of_thought(row, ctx, run):
    raw, ans = ask_json(run, prompts.tot_propose(row["text"], config.TOT_MAX_PROPOSALS), prompts.PROPOSAL_EXTRACTION,
                        temperature=config.TOT_PROPOSE_TEMPERATURE)
    obj = extract_json(ans) or {}
    branches, seen = [], set()
    for c in obj.get("candidates", []) or []:
        if not isinstance(c, dict):
            continue
        t = normalize_label(c.get("type"))
        if t in DISTORTION_LABELS and t not in seen:
            seen.add(t)
            branches.append({"type": t, "evidence": str(c.get("evidence") or "")})
    return _tot_search(row, run, branches[:config.TOT_MAX_PROPOSALS], raw)


def m_probe_guided_tot(row, ctx, run):
    top = ctx.probe_top.get(int(row["id"]))
    if top is None:
        raise RuntimeError("probe_top missing - run the last-layer probe first (baselines.probe_topk)")
    branches = [{"type": t, "evidence": ""} for t in top if t != NO_DISTORTION][:config.TOT_MAX_PROPOSALS]
    return _tot_search(row, run, branches, proposal_raw=f"probe top-3: {top}")


def _m_dot(variant):
    def f(row, ctx, run):
        msgs, outs = multi_turn(run, prompts.DOT_SYSTEM, prompts.dot_turns(row["text"], variant))
        raw = ans = outs[-1]
        if extract_json(raw) is None:  # two-stage answer extraction, as in ask_json
            ans = run(msgs + [{"role": "user", "content": prompts.ANSWER_EXTRACTION}], max_tokens=300)
            raw = f"{raw}\n\n[answer extraction] {ans}"
        return run.pred(parse_detection(ans), raw, json.dumps(outs[:-1], ensure_ascii=False))
    return f


ITEM_FNS = {
    "zero_shot": m_zero_shot,
    "one_shot_random": m_one_shot_random,
    "one_shot_knn": m_one_shot_knn,
    "few_shot_random": m_few_shot_random,
    "few_shot_knn": m_few_shot_knn,
    "zero_shot_cot": m_zero_shot_cot,
    "few_shot_cot_knn": m_few_shot_cot_knn,
    "self_consistency": m_self_consistency,
    "tree_of_thought": m_tree_of_thought,
    "dot": _m_dot("dot"),
    "dot_s1": _m_dot("dot_s1"),
    "dot_s1s2": _m_dot("dot_s1s2"),
    "probe_guided_tot": m_probe_guided_tot,
}


def run_item(method: str, row: dict, ctx: Context, provider: str, model: str, trace: list | None = None) -> Prediction:
    run = Runner(provider, model, method, int(row["id"]), trace)
    try:
        return ITEM_FNS[method](row, ctx, run)
    except Exception as e:  # keep long runs alive; the cache makes a rerun resume where it failed
        return Prediction(id=int(row["id"]), distorted=False, types=[], primary=UNPARSED, raw=f"ERROR: {e!r}\n{traceback.format_exc()}",
                          parse_ok=False, method=method, provider=provider, model=model, usage=run.usage.to_dict())


def run_method(method: str, ctx: Context, provider: str, model: str, workers: int | None = None) -> list[Prediction]:
    rows = ctx.eval_df.to_dict("records")
    return run_parallel(lambda r: run_item(method, r, ctx, provider, model), rows, provider=provider,
                        desc=f"{method} [{provider}:{model}]", workers=workers)


def example_transcript(method: str, row: dict, ctx: Context, provider: str, model: str) -> tuple[list[dict], Prediction]:
    """Re-run one item (cache hit) recording every call - used for results/prompts/{method}.md."""
    trace: list[dict] = []
    pred = run_item(method, row, ctx, provider, model, trace)
    return trace, pred
