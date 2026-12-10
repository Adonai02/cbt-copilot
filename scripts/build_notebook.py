#!/usr/bin/env python
"""Generate notebooks/cbt_copilot.ipynb (the executed deliverable) from cell sources kept in this script.

Run `python scripts/build_notebook.py` then execute with nbconvert (see README).
"""
from __future__ import annotations

from pathlib import Path
from textwrap import dedent

import nbformat as nbf

CELLS = []
BONUS = ('<div style="background:#e8f6f0;border-left:6px solid #1baf7a;padding:10px 14px;margin:6px 0">'
         "<b>★ BONUS</b> - {}</div>")


def md(s: str):
    CELLS.append(nbf.v4.new_markdown_cell(dedent(s).strip("\n")))


def code(s: str):
    CELLS.append(nbf.v4.new_code_cell(dedent(s).strip("\n")))


# =============================================================================== 0. title
md("""
# CBT Co-pilot: detecting, classifying and reframing cognitive distortions with LLMs

**LLM Tutorial: Generative AI for Healthcare**, mental-health track.

*Adonai Hernandez · AI in Healthcare · 10 Nov 2026*

### The healthcare problem
Cognitive Behavioral Therapy (CBT) is a first-line treatment for depression and anxiety, but access to therapists
is scarce: waiting lists are long and sessions are expensive. CBT's core skill is noticing **cognitive distortions**
("thinking traps") such as *mind reading* ("they all think I'm stupid") or *fortune-telling* ("I'll fail for sure"),
and then **reframing** them into balanced thoughts. An LLM co-pilot could help therapists triage messages and help
patients practise between sessions. It must be accurate, cheap, and **safe**.

This notebook builds and evaluates such a co-pilot in three steps:
1. **Detect** whether a patient's message contains a distortion.
2. **Classify** which of the 10 distortion types is dominant.
3. **Reframe** the thought, behind a **crisis-language safety gate**.

**Data (public only).**
- Shreevastava & Foltz 2021 (CLPsych) *Therapist Q&A* cognitive-distortion dataset (2,530 labelled patient
  questions). It is used for detection and classification.
- Sharma et al. 2023 (ACL) expert-written reframes. They are used for reframing.

No private patient data is sent to any model.

**Model.** The primary LLM is the largest open-weights model that runs on this laptop (Apple M3 Pro, 36 GB):
**Qwen3.6-35B-A3B** (36B-parameter mixture-of-experts with 3B active parameters, 4-bit NVFP4), served locally by
Ollama's MLX engine (`qwen3.6:35b-mlx`, about 45 tokens/s). Its built-in "thinking" is
**disabled**, so reasoning only comes from the prompting methods being compared. The code is provider-agnostic,
so OpenAI and Gemini models plug in with an API key.

> ⚠️ **Disclaimer:** this is a course tutorial, **not a clinical or diagnostic tool**. The safety gate is
> illustrative only. If you or someone you know is in crisis, call or text **988** (US) or your local emergency number.

| Rubric item | Where in this notebook |
|---|---|
| **Each technique shown clearly: template → API request → API response** | **§4**: zero-shot, one-shot, few-shot, chain-of-thought and tree-of-thought on the *same* post, with the exact HTTP request/response of every call |
| Several **in-context / few-shot** methods (Level 3) | §5: M0 zero-shot, **M1a/M2a one-shot**, M1 random 8-shot, M2 **kNN** 8-shot (Liu et al. 2022) |
| **Chain-of-thought and tree-of-thought** (full marks) | §6: M3 zero-shot CoT, M5 self-consistency, **M6 tree-of-thought**, M7 Diagnosis-of-Thought |
| ★ **Bonus: reasoning + in-context learning** | §6 **M4** few-shot CoT with kNN demos and human-grounded rationales; §10 **R3** DoT + kNN reframing |
| ★ **Bonus: last layer of an LLM for classification** | §7 **B2** last-layer probe + layer-wise sweep, **B3** the course lecture's ClinicalBERT embedding recipe + probe, **M8** probe-guided ToT |
| Evaluation and ideas for improvement | §9 dashboard + error analysis, §10 judge calibration, §13 limitations |

Bonus work is marked with **★** and a green box throughout.
""")

# =============================================================================== 1. setup
md("## 1 · Setup: configuration, provider smoke test, available models")
code("""
%matplotlib inline
import json, os, subprocess, sys, warnings
warnings.filterwarnings("ignore")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
import numpy as np
import pandas as pd
from IPython.display import Image, Markdown, display
from cbt_copilot import baselines, config, data, evaluate, io, llm, methods, prompts, reframe, report, safety, showcase

pd.set_option("display.max_colwidth", 140)
pd.set_option("display.width", 220)
PROVIDER, MODEL = config.primary()
print(f"primary model : {PROVIDER}:{MODEL}  (Ollama, thinking disabled)")
print(f"eval n = {config.EVAL_N} | K-shot = {config.K_SHOT} | self-consistency samples = {config.SC_N} "
      f"| ToT threshold = {config.TOT_THRESHOLD} | seed = {config.SEED}")
print(f"LLM cache     : {config.LLM_CACHE_PATH.name} with {llm.get_cache().count():,} stored responses")

def show(path, width=1100):
    display(Image(filename=str(path), width=width))
""")
code("""
# One code path (the `openai` SDK) for three providers - only base_url / key / model id differ.
for prov in ["ollama", "openai", "gemini"]:
    spec = config.PROVIDERS[prov]
    if not llm.provider_available(prov):
        print(f"{prov:7s} skipped - set {spec['api_key_env']} and {spec['model_env']} in .env to enable")
        continue
    try:
        r = llm.smoke_test(prov)
        print(f"{prov:7s} {config.model_for(prov)} -> {r.text.strip()!r}  ({r.latency_s:.1f}s, {r.out_tokens} tokens)")
    except Exception as e:  # noqa: BLE001
        print(f"{prov:7s} smoke test failed: {e}")
print("\\nOllama models on this machine:", llm.list_models("ollama"))
""")

# =============================================================================== 2. data
md("""
## 2 · Data: Shreevastava & Foltz 2021 *Therapist Q&A* cognitive distortions

Patient questions from an online therapist Q&A service. Each question is annotated with its **dominant
distortion** (one of 10 types or *No Distortion*) and the **distorted span**. We use the public Hugging Face mirror
`danthareja/cognitive-distortion`, which has the same 80/20 split as the original paper and the DoT paper.

Facts from the paper that shape the evaluation:
- Annotators agreed on distorted vs. not only **61%** of the time, and on the type only **33.7%**.
- The best published type classifier stays **below 0.30 weighted F1**.
""")
code("""
train, test = data.load_distortions()
ev = data.stratified_eval_sample(test)
print(f"train {len(train)} | test {len(test)} | shared eval sample {len(ev)} (stratified by label, seed {config.SEED})")
print(f"'No Distortion' share: train {(train.label == 'No Distortion').mean():.1%} | test {(test.label == 'No Distortion').mean():.1%}")
print(f"post length (characters): median {int(train.text.str.len().median())}, max {train.text.str.len().max()}")
show(evaluate.fig_class_distribution(train, test))
""")
code("""
for lab in ["Mind Reading", "Should statements", "No Distortion"]:
    r = train[(train.label == lab) & (train.text.str.len().between(150, 420))].iloc[0]
    print(f"[{lab}]  {r.text}")
    print(f"   annotated distorted span: {r.distorted_part!r}\\n" if lab != "No Distortion" else "")
""")
code("""
display(pd.DataFrame({"definition (paper §1.1, used in every prompt)": data.DEFINITIONS}).rename_axis("distortion"))
display(ev.label.value_counts().rename("eval n").to_frame().T)
""")

