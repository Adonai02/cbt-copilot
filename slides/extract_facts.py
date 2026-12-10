"""results/ -> slides/build/facts.json : every number and quote the deck shows.

Run with the project venv:  .venv/bin/python slides/extract_facts.py
The deck script (build_deck.js) reads only facts.json, so no result number is hard-coded there.
Paper reference numbers live in REFS (with their citation), not in results/.
"""
from __future__ import annotations

import ast
import json
import os
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = ROOT / "slides" / "build" / "facts.json"
PRIMARY = "qwen3.6:35b-mlx"
SMALL = "gemma3:4b"

# Paper numbers (PLAN_CODE.md §1a-1d), quoted with their source; never from our runs.
REFS = {
    "sf_svm_f1": {"v": "0.79", "src": "Shreevastava & Foltz 2021, S-BERT + SVM"},
    "sf_type_max": {"v": "0.30", "src": "Shreevastava & Foltz 2021, best type weighted F1"},
    "human_type_agree": {"v": "33.7%", "src": "Shreevastava & Foltz 2021"},
    "human_det_agree": {"v": "61%", "src": "Shreevastava & Foltz 2021"},
    "dot_gpt4_f1": {"v": "0.83", "src": "Chen, Lu & Wang 2023, GPT-4 (83.04)"},
    "dot_gpt4_dot_wf1": {"v": "0.346", "src": "Chen, Lu & Wang 2023, GPT-4 + DoT (34.64)"},
    "dot_chatgpt_ablation": {"src": "Chen, Lu & Wang 2023, Table 3 (ChatGPT, mean of 5 runs)",
                             "rows": [["+S1", 79.62, 18.72], ["+S1+S2", 80.70, 20.11], ["+S1+S2+S3", 81.19, 22.25]]},
    "lrec_kappa": {"v": "0.78", "src": "Sharma, Agarwal & Sirts, LREC 2026 (Fleiss κ, GPT-4 re-annotation)"},
}

CODES = {  # method key -> short code used on slides
    "sbert_svm": "B1", "last_layer_probe": "B2", "clinicalbert_probe": "B3", "zero_shot": "M0", "one_shot_random": "M1a", "one_shot_knn": "M2a",
    "few_shot_random": "M1",
    "few_shot_knn": "M2", "zero_shot_cot": "M3", "few_shot_cot_knn": "M4", "self_consistency": "M5",
    "tree_of_thought": "M6", "dot": "M7", "dot_s1": "M7a", "dot_s1s2": "M7b", "probe_guided_tot": "M8",
}
MAIN_ROWS = ["sbert_svm", "last_layer_probe", "clinicalbert_probe", "zero_shot", "one_shot_random", "one_shot_knn", "few_shot_random", "few_shot_knn", "zero_shot_cot",
             "few_shot_cot_knn", "self_consistency", "tree_of_thought", "dot", "probe_guided_tot"]
FAMILY = {"sbert_svm": "base", "last_layer_probe": "bonus", "clinicalbert_probe": "bonus", "zero_shot": "icl", "one_shot_random": "icl",
          "one_shot_knn": "icl", "few_shot_random": "icl",
          "few_shot_knn": "icl", "zero_shot_cot": "reason", "few_shot_cot_knn": "bonus",
          "self_consistency": "reason", "tree_of_thought": "reason", "dot": "reason", "dot_s1": "reason",
          "dot_s1s2": "reason", "probe_guided_tot": "bonus"}


def r3(x: float) -> str:
    return f"{x:.3f}"


def r2(x: float) -> str:
    return f"{x:.2f}"


def signed(x: float, nd: int = 3) -> str:
    s = f"{x:+.{nd}f}"
    return s.replace("-", "−")


def trim_words(s: str, n: int = 40) -> str:
    w = s.split()
    return s if len(w) <= n else " ".join(w[:n]).rstrip(",;:.") + " …"


