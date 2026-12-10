"""Technique showcase: ONE patient post through zero-shot, one-shot, few-shot, chain-of-thought and tree-of-thought,
with the template of each technique and the exact API request / response of every call.

Every LLM call in this project is an HTTP POST to an OpenAI-compatible Chat Completions endpoint
(`{base_url}/chat/completions`). Locally that is Ollama (`http://localhost:11434/v1`); the same JSON body works
against `https://api.openai.com/v1` or Gemini's OpenAI endpoint by changing `base_url`, the key and the model id.

The showcase calls go **live** (not from the cache) through the same code path as the experiments
(`methods.run_item` -> `llm.chat`), with `llm.record_api_calls()` capturing the wire-level request and response.
Each exchange is saved to `results/api_requests/<technique>.json` for the slides.
"""
from __future__ import annotations

import json
import re
import shlex
import textwrap

from . import config, llm, methods, prompts
from .data import DEFINITIONS, definitions_block
from .parsing import Prediction

API_DIR = config.RESULTS / "api_requests"
SHOWCASE_ID = 1007  # gold: Labeling ("My Stepdad is crazy") - short, non-crisis, and the techniques disagree on it

# technique key -> (method that implements it, display name, what the prompt adds)
TECHNIQUES = {
    "zero_shot": ("zero_shot", "Zero-shot", "role + 10 definitions + the post + JSON contract; no examples"),
    "one_shot": ("one_shot_knn", "One-shot", "+ ONE solved example (the most similar training post) before the post"),
    "few_shot": ("few_shot_knn", "Few-shot", f"+ {config.K_SHOT} solved examples (nearest training posts, most similar last)"),
    "cot": ("zero_shot_cot", "Chain-of-thought", "+ \"Let's think step by step\": reason first, JSON as the last line"),
    "tot": ("tree_of_thought", "Tree-of-thought",
            "1 propose call (<= 3 candidate distortions) + 1 evaluate call per branch (for/against, score 1-10), then select"),
}


# ----------------------------------------------------------------------------- templates (placeholders, from the real prompt code)
def _demo(i: int | str = "") -> dict:
    s = f"_{i}" if i != "" else ""
    return {"text": f"{{example{s}_speech}}", "distorted": True, "label": f"{{example{s}_label}}",
            "distorted_part": f"{{example{s}_evidence}}"}


SYSTEM_SHORT = (prompts.SYSTEM_CLASSIFIER.split("Cognitive distortion types:")[0] +
                "Cognitive distortion types:\n" + definitions_block().splitlines()[0] +
                "\n- … 9 more \"- {type}: {definition}\" lines\n\n" + prompts.NO_DISTORTION_DEF)


def template(technique: str) -> list[tuple[str, str]]:
    """[(label, text)] - the technique's prompt rendered with {placeholders} by the same functions the runs use."""
    sp = "{patient_speech}"
    if technique == "zero_shot":
        msgs = [("system", SYSTEM_SHORT)] + [(m["role"], m["content"]) for m in prompts.zero_shot(sp)[1:]]
    elif technique == "one_shot":
        msgs = [("system", "{same system prompt as zero-shot}")] + [
            (m["role"], m["content"]) for m in prompts.one_shot(sp, _demo())[1:]]
    elif technique == "few_shot":
        user = prompts.few_shot(sp, [_demo(i) for i in range(1, config.K_SHOT + 1)])[1]["content"]
        # keep examples 1 and K, collapse the middle ones
        user = re.sub(r"### Example 2\n.*?(?=### Example %d\n)" % config.K_SHOT,
                      f"### Example 2 … Example {config.K_SHOT - 1}: same format\n\n", user, flags=re.S)
        msgs = [("system", "{same system prompt as zero-shot}"), ("user", user)]
    elif technique == "cot":
        msgs = [("system", "{same system prompt as zero-shot}")] + [
            (m["role"], m["content"]) for m in prompts.zero_shot_cot(sp)[1:]]
    elif technique == "tot":
        prop = prompts.tot_propose(sp, config.TOT_MAX_PROPOSALS)[1]["content"]
        ev = prompts.tot_evaluate(sp, "Labeling", "{evidence}")[1]["content"]
        ev = ev.replace('"Labeling"', '"{candidate_type}"').replace(f"({DEFINITIONS['Labeling']})", "({definition})")
        msgs = [("system", "{same system prompt as zero-shot}"),
                ("user · call 1: PROPOSE (T = 0.7)", prop),
                (f"user · calls 2…: EVALUATE, one per branch incl. \"No Distortion\" (T = 0)", ev)]
    else:
        raise KeyError(technique)
    return msgs