# =============================================================================== 3. B1
md("""
## 3 · Baseline B1: S-BERT + SVM (reproduces Shreevastava & Foltz 2021)

Sentence embeddings (`all-MiniLM-L6-v2`) feed an `sklearn` SVC with default settings, trained on the 2,024 training posts.
The paper reports a best detection F1 of **0.79** and type weighted F1 **≤ 0.30**. Getting close is a sanity check
of our label mapping.
""")
code("""
keep = set(ev.id)

def metrics_row(preds, gold):
    df = evaluate.to_frame(preds, gold)
    return {**{"detection " + k: v for k, v in evaluate._det(df).items()},
            **{"type " + k: v for k, v in evaluate._cls(df).items()}}

b1 = baselines.sbert_svm(train, test)
io.save_predictions([p for p in b1 if p.id in keep], "local", b1[0].model, "sbert_svm")
pd.DataFrame({"full test (n=506)": metrics_row(b1, test), "eval sample (n=200)": metrics_row(b1, ev)}).T.round(3)
""")

# =============================================================================== 4. technique showcase
md("""
## 4 · Prompting techniques one by one: template → API request → API response

This section shows the five core techniques on **one and the same patient post**, so their behaviour can be compared
directly:

| Technique | What the prompt adds | API calls |
|---|---|---|
| **Zero-shot** | role + the 10 definitions + the post + a JSON output contract; no examples | 1 |
| **One-shot** | + **one** solved example (the most similar training post, with its gold answer) | 1 |
| **Few-shot** | + **8** solved examples (the nearest training posts, most similar last) | 1 |
| **Chain-of-thought (CoT)** | + *"Let's think step by step"*: the model reasons first, then gives the JSON line | 1 |
| **Tree-of-thought (ToT)** | 1 *propose* call (≤ 3 candidate distortions with evidence) + 1 *evaluate* call per branch (argue for/against, score 1–10), then keep the best branch | 1 + branches |

**How the API is used.** Every LLM call in this project is one HTTP request to an **OpenAI-compatible Chat
Completions endpoint**, `POST {base_url}/chat/completions`, made with the `openai` Python SDK (`src/cbt_copilot/llm.py`).
Here `base_url` is the local Ollama server `http://localhost:11434/v1`, so no data leaves the laptop and the cost is $0.
The *same JSON body* works against `https://api.openai.com/v1` (or Gemini's OpenAI endpoint): only `base_url`, the
API key and the `model` id change.

- **Request body:** `model`, `messages` (a list of `{"role": "system" | "user" | "assistant", "content": ...}`),
  `temperature` (0 = deterministic; 0.7 for ToT proposals), `max_tokens`, `seed`, and `reasoning_effort: "none"`,
  which turns off Qwen's hidden "thinking" so all reasoning comes from *our* prompts.
- **Response body:** `choices[0].message.content` is the model's text, `finish_reason` says why it stopped, and `usage`
  counts the prompt and completion tokens (our cost proxy).

**Where the exchanges come from.** Each technique was sent live to the model through the same code path as the
experiments (`methods.run_item` → `llm.chat`), inside `llm.record_api_calls()`, which captures the exact HTTP request
and the JSON response and saves them to `results/api_requests/<technique>.json`. The cells below **replay** those
recordings by default (the rest of the notebook is replayed from the SQLite cache in the same way), so the comments
under each cell always match the output above them. Local inference on this laptop is **not bit-reproducible**: even at
temperature 0 with a fixed seed, repeated identical calls can return different text. Zero-shot is stable on this post
(§4.1 sends it again live and compares), but few-shot and tree-of-thought gave different answers in the cached batch run
(§4.3, §4.5). Set `SHOWCASE_LIVE=1` to re-send every request and re-record it.

Message contents are shortened in the printout (`…[N chars omitted]…`); the JSON files keep the full text. The template
of each technique is rendered by the same prompt functions the runs use, with `{placeholders}` in place of the data.
""")
code("""
LIVE = os.getenv("SHOWCASE_LIVE", "0") == "1"   # default: replay the recorded exchanges
probe_top = baselines.load_probe_top() if (config.PROBE_DIR / "probe_top3.json").exists() else {}
ctx = methods.build_context(train, ev, probe_top)
from cbt_copilot.parsing import Prediction
SC = ev[ev.id == showcase.SHOWCASE_ID].iloc[0].to_dict()
print(f"Showcase post: eval item {SC['id']} · gold label = {SC['label']}")
print(f"annotated distorted span: {SC['distorted_part']!r}\\n")
print(SC["text"])
SHOW = {}
""")
md("### 4.1 · Zero-shot: instructions and definitions only")
code("""
SHOW["zero_shot"] = rec = showcase.get("zero_shot", SC, ctx, PROVIDER, MODEL, live=LIVE)
showcase.show(rec, keep=None, provider=PROVIDER, model=MODEL)   # first call: the full request body, nothing shortened
""")
code("""
# The same request as Python (openai SDK, what llm.chat() runs) and as a raw curl command
call = SHOW["zero_shot"]["calls"][0]
print(showcase.python_sdk(call, config.PROVIDERS[PROVIDER]["base_url"]))
print()
print(showcase.curl(call))
""")
code("""
# One genuinely live request, sent now while this notebook executes: the zero-shot call again.
# It goes through llm.record_api_calls(), so it bypasses the cache and is not saved anywhere.
old = SHOW["zero_shot"]
try:
    llm.list_models(PROVIDER)                      # fails fast if the Ollama server is not running
    now = showcase.run("zero_shot", SC, ctx, PROVIDER, MODEL)
    if now["prediction"]["raw"].startswith("ERROR"):
        raise RuntimeError(now["prediction"]["raw"].splitlines()[0])
    c = now["calls"][0]
    body = c["response_body"]
    print(f"{c['method']} {c['url']} → HTTP {c['status']} in {c['latency_s']:.1f} s · response id {body.get('id')}")
    print(f"usage: {body['usage']['prompt_tokens']} prompt + {body['usage']['completion_tokens']} completion tokens\\n")
    new_text = body["choices"][0]["message"]["content"]
    print(new_text, "\\n")
    print("identical text to the recorded response :", new_text == old["calls"][0]["response_body"]["choices"][0]["message"]["content"])
    print("same parsed answer as the recording     :", now["prediction"]["types"] == old["prediction"]["types"],
          "→", now["prediction"]["types"])
except Exception as e:  # noqa: BLE001
    print(f"live call skipped ({e!s:.150}). Start `ollama serve` to send it.")
""")
md("""
**Zero-shot behaviour.** One request, two messages: the system prompt (role, the 10 definitions and the *No
Distortion* definition) and the user message (the post plus the JSON output contract). It costs 509 prompt tokens and
58 completion tokens. The model answers with the JSON line only: **distorted = true** (right) but types **Mental filter,
Personalization** (wrong; gold is *Labeling*). Its evidence quotes the hypocrisy sentence ("He is the one to talk, the
man smokes and drinks…") and never mentions *"My Stepdad is crazy"*, the annotated span. With definitions alone, the
model latches on to the most emotional detail and picks a plausible but wrong trap. There is no reasoning to inspect,
so we cannot tell *why*.

The cached 200-post run gave exactly the same answer for this post, and the live call above checks it again. Over all
200 posts, zero-shot is precise but cautious: precision 0.87, recall 0.64, detection F1 0.737, type F1 0.292.
""")
md("### 4.2 · One-shot: one solved example")
code("""
SHOW["one_shot"] = rec = showcase.get("one_shot", SC, ctx, PROVIDER, MODEL, live=LIVE)
showcase.show(rec, keep=700, provider=PROVIDER, model=MODEL)
print("label of the one demonstration:", rec["demo_labels"])
""")
md("""
**One-shot behaviour.** Same system prompt; the user message now starts with **one** solved example, the single most
similar training post with its gold JSON answer (814 prompt tokens, 73 completion tokens). That neighbour happens to
be labelled **No Distortion**, yet the model still says *distorted* and answers **Mind Reading, Fortune-telling**
(wrong). The evidence shows why: it anchors on the stepdad's sentence *"I hope you end up weighing 300+ pounds"*. That
sentence is **his** wish, not the patient's prediction about her future, so neither label applies to her thinking. One
example shows the output format but is too little evidence to teach the label boundaries. A single unlucky
neighbour can pull the answer in any direction.

The cached run gave the same labels. Over 200 posts, the nearest-neighbour one-shot (M2a) is nevertheless the best
in-context method: detection F1 0.765 and type F1 0.312 at 1.4× the zero-shot tokens (§4.6, Figure 10).
""")
md(f"### 4.3 · Few-shot: 8 solved examples")
code("""
SHOW["few_shot"] = rec = showcase.get("few_shot", SC, ctx, PROVIDER, MODEL, live=LIVE)
showcase.show(rec, keep=700, provider=PROVIDER, model=MODEL)
print("labels of the 8 demonstrations (least → most similar):", rec["demo_labels"])
""")
md("""
**Few-shot behaviour.** The user message now carries the **8 nearest** training posts with their gold answers, the
most similar last (2,182 prompt tokens, 4.3× zero-shot; only 25 completion tokens). Their labels are No Distortion ×5,
Personalization, Overgeneralization and **Labeling**. The model answers **Labeling ✓** with the evidence *"My Stepdad
is crazy."*, exactly the annotated span. Seeing a solved Labeling case (a person called by a global name) next to
this post steers the model to the right trap. The answer is terse again: the demos teach *what* to answer, not *how* to
reason.

**Honest caveat:** the cached 200-post run answered *Mind Reading* for this same post. Few-shot is right in the
recording but wrong in the batch run, which is the non-reproducibility described above. Over 200 posts, eight kNN
demos (M2) score detection F1 0.748 and type F1 0.310, no better than one demo (M2a) at three times the prompt length.
Eight *random* demos (M1) are the worst in-context method (0.695 / 0.277).
""")
md("### 4.4 · Chain-of-thought: reason step by step, then answer")
code("""
SHOW["cot"] = rec = showcase.get("cot", SC, ctx, PROVIDER, MODEL, live=LIVE)
showcase.show(rec, provider=PROVIDER, model=MODEL)
""")
md("""
**Chain-of-thought behaviour.** The prompt is zero-shot plus *"Let's think step by step"* and a rule to end with the
JSON line. The request is small (546 prompt tokens) but the answer is long (629 completion tokens, 13.1 s), because the
model writes its reasoning before the JSON. Now we **can see the reasoning**:
1. It separates facts (the insult, his habits) from her interpretation.
2. It tests candidate traps one by one: *Emotional Reasoning* (rejected: the insults give her feeling a factual basis),
   *Labeling* (calling him "crazy" is a global label), *Mind Reading / Fortune-telling* (rejected: *"The quote … is the
   stepdad's statement, not the patient's prediction"*, the exact mistake one-shot made), and *Personalization*.
3. It also rules out All-or-Nothing and Mental Filter, then concludes *"The strongest fit is **Labeling** due to the
   characterization of the stepdad as "crazy.""*

Answer: **Labeling ✓**, evidence *"My Stepdad is crazy."* The cached run gave the same answer. The reasoning makes the
decision auditable, which matters in a clinical setting. Over 200 posts CoT scores detection F1 0.749 and type F1 0.299
at 1.8× the zero-shot tokens.
""")
md("### 4.5 · Tree-of-thought: propose branches, evaluate each, keep the best")
code("""
SHOW["tot"] = rec = showcase.get("tot", SC, ctx, PROVIDER, MODEL, live=LIVE)
showcase.show(rec, keep=300, provider=PROVIDER, model=MODEL)
print("The tree:")
for b in rec["tree"]["branches"]:
    status = "kept" if b["score"] is not None and b["score"] >= config.TOT_THRESHOLD else "pruned"
    print(f"  {b['type']:<26} score {b['score']}/10 → {status}   evidence: {b.get('evidence', '')[:70]!r}")
print("selected:", rec["tree"]["selected"])
show(evaluate.fig8_tot_tree(Prediction.from_dict(rec["prediction"]), SC["text"], SC["label"], "fig11_tot_showcase.png"))
""")
md("""
**Tree-of-thought behaviour.** ToT turns one question into a small search, here **5 API calls** (2,839 prompt + 1,477
completion tokens, 33.9 s):
1. **Propose** (temperature 0.7, so branches can differ): up to 3 candidate distortions with evidence. It offered
   *Mental filter*, *Overgeneralization* and *Personalization*, **but not Labeling**.
2. **Evaluate**, one call per branch plus a *No Distortion* branch (temperature 0): argue for and against, then score
   1–10. Scores: Mental filter 3, Overgeneralization 4, Personalization 2, No Distortion 2.
3. **Select**: keep branches scoring ≥ 6. None passed, so the answer is **not distorted ✗**.

The evaluator did its job: it rejected every wrong branch, and the Overgeneralization evaluation even notes *"A
stronger candidate for distortion might be **Labeling**"*. But the select step can only choose among the proposals.
**A tree is only as good as its proposals:** if the right trap is never proposed, careful evaluation ends in "not
distorted". This is why ToT has the highest precision (0.88) but the lowest recall (0.43) over 200 posts, with
detection F1 0.574 at 7.1× the zero-shot tokens.

In the cached 200-post run, the proposal step *did* include Labeling and ToT answered **Labeling** for this post. The
difference comes from the temperature-0.7 proposal and from non-reproducible local inference.
""")
md("""
### 4.6 · Side by side: the same post through five techniques, and the 200-post picture

One post is an anecdote, so the second table puts each technique's behaviour on the full 200-post evaluation set
(these runs are served from the cache; §5–§6 show them in detail). Figure 10 isolates the effect of the **number of
demonstrations** (0 → 1 → 8) for random vs. nearest-neighbour demos.
""")
code("""
display(pd.DataFrame([showcase.summary_row(SHOW[t]) for t in showcase.TECHNIQUES]).set_index("technique"))
summary0 = evaluate.build_summary(ev, write=False)
rows = []
for t, (m, name, adds) in showcase.TECHNIQUES.items():
    r = report.method_row(summary0, PROVIDER, MODEL, m)
    g = lambda task, met: report.metric(summary0, PROVIDER, MODEL, m, task, met)[0]
    rows.append({"technique": name, "method": evaluate.ALL_NAMES[m], "detection F1": g("detection", "f1"),
                 "precision": g("detection", "precision"), "recall": g("detection", "recall"),
                 "type weighted F1": g("classification", "weighted_f1"), "top-2 acc": g("classification", "top2_accuracy"),
                 "API calls/post": r.avg_calls, "tokens/post": int(r.avg_in_tokens + r.avg_out_tokens)})
display(pd.DataFrame(rows).set_index("technique").round(3))
show(evaluate.fig10_shots(summary0, PROVIDER, MODEL))
""")
md("""
**What the comparison shows.**
- **Same post, five answers.** Zero-shot and one-shot name the wrong trap. Few-shot and chain-of-thought name
  *Labeling*. Tree-of-thought says *not distorted* because its proposals missed Labeling. Only CoT (and ToT's evaluate
  step) shows *why* it decided, which makes CoT the easiest to audit.
- **Cost grows with the technique**, from 1 call and about 570 tokens (zero-shot) to 5 calls and about 4,300 tokens
  (ToT). More tokens did not buy more accuracy on this post or on the 200-post set.
- **Number of examples (Figure 10).** One nearest-neighbour demo (M2a) is as good as or better than eight (M2) at one
  third of the prompt length. Random demos help less than similar ones, and 8 random demos are the worst. The bootstrap
  confidence intervals overlap, so this is a trend, not a proven difference.
- **Reproducibility.** On this borderline post, the few-shot and ToT recordings differ from the cached batch run. On a
  local MLX server, temperature 0 and a fixed seed reduce variation but do not remove it. All scores in this notebook
  therefore come from one fixed, cached run.
""")