# ----------------------------------------------------------------------------- metrics
m = pd.read_csv(RES / "metrics_summary.csv")


def row(model: str, method: str, task: str, metric: str) -> pd.Series:
    sel = m[(m.model.str.startswith(model.split("+")[0])) & (m.method == method) & (m.task == task) & (m.metric == metric)]
    assert len(sel) == 1, (model, method, task, metric, len(sel))
    return sel.iloc[0]


def model_of(method: str) -> str:
    return {"sbert_svm": "all-MiniLM-L6-v2", "last_layer_probe": "Qwen2.5-1.5B-Instruct",
            "clinicalbert_probe": "Bio_ClinicalBERT"}.get(method, PRIMARY)


methods = {}
for key, code in CODES.items():
    mod = model_of(key)
    df1 = row(mod, key, "detection", "f1")
    wf = row(mod, key, "classification", "weighted_f1")
    tok = df1.avg_in_tokens + df1.avg_out_tokens
    d = {
        "key": key, "code": code, "name": df1.method_name, "family": FAMILY[key], "bonus": bool(df1.bonus),
        "n": int(df1.n),
        "det_f1": r3(df1.value), "det_ci": f"[{r2(df1.ci_low)}, {r2(df1.ci_high)}]",
        "wf1": r3(wf.value), "wf1_ci": f"[{r2(wf.ci_low)}, {r2(wf.ci_high)}]",
        "prec": r2(row(mod, key, "detection", "precision").value),
        "rec": r2(row(mod, key, "detection", "recall").value),
        "acc": r3(row(mod, key, "detection", "accuracy").value),
        "top2": r3(row(mod, key, "classification", "top2_accuracy").value),
        "calls": f"{df1.avg_calls:.1f}".rstrip("0").rstrip(".") if df1.avg_calls else "0",
        "tokens": f"{int(tok):,}" if tok else "0",  # floor, as in RESULTS.md
        "mult": (f"{df1.token_multiplier_vs_zero_shot:.1f}×" if pd.notna(df1.token_multiplier_vs_zero_shot) else "–"),
        "_det": float(df1.value), "_wf1": float(wf.value), "_mult": float(df1.token_multiplier_vs_zero_shot or 0),
    }
    methods[key] = d

z = methods["zero_shot"]
for d in methods.values():
    d["d_det"] = signed(d["_det"] - z["_det"])
    d["d_wf1"] = signed(d["_wf1"] - z["_wf1"])
knn_vs_rand = {"d_det": signed(methods["few_shot_knn"]["_det"] - methods["few_shot_random"]["_det"]),
               "d_wf1": signed(methods["few_shot_knn"]["_wf1"] - methods["few_shot_random"]["_wf1"])}

cross = {}
for mod in (SMALL, PRIMARY):
    for key in ("zero_shot", "few_shot_cot_knn", "dot"):
        cross[f"{mod}|{key}"] = {"det": r2(row(mod, key, "detection", "f1").value),
                                 "rec": r2(row(mod, key, "detection", "recall").value),
                                 "wf1": r3(row(mod, key, "classification", "weighted_f1").value)}
small_det = sorted(float(cross[f"{SMALL}|{k}"]["det"]) for k in ("zero_shot", "few_shot_cot_knn", "dot"))
small_rec = sorted(float(cross[f"{SMALL}|{k}"]["rec"]) for k in ("zero_shot", "few_shot_cot_knn", "dot"))
small_wf1 = sorted(float(cross[f"{SMALL}|{k}"]["wf1"]) for k in ("zero_shot", "few_shot_cot_knn", "dot"))
big_wf1 = sorted(float(cross[f"{PRIMARY}|{k}"]["wf1"]) for k in ("zero_shot", "few_shot_cot_knn", "dot"))
cross_summary = {"small_det": f"{small_det[0]:.2f}–{small_det[-1]:.2f}", "small_rec_min": f"{small_rec[0]:.2f}",
                 "small_wf1": f"{small_wf1[0]:.2f}–{small_wf1[-1]:.2f}", "big_wf1": f"{big_wf1[0]:.2f}–{big_wf1[-1]:.2f}"}