def print_template(technique: str) -> None:
    for role, text in template(technique):
        print(f"[{role}]")
        print(text)
        print()


# ----------------------------------------------------------------------------- live run + recording
def run(technique: str, row: dict, ctx: methods.Context, provider: str, model: str) -> dict:
    """Run one technique on one post LIVE and record every HTTP exchange."""
    method = TECHNIQUES[technique][0]
    with llm.record_api_calls() as calls:
        pred = methods.run_item(method, row, ctx, provider, model)
    rec = {"technique": technique, "name": TECHNIQUES[technique][1], "method": method, "item_id": int(row["id"]),
           "gold": row["label"], "text": row["text"], "calls": calls, "prediction": pred.to_dict()}
    if technique == "tot":
        rec["tree"] = json.loads(pred.rationale)
    if technique in ("one_shot", "few_shot"):
        demos = methods.knn_demos(ctx, row["id"], k=1 if technique == "one_shot" else config.K_SHOT)
        rec["demo_labels"] = [d["label"] for d in demos]
    return rec


def save(rec: dict) -> None:
    API_DIR.mkdir(parents=True, exist_ok=True)
    (API_DIR / f"{rec['technique']}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False))


def load(technique: str) -> dict:
    return json.loads((API_DIR / f"{technique}.json").read_text())


# ----------------------------------------------------------------------------- printing
def _elide(s: str, keep: int) -> str:
    if len(s) <= keep:
        return s
    head, tail = s[: keep * 2 // 3], s[-keep // 3:]
    return f"{head} …[{len(s) - len(head) - len(tail):,} chars omitted]… {tail}"


def request_json(call: dict, keep: int | None = 400) -> str:
    """The JSON body that was POSTed, message contents shortened for display (full text in results/api_requests)."""
    body = dict(call["request_body"])
    if keep:
        body["messages"] = [{**m, "content": _elide(m["content"], keep)} for m in body["messages"]]
    return json.dumps(body, indent=2, ensure_ascii=False)


def response_json(call: dict) -> str:
    return json.dumps(call["response_body"], indent=2, ensure_ascii=False)


def print_exchange(call: dict, i: int | None = None, n: int | None = None, keep: int = 400) -> None:
    tag = f" {i}/{n}" if i else ""
    print(f"──────── API REQUEST{tag} ────────")
    print(f"{call['method']} {call['url']}")
    for k, v in call["headers"].items():
        print(f"{k}: {v}")
    print(request_json(call, keep))
    print(f"──────── API RESPONSE{tag} · HTTP {call['status']} · {call['latency_s']:.1f} s ────────")
    print(response_json(call))
    print()


def curl(call: dict) -> str:
    """Equivalent curl command (message contents shortened)."""
    body = json.loads(request_json(call, keep=60))
    return (f"curl {call['url']} \\\n  -H 'Content-Type: application/json' \\\n  -H 'Authorization: Bearer $API_KEY' \\\n"
            f"  -d {shlex.quote(json.dumps(body, ensure_ascii=False))}")


def python_sdk(call: dict, base_url: str) -> str:
    """The same request through the `openai` Python SDK, as llm.chat() sends it."""
    b = call["request_body"]
    extra = "".join(f",\n    {k}={v!r}" for k, v in b.items() if k not in ("model", "messages"))
    # dedent the template before filling it: the inserted `extra` lines would otherwise skew the common indent
    return textwrap.dedent("""\
        from openai import OpenAI
        client = OpenAI(base_url={base_url}, api_key="ollama")   # OpenAI: base_url=None, api_key=OPENAI_API_KEY
        resp = client.chat.completions.create(
            model={model},
            messages=[{{"role": "system", "content": SYSTEM_CLASSIFIER}},
                      {{"role": "user", "content": user_prompt}}]{extra},
        )
        answer = resp.choices[0].message.content          # the model's text (reasoning + JSON line)
        usage = resp.usage.prompt_tokens, resp.usage.completion_tokens""").format(
        base_url=repr(base_url), model=repr(b["model"]), extra=extra)


def summary_row(rec: dict) -> dict:
    p = Prediction.from_dict(rec["prediction"])
    calls = rec["calls"]
    u = [c["response_body"].get("usage", {}) for c in calls]
    return {"technique": rec["name"], "API calls": len(calls),
            "prompt tokens": sum(x.get("prompt_tokens", 0) for x in u),
            "completion tokens": sum(x.get("completion_tokens", 0) for x in u),
            "latency s": round(sum(c["latency_s"] for c in calls), 1),
            "distorted": p.distorted, "types": ", ".join(p.types) or "-",
            "correct type": p.primary == rec["gold"]}


def get(technique: str, row: dict, ctx: methods.Context, provider: str, model: str, live: bool = False) -> dict:
    """The recorded exchange (default), or a new live call when `live` is True or nothing is recorded yet.

    Local MLX inference is not bit-reproducible (prompt-prefix cache reuse), so on a borderline post some techniques
    can answer differently from run to run. Replaying the recorded exchange keeps the notebook's commentary in sync
    with its output; `live=True` (env SHOWCASE_LIVE=1) sends every request again and re-records it.
    """
    path = API_DIR / f"{technique}.json"
    if live or not path.exists():
        try:
            rec = run(technique, row, ctx, provider, model)
            if rec["prediction"]["raw"].startswith("ERROR"):
                raise RuntimeError(rec["prediction"]["raw"].splitlines()[0])
            save(rec)
            rec["live"] = True
            return rec
        except Exception as e:  # noqa: BLE001
            if not path.exists():
                raise
            print(f"(live call failed: {e!s:.120} - replaying the recorded exchange)")
    rec = load(technique)
    rec["live"] = False
    return rec


def recorded_at(rec: dict) -> str:
    import datetime as dt
    ts = rec["calls"][0]["response_body"].get("created")
    return dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M") if ts else "?"


def cached_answer(method: str, item_id: int, provider: str, model: str) -> dict | None:
    """What the cached 200-post experiment answered for the same post."""
    from .io import pred_path

    path = pred_path(provider, model, method)
    if not path.exists():
        return None
    for line in path.open():
        d = json.loads(line)
        if int(d["id"]) == int(item_id):
            return d
    return None


def _fmt_answer(d: dict) -> str:
    return ", ".join(d["types"]) if d["distorted"] and d["types"] else "not distorted"


def show(rec: dict, keep: int | None = 400, template_too: bool = True, provider: str = "", model: str = "") -> None:
    """Notebook display: template -> every API request/response -> parsed answer vs gold (and vs the cached run)."""
    if template_too:
        print("════════════════ TEMPLATE ════════════════")
        print_template(rec["technique"])
    n = len(rec["calls"])
    how = "sent live now" if rec.get("live") else f"recorded live on {recorded_at(rec)}, replayed from results/api_requests/{rec['technique']}.json"
    print(f"════════════════ {n} API CALL{'S' if n > 1 else ''} for item {rec['item_id']} ({how}) ════════════════")
    for i, c in enumerate(rec["calls"], 1):
        print_exchange(c, i, n, keep)
    p = rec["prediction"]
    ok = p["primary"] == rec["gold"]
    print(f"PARSED ANSWER → distorted={p['distorted']}, types={p['types']}   |   gold: {rec['gold']}   →   "
          f"{'✓ correct type' if ok else '✗ wrong type'}")
    if provider:
        c = cached_answer(rec["method"], rec["item_id"], provider, model)
        if c is not None:
            same = _fmt_answer(c) == _fmt_answer(p)
            print(f"cached {config.EVAL_N}-post run, same post: {_fmt_answer(c)}"
                  + ("  (same answer)" if same else "  (different: local inference is not bit-reproducible)"))