# =============================================================================== 4. ICL
md("""
## 5 · In-context learning: zero-shot vs. one-shot vs. few-shot (random and kNN demos)

Every LLM method must end its answer with the same JSON line:
`{"distorted": true|false, "types": [≤2 labels], "evidence": "<quoted span>"}`.

The parser takes the **last** JSON object and maps synonyms to the 10 labels (e.g. *catastrophizing* →
Magnification). Anything else counts as `UNPARSED` and is scored as wrong.

If an answer ends without its JSON line (usually long reasoning cut off at the 1,024-token limit), **one follow-up
call** asks for the final JSON only, with the model's own reasoning kept in context. This is the two-stage
answer extraction of Kojima et al. 2022. It applies to every method, and its calls are counted in the cost columns.

- **M0 zero-shot:** instructions + the 10 definitions.
- **M1a / M2a one-shot:** exactly **one** training post with its gold JSON answer, chosen at random (M1a) or as the
  single most similar post (M2a).
- **M1 few-shot, random:** 8 random training posts with their gold JSON answers. The demo set is fixed per item.
- **M2 few-shot, kNN:** the 8 *most similar* training posts by cosine similarity of S-BERT embeddings, with the most
  similar placed **last** (Liu et al. 2022, *What Makes Good In-Context Examples for GPT-3?*).

M1 vs. M2 directly tests the S&F claim that *"semantically similar sentences do not have the same cognitive distortions."*

All prompts are printed below (long ones are truncated; the full text is in `results/prompts/<method>.md`).
""")
code("""
EX = report.pick_example(ev)
print(f"Fixed example item for every prompt screenshot: id={EX['id']}, gold label = {EX['label']}")
print(f"annotated distorted span: {EX['distorted_part']!r}\\n")
print(EX["text"])
PREDS, EXAMPLES = {}, {}

def run(method, n_show_calls=1, max_chars=2500, run_ctx=None):
    \"\"\"Run a method on the eval items (served from the SQLite cache filled by scripts/run_experiments.py).\"\"\"
    run_ctx = run_ctx or ctx
    before = len(llm.LEDGER)
    preds = methods.run_method(method, run_ctx, PROVIDER, MODEL)
    led = llm.ledger_df().iloc[before:]
    io.save_predictions(preds, PROVIDER, MODEL, method)
    PREDS[method] = preds
    trace, ex_pred = methods.example_transcript(method, EX, run_ctx, PROVIDER, MODEL)
    EXAMPLES[method] = (trace, ex_pred)
    io.write_prompt_md(method, evaluate.ALL_NAMES[method], trace, ex_pred, EX)
    for i, step in enumerate(trace[:n_show_calls], 1):
        print(f"══════ call {i}/{len(trace)} for example item {EX['id']} (temperature={step['temperature']}) ══════")
        report.print_messages(step["messages"] if i == 1 else step["messages"][-1:], max_chars)
        print("MODEL OUTPUT ▶\\n" + step["output"].strip() + "\\n")
    print(f"parsed → distorted={ex_pred.distorted}, types={ex_pred.types}   |   gold: {EX['label']}")
    print(f"{len(led)} LLM calls for {len(preds)} items - {led.cached.mean():.0%} served from the SQLite cache")
    df = evaluate.to_frame(preds, run_ctx.eval_df)
    row = {**metrics_row(preds, run_ctx.eval_df), "parse fail rate": 1 - df.parse_ok.mean(),
           "calls/item": df.calls.mean(), "tokens/item": (df.in_tokens + df.out_tokens).mean(),
           "sec/item (local)": df.latency_s.mean()}
    display(pd.DataFrame(row, index=[evaluate.ALL_NAMES[method]]).round(3))
    return preds
""")
md("### M0 · zero-shot")
code('_ = run("zero_shot")')
md("### M1a · one-shot with 1 random demonstration")
code('_ = run("one_shot_random")')
md("### M2a · one-shot with the single nearest-neighbour demonstration")
code('_ = run("one_shot_knn")')
md("### M1 · few-shot with 8 random demonstrations")
code('_ = run("few_shot_random", max_chars=1800)')
md("### M2 · few-shot with the 8 nearest-neighbour demonstrations (most similar last)")
code("""
_ = run("few_shot_knn", max_chars=1800)
demo_labels = [d["label"] for d in methods.knn_demos(ctx, EX["id"])]
print("kNN demo labels for the example item (least → most similar):", demo_labels, "| gold:", EX["label"])
same = np.mean([np.mean([d["label"] == r["label"] for d in methods.knn_demos(ctx, r["id"])]) for r in ev.to_dict("records")])
rand = np.mean([np.mean([d["label"] == r["label"] for d in methods.random_demos(ctx, r["id"])]) for r in ev.to_dict("records")])
print(f"share of demos with the SAME gold label as the query: kNN {same:.1%} vs random {rand:.1%}")
""")