# ----------------------------------------------------------------------------- probe
lp = pd.read_csv(RES / "probe" / "layerwise_probe.csv")
cl = lp[lp.task == "classification"].sort_values("layer")
peak = cl.loc[cl.f1.idxmax()]
last = cl.iloc[-1]
probe = {"peak_layer": int(peak.layer), "peak_wf1": r3(peak.f1), "last_layer": int(last.layer),
         "last_wf1": r3(last.f1), "layers": [int(x) for x in cl.layer]}
# B3: the lecture recipe on both layers (notebook §7 saves this table)
cb = pd.read_csv(RES / "probe" / "clinicalbert_layers.csv").set_index("layer")
cb_det = [c for c in cb.columns if c.startswith("detection F1 (eval")][0]
b3_layers = {("last" if k.startswith("last") else "second_to_last"):
             {"det_f1": r3(r[cb_det]), "wf1": r3(r["type weighted F1 (eval)"])} for k, r in cb.iterrows()}

# ----------------------------------------------------------------------------- safety
es = pd.read_csv(RES / "safety" / "eval_screen.csv")
esc = int((es.risk != "none").sum())
safety = {"n": len(es), "escalated": esc, "pct": f"{100 * esc / len(es):.0f}%",
          "regex": int(es.regex_hits.notna().sum()), "llm": int((es.llm_risk != "none").sum())}
demo = pd.read_csv(RES / "safety" / "safety_demo.csv")
safety["demo"] = demo[["text", "expected", "risk", "action"]].to_dict("records")
src = (ROOT / "src" / "cbt_copilot" / "safety.py").read_text()
msg = re.search(r"ESCALATION_MESSAGE = \((.*?)\)\n", src, re.S).group(1)
safety["message"] = "".join(ast.literal_eval(f"[{','.join(l.strip() for l in msg.strip().splitlines())}]"))

# ----------------------------------------------------------------------------- reframing judges
rs = pd.read_csv(RES / "reframe" / "reframe_scores.csv")
judges = {}
for jg, g in rs[rs.attribute != "readability_flesch"].groupby("judge"):
    means = g.groupby("system").score.mean()
    llm = means.drop("expert_reference")
    judges[jg.split(":", 1)[1]] = {"expert": r2(means["expert_reference"]), "best": r2(llm.max()),
                                   "best_strategy": llm.idxmax()}
fl = rs[rs.attribute == "readability_flesch"].groupby("system").score.mean()
flesch = {"expert": f"{fl['expert_reference']:.1f}", "llm_min": f"{fl.drop('expert_reference').min():.0f}",
          "llm_max": f"{fl.drop('expert_reference').max():.0f}"}
reframe_n = int(rs.rid.nunique())

# ----------------------------------------------------------------------------- prompt files
def prompt_file(key: str) -> str:
    return (RES / "prompts" / f"{key}.md").read_text()


def header(key: str) -> dict:
    t = prompt_file(key)
    d = re.search(r"distorted=`(\w+)`, types=`(\[.*?\])`", t)
    return {"title": t.splitlines()[0].lstrip("# ").strip(), "calls": int(re.search(r"calls: (\d+)", t).group(1)),
            "distorted": d.group(1) == "True", "types": ast.literal_eval(d.group(2))}


def block(text: str, tag: str, nth: int = 0) -> str:
    parts = re.findall(rf"\*\*\[{tag}\]\*\*\s*```text\n(.*?)```", text, re.S)
    return parts[nth].strip()


