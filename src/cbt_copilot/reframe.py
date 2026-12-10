"""Reframing stage (Sharma et al. 2023): strategies R0-R3, blind LLM-as-judge, readability, end-to-end demo."""
from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd

from . import config, prompts
from .data import DEFINITIONS, load_reframing, reframe_split
from .embeddings import KNNRetriever, sbert_encode
from .llm import Usage, chat
from .parsing import extract_json
from .prompts import JUDGE_ATTRIBUTES

STRATEGIES = {
    "zero_shot": "R0 zero-shot",
    "few_shot_knn": "R1 few-shot kNN",
    "dot_guided": "R2 DoT-guided",
    "dot_knn": "R3 DoT + kNN ★",
}
EXPERT = "expert_reference"
SYSTEM_NAMES = {**STRATEGIES, EXPERT: "Expert reference (human)"}

REFRAMES_PATH = config.REFRAME_DIR / "reframes.csv"
SCORES_PATH = config.REFRAME_DIR / "reframe_scores.csv"


def _query(row) -> str:
    return f"{row['situation']} {row['thought']}"


class ReframeData:
    def __init__(self):
        self.all = load_reframing()
        self.eval, self.pool = reframe_split(self.all)
        self.pool_emb = sbert_encode([_query(r) for r in self.pool.to_dict("records")], tag="reframe_pool")
        self.knn = KNNRetriever(self.pool_emb)

    def demos(self, situation: str, thought: str, k: int = config.REFRAME_K) -> list[dict]:
        q = sbert_encode([f"{situation} {thought}"], tag="reframe_q")[0]
        return [self.pool.iloc[int(i)].to_dict() for i in self.knn.topk(q, k)]


def parse_reframe(raw: str) -> tuple[str, str]:
    """-> (reframe, thinking traps) from 'Thinking traps: ...\\nReframe: ...' or a bare reframe."""
    traps = ""
    m = re.search(r"thinking traps?\s*:\s*(.+)", raw, re.I)
    if m:
        traps = m.group(1).strip().splitlines()[0].strip(" *")
    m = re.search(r"reframe\s*:\s*(.+)", raw, re.I | re.S)
    text = m.group(1) if m else raw
    text = text.strip().strip("*").strip().strip('"').strip()
    return text, traps


def generate(row: dict, strategy: str, rd: ReframeData, provider: str, model: str, trace: list | None = None) -> dict:
    usage = Usage()
    tag = f"reframe_{strategy}"

    def call(msgs):
        r = chat(msgs, provider=provider, model=model, method=tag, item_id=row["rid"])
        usage.add(r)
        if trace is not None:
            trace.append({"messages": msgs, "output": r.text, "temperature": 0.0, "sample_idx": 0})
        return r.text

    sit, th = row["situation"], row["thought"]
    transcript: list[str] = []
    if strategy == "zero_shot":
        raw = call(prompts.reframe_zero_shot(sit, th))
    elif strategy == "few_shot_knn":
        raw = call(prompts.reframe_few_shot(sit, th, rd.demos(sit, th)))
    elif strategy in ("dot_guided", "dot_knn"):
        demos = rd.demos(sit, th) if strategy == "dot_knn" else None
        msgs = [{"role": "system", "content": prompts.REFRAME_DOT_SYSTEM}]
        for turn in prompts.reframe_dot_turns(sit, th, demos):
            msgs = msgs + [{"role": "user", "content": turn}]
            out = call(msgs)
            msgs = msgs + [{"role": "assistant", "content": out}]
            transcript.append(out)
        raw = transcript[-1]
    else:
        raise ValueError(strategy)
    reframe, traps = parse_reframe(raw)
    return {"rid": row["rid"], "strategy": strategy, "reframe": reframe, "traps": traps, "raw": raw,
            "dot_analysis": json.dumps(transcript[:-1], ensure_ascii=False) if transcript else "",
            **{f"usage_{k}": v for k, v in usage.to_dict().items()}, "provider": provider, "model": model}


def run_all(provider: str, model: str, n: int | None = None) -> pd.DataFrame:
    from tqdm.auto import tqdm

    rd = ReframeData()
    ev = rd.eval if not n else rd.eval.head(n)
    rows = []
    for strategy in STRATEGIES:
        for row in tqdm(ev.to_dict("records"), desc=f"reframe {strategy}", leave=False):
            rows.append(generate(row, strategy, rd, provider, model))
    df = pd.DataFrame(rows)
    df.to_csv(REFRAMES_PATH, index=False)
    return df