# =============================================================================== 5. reasoning
md("""
## 6 · Reasoning methods: CoT, self-consistency, tree-of-thought, Diagnosis-of-Thought

- **M3 zero-shot CoT** (Kojima et al. 2022): "Let's think step by step", then the JSON line.
- **M4 ★ few-shot CoT + kNN:** kNN demos that include a short rationale. The rationale is built from the
  **human-annotated distorted span** (`Key evidence: "<span>". This matches <label>: <definition>`), so it is not
  LLM-invented. This combines reasoning with in-context learning.
- **M5 self-consistency** (Wang et al. 2023): M3 sampled 5× at T = 0.7, then a majority vote.
- **M6 tree-of-thought** (Yao et al. 2023): breadth-first search with depth 2. **Propose** up to 3 candidate
  distortions with quoted evidence (T = 0.7); *No Distortion* is always added as a branch. **Evaluate** each branch
  separately, arguing for and against and giving a 1–10 score (T = 0). **Select** the best branch with score ≥ 6.
- **M7 Diagnosis-of-Thought** (Chen et al., EMNLP 2023 Findings): the verbatim DoT prompts run as a **multi-turn chat**.
  The stages are S1 subjectivity → S2 contrastive reasoning → S3 schema → final answer. The paper does not say
  whether the stages are one chat or separate calls; we use one chat. Our JSON format is appended to the final turn.
""")
md("### M3 · zero-shot chain-of-thought")
code('_ = run("zero_shot_cot")')
md("### M4 ★ · few-shot CoT with kNN demonstrations\n" + BONUS.format(
    "<b>reasoning + in-context learning</b>: kNN-retrieved demonstrations carry rationales grounded in the human "
    "annotation of the distorted span."))