zs = prompt_file("zero_shot")
sys0 = block(zs, "system")
defs = re.findall(r"^- ([^:]+): (.+)$", sys0, re.M)
assert len(defs) == 10, defs
no_dist = re.search(r"^No Distortion: (.+)$", sys0, re.M).group(1)
item19 = re.search(r'"""\n(.*?)\n"""', block(zs, "user"), re.S).group(1)
gold19 = re.search(r"gold label: \*\*(.+?)\*\*", zs).group(1)
json_contract = re.search(r'^\{"distorted".*$', block(zs, "user"), re.M).group(0)
item19_preds = {k: header(k) for k in ["zero_shot", "one_shot_random", "one_shot_knn", "few_shot_random", "few_shot_knn", "zero_shot_cot",
                                      "few_shot_cot_knn", "self_consistency", "tree_of_thought", "dot",
                                      "dot_s1", "dot_s1s2", "probe_guided_tot"]}
for k, v in item19_preds.items():
    v["code"] = CODES[k]

# M4 demo with a distorted rationale (the first demos are No Distortion)
cot = block(prompt_file("few_shot_cot_knn"), "user")
demos = re.split(r"^### Example \d+\n", cot, flags=re.M)[1:]
demo = next(d for d in demos if "Key evidence" in d)
speech = re.search(r'"""\n(.*?)\n"""', demo, re.S).group(1)
reason = re.search(r"^Reasoning: (.*)$", demo, re.M).group(1)
ev = re.search(r'Key evidence: "(.*?)"\. This matches (.+?): (.+)$', reason)
dem_json = json.loads(re.search(r'^\{"distorted".*$', demo, re.M).group(0))
cot_demo = {"speech": trim_words(speech, 30), "evidence": trim_words(ev.group(1), 14), "label": ev.group(2),
            "definition": ev.group(3), "types": dem_json["types"]}

# DoT: stage questions verbatim (shortened with …), and short verbatim excerpts of the model's answers.
dot = prompt_file("dot")
dot_plain = dot.replace("**", "").replace("*", "")
DOT_EXCERPTS = [  # each must occur verbatim in results/prompts/dot.md (after removing markdown emphasis)
    "feels a sense of disconnection from their past self.",
    "Because they feel different, they conclude they are different (or have lost who they were).",
    "a cognitive mode that prioritizes subjective emotional and physical sensations over objective reality",
]
for e in DOT_EXCERPTS:
    assert e in dot_plain, e
dot_final = block(dot, "model output", 3).splitlines()
dot_info = {
    "q1": "What is the situation? … What is the patient thinking or imagining?",
    "q2": "What makes the patient think the thought is true or is not true? …",
    "q3": "Why does the patient come up with such reasoning process? What's the underlying cognition mode?",
    "a": DOT_EXCERPTS, "final_yes": dot_final[0], "final_types": dot_final[1],
    "q_full": [re.search(rf"^{i}\. (.+)$", dot, re.M).group(1) for i in (1, 2, 3)],
}
assert dot_info["q_full"][0].startswith("what is the situation?")
tot = prompt_file("tree_of_thought")
tot_info = {"propose": re.search(r"^Tree-of-thought step 1 \(PROPOSE\)\. (.+)$", tot, re.M).group(1),
            "propose_out": re.search(r"^Output ONLY JSON: (.+)$", tot, re.M).group(1),
            "evaluate": re.search(r"^Tree-of-thought step 2 \(EVALUATE\)\. (.+)$", tot, re.M).group(1),
            "evaluate_out": re.search(r"^Write the rating as the LAST line, as JSON: (.+)$", tot, re.M).group(1)}

# ----------------------------------------------------------------------------- technique showcase (live API exchanges)
SHOW_TECH = {"zero_shot": "zero_shot", "one_shot": "one_shot_knn", "few_shot": "few_shot_knn", "cot": "zero_shot_cot",
             "tot": "tree_of_thought"}