# ----------------------------------------------------------------------------- judge
def _readability(text: str) -> float:
    import textstat

    return float(textstat.flesch_reading_ease(text))


def judge_one(situation, thought, reframe, provider, model) -> tuple[dict, str]:
    r = chat(prompts.judge(situation, thought, reframe), provider=provider, model=model, max_tokens=300,
             method="judge", item_id=None)
    obj = extract_json(r.text) or {}
    scores = {}
    for k in JUDGE_ATTRIBUTES:
        v = obj.get(k)
        try:
            scores[k] = float(min(max(float(v), 1), 5))
        except (TypeError, ValueError):
            scores[k] = np.nan
    return scores, r.text


def candidates(rd: ReframeData, reframes: pd.DataFrame) -> pd.DataFrame:
    """All systems to score per item: R0-R3 + the expert reference reframe (judge calibration)."""
    exp = rd.eval[["rid", "reframe"]].assign(strategy=EXPERT)
    gen = reframes[["rid", "strategy", "reframe"]]
    return pd.concat([gen, exp], ignore_index=True)


def judge_all(judges: list[tuple[str, str]] | None = None) -> pd.DataFrame:
    """Blind (no system names) and shuffled (seeded random order per item) 1-5 scoring + Flesch readability."""
    from tqdm.auto import tqdm

    judges = judges or config.judge_models()
    rd = ReframeData()
    reframes = pd.read_csv(REFRAMES_PATH)
    cand = candidates(rd, reframes)
    ev = rd.eval.set_index("rid")
    rng = np.random.default_rng(config.SEED)
    rows = []
    for rid, grp in cand.groupby("rid", sort=True):
        grp = grp.iloc[rng.permutation(len(grp))]  # shuffled presentation order
        sit, th = ev.loc[rid, "situation"], ev.loc[rid, "thought"]
        for _, c in grp.iterrows():
            rows.append({"rid": rid, "system": c["strategy"], "judge": "textstat", "attribute": "readability_flesch",
                         "score": _readability(str(c["reframe"]))})
    for prov, mdl in judges:
        for rid, grp in tqdm(list(cand.groupby("rid", sort=True)), desc=f"judge {prov}:{mdl}", leave=False):
            grp = grp.iloc[rng.permutation(len(grp))]
            sit, th = ev.loc[rid, "situation"], ev.loc[rid, "thought"]
            for _, c in grp.iterrows():
                scores, _raw = judge_one(sit, th, str(c["reframe"]), prov, mdl)
                for k, v in scores.items():
                    rows.append({"rid": rid, "system": c["strategy"], "judge": f"{prov}:{mdl}", "attribute": k, "score": v})
    df = pd.DataFrame(rows)
    df.to_csv(SCORES_PATH, index=False)
    return df


def score_table(scores: pd.DataFrame) -> pd.DataFrame:
    """Mean score per judge x system x attribute (wide)."""
    t = scores.groupby(["judge", "system", "attribute"])["score"].mean().unstack("attribute")
    return t


# ----------------------------------------------------------------------------- end-to-end
E2E_TASK = (
    "A patient wrote the message below. An automatic CBT assistant detected the thinking trap "
    '"{trap}" ({definition}) in this part: "{evidence}".\n\n'
    "Message:\n\"\"\"\n{speech}\n\"\"\"\n\n"
    "Here are reframes written by mental-health experts for similar thoughts:\n\n{demos}\n\n"
    "Write a 2-4 sentence reframe of the distorted thought that explicitly addresses this thinking trap and is "
    "empathetic, realistic (not toxic positivity), specific and actionable. Write it in the first person, as the "
    "patient's own new, more balanced thought. Output only the reframe."
)


def reframe_detected(speech: str, trap: str, evidence: str, rd: ReframeData, provider: str, model: str) -> tuple[list[dict], str]:
    demos = rd.demos(speech[:500], evidence)
    demo_txt = "\n\n".join(
        f"### Example {i}\nSituation: {d['situation']}\nNegative thought: {d['thought']}\nReframe: {d['reframe']}"
        for i, d in enumerate(demos, 1))
    msgs = [{"role": "system", "content": prompts.REFRAME_SYSTEM},
            {"role": "user", "content": E2E_TASK.format(trap=trap, definition=DEFINITIONS.get(trap, ""),
                                                        evidence=evidence, speech=speech, demos=demo_txt)}]
    r = chat(msgs, provider=provider, model=model, method="e2e_reframe")
    return msgs, parse_reframe(r.text)[0]