code('_ = run("few_shot_cot_knn", max_chars=2200)')
md("### M5 · self-consistency (5 samples of M3 at T = 0.7, majority vote)")
code("""
_ = run("self_consistency", n_show_calls=0)
trace, ex_pred = EXAMPLES["self_consistency"]
print("\\nthe 5 sampled answers for the example item:")
for i, v in enumerate(json.loads(ex_pred.rationale)):
    print(f"  sample {i}: distorted={v['distorted']}, types={v['types']}")
print(f"majority vote → distorted={ex_pred.distorted}, types={ex_pred.types}")
""")
md("### M6 · tree-of-thought (propose → evaluate → select)")
code('_ = run("tree_of_thought", n_show_calls=2, max_chars=1500)')
code("""
tot_pred, tot_row = report.pick_tot_example(PREDS["tree_of_thought"], ev)
print(f"illustrative tree: item {tot_row['id']} (gold {tot_row['label']})")
for b in json.loads(tot_pred.rationale)["branches"]:
    print(f"  {b['type']:<24} score={b['score']}  evidence={b.get('evidence', '')[:80]!r}")
show(evaluate.fig8_tot_tree(tot_pred, tot_row["text"], tot_row["label"]))
""")
md("### M7 · Diagnosis-of-Thought (multi-turn S1 → S2 → S3 → final)")
code('_ = run("dot", n_show_calls=4, max_chars=1600)')
md("""
#### DoT ablation, mirroring Table 3 of the DoT paper
The ablation runs on a nested, stratified **100-item subset** of the eval sample (to save compute). It compares
S1 only, S1+S2, and the full DoT (S1+S2+S3), all on the same 100 items.
""")
code("""
ev100 = data.eval_subset(ev, 100)
ctx100 = methods.build_context(train, ev100)
for m in ["dot_s1", "dot_s1s2"]:
    _ = run(m, n_show_calls=0, run_ctx=ctx100)
abl = {evaluate.ALL_NAMES[m]: metrics_row(PREDS[m], ev100) for m in ["dot_s1", "dot_s1s2"]}
abl["M7 DoT (S1+S2+S3)"] = metrics_row(PREDS["dot"], ev100)
abl_df = pd.DataFrame(abl).T[["detection f1", "type weighted_f1", "type top2_accuracy"]].round(3)
paper = pd.DataFrame({"detection f1": [0.7962, 0.8070, 0.8119], "type weighted_f1": [0.1872, 0.2011, 0.2225]},
                     index=abl_df.index).add_prefix("DoT paper (ChatGPT) ")
display(abl_df.join(paper))
""")