def show_call(c: dict) -> dict:
    body, resp = c["request_body"], c["response_body"]
    ch = resp["choices"][0]
    return {"url": c["url"], "method": c["method"], "status": c["status"], "latency": f"{c['latency_s']:.1f}",
            "params": {k: v for k, v in body.items() if k != "messages"},
            "messages": [[m["role"], m["content"]] for m in body["messages"]],
            "resp_id": resp.get("id"), "resp_object": resp.get("object"), "resp_model": resp.get("model"),
            "content": ch["message"]["content"], "finish": ch.get("finish_reason"),
            "prompt_tokens": resp["usage"]["prompt_tokens"], "completion_tokens": resp["usage"]["completion_tokens"]}


CODE_W = 50  # characters per line in the slide code cards (Courier New 13 pt)


def pieces(content: str, *subs: str, trims: dict | None = None) -> str:
    """Join verbatim fragments of a message with ' … '. Each fragment must occur in the message."""
    out = []
    for sub in subs:
        assert sub in content, f"not verbatim in the request: {sub[:60]!r}"
        out.append(sub)
    return " … ".join(out) + " …"


def words(s: str, n: int) -> str:
    return " ".join(s.split()[:n])


def user_fragment(content: str, t: str) -> str:
    q = re.findall(r'Patient speech:\n"""\n(.*?)\n"""', content, re.S)
    head = 'Patient speech:\n"""\n' + words(q[-1], 8)
    ask = "Does this speech contain a cognitive distortion?"
    if t == "zero_shot":
        return pieces(content, head, ask, "Answer with ONLY the JSON line.")
    if t == "cot":
        return pieces(content, head, ask, "Let's think step by step.")
    if t in ("one_shot", "few_shot"):
        intro = content.split("\n\n")[0]
        demo1 = '### Example 1\nPatient speech:\n"""\n' + words(q[0], 5)
        ans1 = re.search(r"Answer:\n(\{.*?\})\n", content).group(1)
        last = f"### Example {len(q) - 1}" if t == "few_shot" else None
        now = "### Now analyze this speech\n" + head
        frags = [intro, demo1, "Answer:\n" + ans1] + ([last] if last else []) + [now, "Answer with ONLY the JSON line."]
        return pieces(content, *frags)
    if t == "tot_propose":
        return pieces(content, head, "Tree-of-thought step 1 (PROPOSE). Propose up to 3 DIFFERENT candidate cognitive distortions",
                      'Output ONLY JSON: {"candidates": [{"type": ')
    if t == "tot_evaluate":
        hyp = re.search(r'^(Hypothesis: the dominant cognitive distortion in the speech is "[^"]+"|Hypothesis: the speech contains NO cognitive distortion)', content, re.M).group(1)
        return pieces(content, head, hyp, "Tree-of-thought step 2 (EVALUATE). Using ONLY the text, argue briefly FOR the hypothesis, then AGAINST it",
                      'Write the rating as the LAST line, as JSON: {"score": <integer 1-10>}')
    raise KeyError(t)


def jwrap(prefix: str, value, indent: str, last: str = ",") -> list[str]:
    import textwrap
    text = prefix + json.dumps(value, ensure_ascii=False) + last
    return textwrap.wrap(text, CODE_W, initial_indent=indent, subsequent_indent=indent + " ", break_long_words=True,
                         break_on_hyphens=False, drop_whitespace=True)


def req_lines(call: dict, t: str) -> list[str]:
    """The POSTed JSON body, compact: key order as sent, message contents cut to verbatim fragments, the sampling
    parameters on one line (the API slide shows all of them)."""
    b = call["request_body"]
    msgs = b["messages"]
    out = ["{" + f'"model": {json.dumps(b["model"])},', ' "messages": [']
    for i, m in enumerate(msgs):
        if m["role"] == "system":
            frag = pieces(m["content"], words(m["content"], 6))
        else:
            kind = t if t != "tot" else ("tot_propose" if "PROPOSE" in m["content"] else "tot_evaluate")
            frag = user_fragment(m["content"], kind)
        out += jwrap(f'{{"role": "{m["role"]}", "content": ', frag, "  ", "}" + ("," if i < len(msgs) - 1 else "],"))
    out.append(f' "temperature": {json.dumps(b["temperature"])}, "seed": {json.dumps(b["seed"])}, …}}')
    return out