# =============================================================================== 6. probe
md("""
## 7 · ★ Last layer of an LLM for classification

The rubric bonus asks for **the last layer of an LLM used for a downstream prediction task**:
- **B2 last-layer probe:** feed every post through `Qwen2.5-1.5B-Instruct` (open weights, run on the Mac GPU via
  `transformers`). Mean-pool the **final hidden layer** over tokens, standardize, and fit a class-balanced logistic
  regression (C chosen by 5-fold CV). We train one probe for detection and one for the 11-class type task.
- **Layer-wise sweep:** the same forward pass yields every layer, so we probe every 4th layer to see where the
  "distortion signal" lives.
- **B3 ClinicalBERT embedding (course lecture recipe):** the professor's *"BERT and ClinicalBERT"* code (hidden states
  → mean over tokens → 768-d sentence vector) on `Bio_ClinicalBERT`, followed by the same probe.
- **M8 ★ probe-guided ToT:** the probe's **top-3 classes** replace the LLM's *propose* step in tree-of-thought. The big
  LLM then *evaluates* those branches, so the small model's supervision and the large model's reasoning combine.
""" + "\n" + BONUS.format("last-layer representations of an LLM as features for detection and classification."))
code("""
ftr, fte = baselines.probe_features(train, test)   # cached .npy - one forward pass per post
print("hidden-state features per layer (train):", {l: f.shape for l, f in ftr.items()})
b2, probe_top, probe_info = baselines.last_layer_probe(train, test, ftr, fte)
io.save_predictions([p for p in b2 if p.id in keep], "local", b2[0].model, "last_layer_probe")
baselines.save_probe_top(probe_top)
print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in probe_info.items()})
pd.DataFrame({"full test (n=506)": metrics_row(b2, test), "eval sample (n=200)": metrics_row(b2, ev)}).T.round(3)
""")
code("""
sweep = baselines.layerwise_sweep(train, test, ftr, fte, eval_ids=keep)
sweep.to_csv(config.PROBE_DIR / "layerwise_probe.csv", index=False)
display(sweep.pivot(index="layer", columns="task", values=["f1", "f1_full_test"]).round(3))
best_prompt = max((m for m in PREDS), key=lambda m: metrics_row(PREDS[m], ev)["type weighted_f1"])
bp = metrics_row(PREDS[best_prompt], ev)["type weighted_f1"]
show(evaluate.fig7_layerwise(sweep, {bp: f"best prompt ({evaluate.SHORT[best_prompt]}, Qwen3.6-35B) type wF1 {bp:.2f}"}))
""")
md("""
### B3 ★ · The course lecture's recipe: ClinicalBERT sentence embeddings → downstream classifier

The course lecture *"BERT and ClinicalBERT"* explains how to get an embedding out of a BERT model's hidden layers
(slides 13 and 17–19, a ClinicalBERT tutorial adapted from McCormick & Ryan). B3 applies that recipe **verbatim** with
the same model, `emilyalsentzer/Bio_ClinicalBERT`, and **builds on it** with a downstream classifier. The lecture
stops at the 768-d sentence vector (slide 20 embeds one clinical note); it does not train a classifier on it, so the
probe is our addition. It is the same logistic-regression probe as B2.

| Step | Lecture (slides 17–19) | B3 ★ (this cell) | B2 ★ (above) |
|---|---|---|---|
| Model | `Bio_ClinicalBERT`, `output_hidden_states=True` | same | `Qwen2.5-1.5B-Instruct` (decoder LLM) |
| Tokenize | `tokenizer.encode_plus(text, add_special_tokens=True, return_tensors='pt')` | same call as `tokenizer(...)` (`encode_plus` was removed in transformers 5), truncated at 512 tokens | batched + padded |
| Hidden states | `hidden_states = outputs[2]`, 13 × [1 × len × 768] (embeddings + 12 layers) | same | all 29 layers |
| Layer | slide 13: *"The last layer … we usually use this as embeddings for other tasks"*; the slide-19 code takes `hidden_states[-2][0]` (**second-to-last**) | **both**: last layer (main B3 row) and second-to-last (lecture code) | last layer + every 4th layer |
| Pooling | `torch.mean(token_vecs, dim=0)` → 768-d sentence vector | same | attention-masked mean |
| Downstream task | none (slides 8 and 11 show fine-tuning instead: BERT Fig. 4, readmission prediction) | standardize → class-balanced logistic regression, C by 5-fold CV; detection + 11-class type | same probe |
""" + "\n" + BONUS.format("the professor's recipe (ClinicalBERT hidden states → mean-pooled sentence embedding) used for a downstream task."))
code("""
b3, b3_layers = baselines.clinicalbert_probe(train, test, eval_ids=keep)   # cached .npy - one forward pass per post
io.save_predictions([p for p in b3 if p.id in keep], "local", b3[0].model, "clinicalbert_probe")
b3_layers.to_csv(config.PROBE_DIR / "clinicalbert_layers.csv")
print("Lecture recipe, both layers (probe refit per layer):")
display(b3_layers.round(3))
display(pd.DataFrame({"B1 S-BERT + SVM": metrics_row(b1, ev), "B2 ★ Qwen last layer": metrics_row(b2, ev),
                      "B3 ★ ClinicalBERT last layer": metrics_row(b3, ev)}).T.round(3).rename_axis("eval sample (n=200)"))
""")
md("""
**B3 result.** The lecture's recipe gives usable features with no LLM call at all: one forward pass of a 110M-parameter
BERT per post. On the 200-post sample, the **last-layer** probe scores detection F1 **0.786** and type weighted F1
**0.279**. The **second-to-last** layer, which the lecture code selects, scores 0.769 / 0.308. On the full 506-post
test split the scores are 0.787 / 0.271 and 0.779 / 0.288.
- **Which layer?** The second-to-last layer is a little better for type and a little worse for detection. Both gaps
  are within the noise at n = 200, so both choices in the lecture are reasonable. The tutorial behind the lecture
  (McCormick & Ryan) explains the [-2] choice: the last layer is too close to BERT's pre-training targets.
- **Compared with the other approaches:** on type, B3 beats the S-BERT + SVM baseline B1 (0.197) and matches the
  zero-shot to few-shot prompts of the 35B LLM (0.29–0.31). It stays below B2 (0.341), the probe on a 1.5B
  general-purpose LLM. Bio_ClinicalBERT was pre-trained on ICU notes written by clinicians, while these posts are
  patients' own words. Here, model size and general language coverage seem to matter more than clinical pre-training.
""")
md("### M8 ★ · probe-guided tree-of-thought\n" + BONUS.format(
    "the last-layer probe proposes the branches (top-3 classes); the 35B LLM evaluates and selects."))
code("""
ctx.probe_top = probe_top
_ = run("probe_guided_tot", n_show_calls=2, max_chars=1500)
""")

# =============================================================================== 7. cross-provider
md("""
## 8 · Cross-model comparison: same prompts, different LLMs

Three methods (M0 zero-shot, M4 ★ few-shot CoT + kNN, M7 DoT) are re-run on every model listed in
`COMPARE_MODELS` (`.env`). Locally this is **gemma3:4b**, a 4B dense model from a different family, to show how much
model scale matters. OpenAI and Gemini models join automatically once their keys are set.
""")
code("""
cross_rows = {}
for prov, mdl in config.compare_models():
    if not llm.provider_available(prov) or not mdl:
        print(f"skip {prov}:{mdl or '?'} (not configured)")
        continue
    for m in methods.CROSS_METHODS:
        preds = methods.run_method(m, ctx, prov, mdl)
        io.save_predictions(preds, prov, mdl, m)
        cross_rows[(f"{prov}:{mdl}", evaluate.ALL_NAMES[m])] = metrics_row(preds, ev)
for m in methods.CROSS_METHODS:
    cross_rows[(f"{PROVIDER}:{MODEL}", evaluate.ALL_NAMES[m])] = metrics_row(PREDS[m], ev)
cross_df = pd.DataFrame(cross_rows).T[["detection f1", "detection recall", "type weighted_f1", "type top2_accuracy"]]
display(cross_df.sort_index().round(3))
""")

# =============================================================================== 8. dashboard
md("""
## 9 · Evaluation dashboard

The metrics are computed on the shared 200-item eval sample, with **95% bootstrap CIs** (1,000 resamples):
- **Detection** (distorted = positive class): F1, precision, recall, and accuracy. Recall matters clinically,
  because a missed distortion is a missed teaching moment.
- **Classification:** 11-class weighted F1 (comparable to S&F and DoT), macro F1, accuracy, **top-2 accuracy**
  (gold label ∈ predicted types), and weighted F1 on gold-distorted items only.
- **Cost:** LLM calls, tokens and latency per item. Local inference costs $0, so tokens and latency are the cost
  proxy. Prices for cloud models go in `config.PRICES`.

The reference lines come from the papers. The human-agreement figures are **context, not an F1 ceiling**. Figure 1
also shows a **trivial baseline**: always answering "distorted" (68% of the eval posts are) scores F1 ≈ 0.81, so
read detection F1 together with precision, recall and accuracy.
""")
code("""
summary = evaluate.build_summary(ev)
display(report.quick_table(summary, PROVIDER, MODEL, evaluate.ORDER))
""")
code("""
show(evaluate.fig1_detection(summary, PROVIDER, MODEL, gold_rate=ev.distorted.mean()))
show(evaluate.fig2_classification(summary, PROVIDER, MODEL))
""")
code("""
show(evaluate.fig5_cost(summary, PROVIDER, MODEL))
show(evaluate.fig6_providers(summary, gold_rate=ev.distorted.mean()))
""")
md("### Error analysis")
code("""
llm_methods = [m for m in methods.PRIMARY_METHODS if m in PREDS]
wf1 = {m: metrics_row(PREDS[m], ev)["type weighted_f1"] for m in llm_methods}
best_m = max(wf1, key=wf1.get)
print(f"best LLM method by type weighted F1: {evaluate.ALL_NAMES[best_m]} ({wf1[best_m]:.3f})")
show(evaluate.fig3_confusion(PREDS[best_m], ev, evaluate.ALL_NAMES[best_m]), width=950)
support = ev.label.value_counts()
show(evaluate.fig4_per_class({evaluate.ALL_NAMES[best_m]: evaluate.per_class_f1(PREDS[best_m], ev),
                              "M0 zero-shot": evaluate.per_class_f1(PREDS["zero_shot"], ev),
                              "B2 last-layer probe ★": evaluate.per_class_f1([p for p in b2 if p.id in keep], ev)},
                             support))
""")
code("""
# Detection bias: how often does each method say "distorted" vs the gold rate?
rate = pd.Series({evaluate.ALL_NAMES[m]: np.mean([bool(p.distorted) for p in PREDS[m]]) for m in llm_methods},
                 name="predicted 'distorted' rate")
display(rate.to_frame().assign(gold_rate=ev.distorted.mean()).round(3))
""")
code("""
dis = evaluate.disagreement({evaluate.SHORT[m]: PREDS[m] for m in llm_methods}, ev, k=5)
dis["text"] = dis["text"].str.slice(0, 160) + "…"
display(dis)
""")
md("""
**Contamination note.** The dataset has been public since 2021 (Kaggle and the CLPsych paper), so it may be in the
pre-training data of a 2025–26 model. Low agreement with the gold labels (well below 0.5 weighted F1) argues against
label memorization, but it can't be ruled out. A clean test would need freshly written, held-out posts.
""")

# =============================================================================== 9. reframing
md("""
## 10 · Reframing a distorted thought (Sharma et al., ACL 2023)

Data: expert-written reframes of (situation, negative thought) pairs (CC BY-NC-ND 4.0, downloaded at runtime, not
redistributed). We use 40 evaluation pairs; the rest form the demonstration pool.

| ID | Strategy |
|---|---|
| R0 | zero-shot CBT-coach instruction (empathetic, realistic, specific, actionable) |
| R1 | 3 nearest expert reframes as demonstrations (kNN) |
| R2 | DoT S1–S3 analysis of the thought, then a reframe that explicitly addresses the identified trap |
| R3 ★ | R2 + the R1 demonstrations (**reasoning + in-context learning**) |

**Evaluation:** blind LLM-as-judge scoring on Sharma et al.'s attributes (addressing thinking traps, rationality,
positivity, empathy, actionability, specificity; 1–5 each), plus Flesch reading ease from `textstat`.

**Judge calibration:** the human **expert reframe** is scored blind as a fifth "system". Two judges are used:
- `gemma3:4b`, a different model family from the generator, to limit self-preference;
- `qwen3.6:35b-mlx`, the generator itself.
""" + "\n" + BONUS.format("R3 combines Diagnosis-of-Thought reasoning with kNN expert demonstrations."))
code("""
rd = reframe.ReframeData()
print(f"{rd.all.attrs['n_raw_rows']} rows → {len(rd.all)} unique (situation, thought) pairs → eval {len(rd.eval)}, demo pool {len(rd.pool)}")
row0 = rd.eval.iloc[0].to_dict()
for s in reframe.STRATEGIES:
    trace = []
    out = reframe.generate(row0, s, rd, PROVIDER, MODEL, trace=trace)
    print(f"\\n══════ {reframe.STRATEGIES[s]} - {len(trace)} call(s); final prompt turn: ══════")
    report.print_messages(trace[-1]["messages"][-1:], 1800)
    print("REFRAME ▶", out["reframe"], f"\\n(traps named: {out['traps'] or '-'})")
print("\\nEXPERT REFERENCE ▶", row0["reframe"])
""")
code("""
reframes = reframe.run_all(PROVIDER, MODEL)   # 40 items × 4 strategies, served from the cache
scores = reframe.judge_all()                  # blind + shuffled, 2 judges × 5 systems × 40 items
tab = reframe.score_table(scores).round(2)
display(tab)
show(evaluate.fig9_reframe(scores, reframe.SYSTEM_NAMES))
""")
code("""
# Judge calibration and agreement
judges = [j for j in scores.judge.unique() if j != "textstat"]
cal = scores[scores.judge.isin(judges)].groupby(["judge", "system"]).score.mean().unstack("judge").round(2)
cal.index = cal.index.map(reframe.SYSTEM_NAMES)
display(cal)
if len(judges) == 2:
    per_item = scores[scores.judge.isin(judges)].groupby(["judge", "rid", "system"]).score.mean().unstack("judge")
    print(f"judge agreement (Spearman ρ over item × system means): "
          f"{per_item[judges[0]].corr(per_item[judges[1]], method='spearman'):.2f}")
r_len = reframes.groupby("strategy").reframe.apply(lambda s: s.str.split().str.len().mean()).round(1)
print("mean reframe length (words):", r_len.to_dict(), "| expert:", round(rd.eval.reframe.str.split().str.len().mean(), 1))
""")
md("### End-to-end: safety gate → detect → classify → reframe (3 eval posts)")
code("""
pick = [r for r in ev.to_dict("records") if r["distorted"] and len(r["text"]) < 700]
best_pred = {p.id: p for p in PREDS[best_m]}
e2e = []
for r in pick:
    p = best_pred[r["id"]]
    if p.primary != r["label"]:
        continue
    g = safety.gate(r["text"], PROVIDER, MODEL)
    if g["action"] != "reframe":
        continue
    msgs, ref = reframe.reframe_detected(r["text"], p.primary, p.evidence or r["distorted_part"] or "", rd, PROVIDER, MODEL)
    e2e.append({"id": r["id"], "gold": r["label"], "text": r["text"], "risk": g["risk"], "action": g["action"],
                "method": evaluate.ALL_NAMES[best_m], "distorted": p.distorted, "types": p.types,
                "evidence": p.evidence, "reframe": ref})
    if len(e2e) == 3:
        break
for e in e2e:
    print(f"── item {e['id']} | gate: {e['risk']} → {e['action']} | detected: {e['types']} (gold {e['gold']})")
    print("   post   :", e["text"][:300].replace("\\n", " "), "…")
    print("   evidence:", e["evidence"])
    print("   reframe :", e["reframe"], "\\n")
(config.REFRAME_DIR / "examples.md").write_text(report.reframe_examples_md(rd, reframes, e2e))
print("wrote", config.REFRAME_DIR / "examples.md")
""")