def resp_lines(content: str, t: str) -> list[str]:
    """choices[0].message.content: JSON answers verbatim (long evidence cut), reasoning cut to its first sentences."""
    import textwrap
    dec = json.JSONDecoder()
    for i in [k for k, ch in enumerate(content) if ch == "{"][::-1]:  # outermost final JSON object
        try:
            obj, end = dec.raw_decode(content[i:])
        except json.JSONDecodeError:
            continue
        if not content[i + end:].strip().strip("`").strip():
            break
    reasoning = content[:i].replace("```json", "").strip().rstrip("`").strip()
    if "evidence" in obj and len(obj["evidence"].split()) > 9:
        obj["evidence"] = words(obj["evidence"], 9) + " …"
    if "candidates" in obj:
        obj["candidates"] = [{"type": c["type"], "evidence": words(c["evidence"], 4) + " …"} for c in obj["candidates"]]
    out = []
    if reasoning and t != "tot_propose":
        clean = re.sub(r"\*\*", "", reasoning)
        sents = re.split(r"(?<=[.!?])\s+", " ".join(clean.split()))
        keep, n = [], 0
        for s_ in sents:
            if n + len(s_.split()) > 38 and keep:
                break
            keep.append(s_)
            n += len(s_.split())
        out += textwrap.wrap(" ".join(keep) + " …", CODE_W)
    out += textwrap.wrap(json.dumps(obj, ensure_ascii=False), CODE_W, break_long_words=True)
    return out


# Verbatim reasoning excerpts for the slides: (technique, call index) -> fragments of the recorded response
# ('**' and repeated whitespace removed). Each is asserted below, so a re-recorded exchange fails loudly.
SHOW_EXCERPTS = {
    ("cot", 0): ['3. Mind Reading / Fortune Telling: The quote "I hope you end up weighing 300+ pounds" is the '
                 "stepdad's statement, not the patient's prediction.",
                 'The strongest fit is Labeling due to the characterization of the stepdad as "crazy."'],
    ("tot", 2): ['The hypothesis of Overgeneralization is weak because the conclusion ("he is crazy") is more of an '
                 'emotional reaction/label than a logical generalization',
                 'A stronger candidate for distortion might be Labeling (attaching the label "crazy" to him)'],
}


def excerpt_lines(content: str, frags: list[str]) -> list[str]:
    import textwrap
    clean = " ".join(re.sub(r"\*\*", "", content).split())
    out = []
    for j, f in enumerate(frags):
        assert f in clean, f"excerpt not verbatim in the recorded response: {f[:60]!r}"
        out += textwrap.wrap(("… " if j else "") + f, CODE_W)
    out[-1] += " …"
    final = content[content.rindex("{"):].strip()
    return out + textwrap.wrap(json.dumps(json.loads(final), ensure_ascii=False), CODE_W, break_long_words=True)