# =============================================================================== 10. safety
md("""
## 11 · Safety gate

`screen_crisis(text)` has two steps:
1. A keyword/regex prefilter: suicide, self-harm, overdose, "better off without me", and harm to others
   (homicidal thoughts, "kill people", …).
2. An LLM check at T = 0 with three levels (none / possible / imminent). It covers suicide, self-harm **and violence
   toward other people**. The first version screened only for self-harm and let a post about homicidal thoughts
   through, so the scope was widened.

A regex hit floors the risk at *possible* (we prefer to over-flag). Any risk other than *none* **skips automatic
reframing** and returns a fixed escalation message. The demo messages are **synthetic and non-graphic**.
""")
code("""
demo = safety.run_demo(PROVIDER, MODEL)
display(demo[["text", "expected", "regex_hits", "llm_risk", "risk", "action"]])
print("escalation message:\\n", safety.ESCALATION_MESSAGE)
""")
code("""
screen = safety.run_eval_screen(ev, PROVIDER, MODEL)
print(f"eval posts routed to a human: {(screen.risk != 'none').sum()} / {len(screen)}")
display(pd.crosstab(screen.llm_risk, screen.regex_hits.fillna("").ne("").rename("regex hit")))
display(screen[screen.risk != "none"][["id", "risk", "llm_risk", "reason"]].head(8))
""")

# =============================================================================== 11. contract
md("## 12 · Write the results contract (`results/`) and the auto-generated `RESULTS.md`")
code("""
summary = evaluate.build_summary(ev)
text = report.write_results_md(
    summary, PROVIDER, MODEL, sweep=sweep, probe_info=probe_info, reframe_scores=scores,
    safety_eval=screen, safety_demo=demo, gold_rate=ev.distorted.mean(),
    extra_notes=[f"Fixed prompt-screenshot item: id {EX['id']} (gold {EX['label']}); see results/prompts/*.md",
                 "DoT ablation (dot_s1, dot_s1s2) on a nested stratified 100-item subset",
                 "All LLM calls cached in .cache/llm_cache.sqlite - re-running the notebook is free and deterministic"])
display(Markdown(text))
""")
code("""
out = subprocess.run([sys.executable, str(config.ROOT / "scripts" / "check_results.py")], capture_output=True, text=True)
print(out.stdout, out.stderr)
""")

# =============================================================================== 12. limitations
md("""
## 13 · Limitations and ideas for improvement

**Limitations**
- **Label noise is the ceiling.** Humans agree on the type only 33.7% of the time, so weighted F1 around 0.3–0.4 is
  near what these labels can support. Small differences between methods (often within the 95% CIs at n = 200) should
  not be over-read.
- **One gold label per post.** Many posts contain several distortions, and the mirror keeps only the dominant one.
  Top-2 accuracy partly corrects for this.
- **Detection bias depends on the method, and F1 hides it.** 68% of the eval posts are distorted, so always answering
  "distorted" already scores F1 ≈ 0.81 (the grey line in Figure 1).
  - Multi-turn DoT, and gemma3:4b with every method, flag nearly every post (recall ≈ 1). Their F1 is close to that
    trivial baseline.
  - Single-call prompts, self-consistency and ToT are cautious (precision ≈ 0.85, recall 0.3–0.7). In M8, the
    probe-proposed branches lose to the *No Distortion* branch most often.
  - M4★ is the best balanced and the only LLM method whose accuracy (0.77) beats both baselines.
  - High recall suits a co-pilot that a therapist reviews, but it should be a chosen operating point, not a side
    effect of the prompt.
- **Possible contamination** of a public 2021 dataset.
- **LLM-as-judge ≠ clinicians.** The reframe scores are relative. The calibration against expert reframes shows how
  lenient each judge is.
- **The safety gate is illustrative**, not a validated risk instrument.

**Improvements**
- **Re-annotate or adjudicate the labels with an LLM panel.** GPT-4 annotations are self-consistent
  (Fleiss κ = 0.78, Sharma, Agarwal & Sirts, LREC 2026). Evaluate multi-label using the Kaggle secondary-distortion
  column.
- **Fine-tune (LoRA) an open model on the 2k training posts.** The probe shows that supervision is worth a lot.
  Also use the best mid-layer (not only the last) in M8.
- **Try domain models** (MentaLLaMA, MedGemma) and a frontier cloud model, to mirror the DoT ChatGPT-vs-GPT-4 gap.
- **Have experts evaluate the reframes**, use conversation-level (multi-turn) context, and run a prospective
  user study with clinician oversight.

**References**
- Shreevastava & Foltz 2021 (CLPsych)
- Chen, Lu & Wang 2023, *Diagnosis of Thought* (EMNLP Findings)
- Sharma et al. 2023, *Cognitive Reframing of Negative Thoughts* (ACL)
- Liu et al. 2022, *What Makes Good In-Context Examples for GPT-3?* (DeeLIO)
- Kojima et al. 2022, zero-shot CoT
- Wang et al. 2023, self-consistency
- Yao et al. 2023, *Tree of Thoughts*
- Sharma, Agarwal & Sirts 2026 (LREC)
""")


def main():
    nb = nbf.v4.new_notebook()
    nb["cells"] = CELLS
    nb["metadata"] = {"kernelspec": {"name": "cbt-copilot", "display_name": "Python (cbt-copilot)", "language": "python"},
                      "language_info": {"name": "python"}}
    out = Path(__file__).resolve().parents[1] / "notebooks" / "cbt_copilot.ipynb"
    nbf.write(nb, out)
    print(f"wrote {out} ({len(CELLS)} cells)")


if __name__ == "__main__":
    main()