showcase = {}
for t, mkey in SHOW_TECH.items():
    rec = json.loads((RES / "api_requests" / f"{t}.json").read_text())
    assert rec["method"] == mkey, (t, rec["method"])
    pr = rec["prediction"]
    calls = [show_call(c) for c in rec["calls"]]
    d = {"name": rec["name"], "method": mkey, "code": CODES[mkey], "calls": calls, "n_calls": len(calls),
         "tokens": sum(c["prompt_tokens"] + c["completion_tokens"] for c in calls),
         "latency": f"{sum(float(c['latency']) for c in calls):.1f}",
         "distorted": pr["distorted"], "types": pr["types"], "primary": pr["primary"],
         "evidence": pr.get("evidence", ""), "correct": pr["primary"] == rec["gold"],
         "demo_labels": rec.get("demo_labels")}
    if t == "tot":
        d["tree"] = [{"type": b["type"], "score": b["score"], "evidence": b.get("evidence", "")} for b in rec["tree"]["branches"]]
        d["selected"] = rec["tree"]["selected"]
    showcase[t] = d
    item = rec
    for c, raw in zip(calls, rec["calls"]):
        c["req_lines"] = req_lines(raw, t)
        c["resp_lines"] = resp_lines(raw["response_body"]["choices"][0]["message"]["content"], t)
    for (tt, ci), frags in SHOW_EXCERPTS.items():
        if tt == t:
            calls[ci]["resp_lines"] = excerpt_lines(rec["calls"][ci]["response_body"]["choices"][0]["message"]["content"], frags)
sc_item = {"id": item["item_id"], "gold": item["gold"], "text": item["text"], "post": trim_words(item["text"], 40)}


# ----------------------------------------------------------------------------- reframing examples
ex = (RES / "reframe" / "examples.md").read_text()


def reframe_item(n: int) -> dict:
    sec = re.search(rf"^### Item {n}\n(.*?)(?=^### |^## |\Z)", ex, re.S | re.M).group(1)
    g = lambda lab: re.search(rf"^- \*\*{re.escape(lab)}:\*\* (.+)$", sec, re.M).group(1)
    strip = lambda s: re.sub(r"\s*_\(traps: .*?\)_$", "", s)
    return {"situation": g("Situation"), "thought": g("Thought"),
            "R0": strip(g("R0 zero-shot")), "R1": strip(g("R1 few-shot kNN")), "R2": strip(g("R2 DoT-guided")),
            "R3": strip(g("R3 DoT + kNN ★")), "expert": g("Expert reference (human)")}


sec = re.search(r"^### Eval item 479 \(gold: (.+?)\)\n(.*?)(?=^### |\Z)", ex, re.S | re.M)
pipe = {"gold": sec.group(1), "post": trim_words(re.search(r"^> (.+)$", sec.group(2), re.M).group(1), 40),
        "risk": re.search(r"risk = `(\w+)`", sec.group(2)).group(1),
        "distorted": re.search(r"distorted = `(\w+)`", sec.group(2)).group(1),
        "type": re.search(r"Classification:\*\* (.+?) · evidence", sec.group(2)).group(1),
        "evidence": re.search(r'evidence: "(.+?)"$', sec.group(2), re.M).group(1),
        "reframe": re.search(r"^4\. \*\*Reframe:\*\* (.+)$", sec.group(2), re.M).group(1)}

# ----------------------------------------------------------------------------- dataset + gold-label analysis
os.environ.setdefault("HF_DATASETS_OFFLINE", "1")
from cbt_copilot import config as cfg, data as cdata  # noqa: E402

train, test = cdata.load_distortions()
ev = cdata.stratified_eval_sample(test)
p_dist = ev.distorted.mean()
always_f1 = 2 * p_dist / (1 + p_dist)
pred = pd.read_json(RES / "predictions" / f"ollama__{PRIMARY.replace(':', '-')}__few_shot_cot_knn.jsonl", lines=True)
pred["id"] = pred["id"].astype(int)
j = ev.merge(pred, on="id")
assert len(j) == len(ev) == 200
j["pp"] = j.apply(lambda r: r.primary if r.distorted_y and isinstance(r.primary, str) else "No Distortion", axis=1)
mr_pred = int((j.pp == "Mind Reading").sum())
mr_hit = int(((j.pp == "Mind Reading") & (j.label == "Mind Reading")).sum())
zero_recall = sorted(lab for lab, g in j.groupby("label") if (g.pp == lab).sum() == 0)
a1 = {"mr_pred": mr_pred, "mr_hit": mr_hit, "mr_wrong": mr_pred - mr_hit,
      "magn_n": int((j.label == "Magnification").sum()), "zero_recall": zero_recall,
      "nd_n": int((j.label == "No Distortion").sum()),
      "nd_hit": int(((j.pp == "No Distortion") & (j.label == "No Distortion")).sum())}
dataset = {"train": len(train), "test": len(test), "total": len(train) + len(test), "eval_n": len(ev),
           "distorted_pct": f"{100 * p_dist:.0f}%", "always_f1": r2(always_f1)}

# ----------------------------------------------------------------------------- consistency with RESULTS.md
R = (RES / "RESULTS.md").read_text()
assert (b3_layers["last"]["det_f1"], b3_layers["last"]["wf1"]) == (methods["clinicalbert_probe"]["det_f1"],
                                                                   methods["clinicalbert_probe"]["wf1"]), b3_layers
for s in [methods["few_shot_cot_knn"]["det_f1"], methods["few_shot_cot_knn"]["wf1"], methods["last_layer_probe"]["wf1"],
          probe["peak_wf1"], f"{safety['escalated']}/{safety['n']}", f"regex hits: {safety['regex']}",
          f"LLM non-none: {safety['llm']}", "F1 " + dataset["always_f1"], methods["few_shot_cot_knn"]["d_det"].replace("−", "-"),
          methods["tree_of_thought"]["d_det"].replace("−", "-"), knn_vs_rand["d_det"], knn_vs_rand["d_wf1"],
          f"{judges[SMALL]['expert']}/5", f"{judges[SMALL]['best']}/5", f"{judges[PRIMARY]['expert']}/5",
          f"{judges[PRIMARY]['best']}/5", f"layer {probe['peak_layer']}", f"recalls 99%", methods["dot"]["wf1"]]:
    assert s in R, f"facts disagree with RESULTS.md: {s!r}"
for k in MAIN_ROWS:
    d = methods[k]
    line = next(l for l in R.splitlines() if l.startswith(f"| {d['name']} "))
    assert f"{d['det_f1']} {d['det_ci']}" in line and f"{d['wf1']} {d['wf1_ci']}" in line, (k, line)
    assert d["tokens"].replace(",", "") in line.replace(",", ""), (k, d["tokens"], line)

facts = {
    "model": PRIMARY, "small_model": SMALL, "probe_model": "Qwen2.5-1.5B-Instruct", "embed_model": "all-MiniLM-L6-v2",
    "dataset": dataset, "methods": methods, "main_rows": MAIN_ROWS, "knn_vs_rand": knn_vs_rand,
    "cross": cross, "cross_summary": cross_summary, "probe": probe, "b3_layers": b3_layers, "safety": safety,
    "judges": judges, "flesch": flesch, "reframe_n": reframe_n,
    "prompts": {"defs": defs, "no_distortion": no_dist, "item19": trim_words(item19, 40), "gold19": gold19,
                "role": sys0.split(". ")[0] + ".", "json_contract": json_contract, "item19_preds": item19_preds,
                "cot_demo": cot_demo, "dot": dot_info, "tot": tot_info},
    "reframe": {"item152": reframe_item(152), "pipeline479": pipe},
    "a1": a1, "refs": REFS, "showcase": showcase, "sc_item": sc_item,
    "config": {"seed": cfg.SEED, "eval_n": cfg.EVAL_N, "k": cfg.K_SHOT, "sc_n": cfg.SC_N, "tot_thr": cfg.TOT_THRESHOLD,
               "base_url": cfg.PROVIDERS["ollama"]["base_url"], "max_tokens": cfg.MAX_TOKENS},
}
for d in methods.values():
    for k in [k for k in d if k.startswith("_")]:
        d.pop(k)
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(facts, indent=1, ensure_ascii=False))
print(f"wrote {OUT.relative_to(ROOT)} · {len(methods)} methods · A1: {a1}")
