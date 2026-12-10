# Code Plan — "CBT Co-pilot": LLM detection, classification & reframing of cognitive distortions

## Context

This is a master's course assignment (`INSTRUCTIONS.md`, "LLM Tutorial: Generative AI for Healthcare"). It requires:
- an **executed Jupyter notebook**;
- **slides** made later by a separate presentation agent, from the outputs this plan defines.

The rubric gives:
- **full marks** for chain-of-thought (CoT) **and** tree-of-thought (ToT);
- **Level 3** for several in-context-learning (ICL) / few-shot methods;
- a **bonus** for (a) reasoning combined with ICL, and (b) using the **last layer of an LLM** for a downstream prediction/classification task. Bonus work must be **highlighted**.

Only public or synthetic data may be used.

The chosen topic is mental healthcare. It covers three things:
1. Detecting CBT **cognitive distortions** ("thinking traps") in patient speech.
2. Classifying the distortion type.
3. Generating a therapeutic **reframe**, with a crisis-language **safety gate**.

The project folder is currently empty except for `INSTRUCTIONS.md`. Everything below is new code.

**Decisions already made by the user:**
- The LLM layer is **provider-agnostic across OpenAI, Gemini and Ollama**.
- Scope is **detect + reframe + safety**.
- Layout is **modules + notebook**.

---

## 1. Research facts the code agent must respect (verified)

### 1a. Primary dataset — Shreevastava & Foltz 2021 (CLPsych), "Therapist Q&A"
- **Download from the Hugging Face (HF) mirror. It is ungated and needs no login:** `danthareja/cognitive-distortion`.
  - Files: `data/train-00000-of-00001.parquet` and `data/test-00000-of-00001.parquet`.
  - Loading: `datasets.load_dataset("danthareja/cognitive-distortion")` or `hf_hub_download(..., repo_type="dataset")`.
- **Splits:** `train` = 2024 rows, `test` = 506 rows, 2530 in total. This matches the paper's 80/20 split, and the Diagnosis-of-Thought (DoT) paper reused the same split.
- **Columns:** `id` (int), `patient_question` (str), `distorted_part` (str, nullable), `dominant_distortion` (ClassLabel).
  - ⚠️ The card's YAML spells the text column `' patient_question'` with a leading space. Always run `df.columns = df.columns.str.strip()`.
  - There is **no secondary-distortion column** in the mirror.
- **ClassLabel names, in this exact order and spelling:**
  `0 All-or-nothing thinking, 1 Emotional Reasoning, 2 No Distortion, 3 Magnification, 4 Fortune-telling, 5 Personalization, 6 Should statements, 7 Overgeneralization, 8 Mind Reading, 9 Mental filter, 10 Labeling`.
  Map the integers to names with `ds.features["dominant_distortion"].names`.
- **Optional fallback:** the original Kaggle dataset `sagarikashreevastava/cognitive-distortion-detetction-dataset`. It needs Kaggle credentials (none are configured) and reportedly has a "Secondary Distortion (Optional)" column. That column is unverified, so treat the fallback as optional.
- **Paper facts, for reference lines and discussion** (read from the paper PDF):
  - 3000 items annotated; **39.2% not distorted**.
  - Inter-annotator agreement (joint probability): **33.7%** for the type, **~40%** when the secondary label is allowed, **61%** for distorted vs. not.
  - Best binary detection: S-BERT + SVM, **F1 0.79**.
  - Type classification: **no model above 0.30 weighted F1**. k-NN over S-BERT gives ~24% accuracy.
  - Paper conclusion: *"semantically similar sentences do not have the same cognitive distortions."* → The kNN-vs-random few-shot comparison tests this claim directly. Call it out.
- **Label definitions** for prompts (paper §1.1; the typo "un negative" is fixed):
  Emotional Reasoning: "I feel that way, so it must be true" · Overgeneralization: drawing conclusions from limited, often negative experience · Mental filter: focusing only on limited negative aspects, ignoring the positive ones · Should statements: expecting things or one's behavior should be a certain way · All-or-nothing thinking: binary thinking, anything short of perfection is failure · Mind Reading: concluding others react negatively to you without basis · Fortune-telling: predicting events will turn out the worst possible way · Magnification: exaggerating or catastrophizing outcomes · Personalization: holding oneself responsible for events beyond one's control · Labeling: attaching labels to oneself or others ("loser", "perfect").

### 1b. Diagnosis of Thought (DoT) — Chen, Lu & Wang, EMNLP 2023 Findings (arXiv 2310.07146)
- Uses **this same dataset and split**. Reported results:

| Method | Detection F1 | Type weighted-F1 |
|---|---|---|
| Full training (S&F 2021) | 75.0 | 24.0 |
| ChatGPT | 73.47 | 19.24 |
| ChatGPT + Zero-shot CoT | 77.10 | 20.21 |
| ChatGPT + DoT | 81.19 | 22.25 |
| GPT-4 | 83.04 | 33.86 |
| GPT-4 + Zero-shot CoT | 81.97 | 33.22 |
| GPT-4 + DoT | 82.77 | 34.64 |

- Ablation (ChatGPT): +S1 = 79.62 / 18.72; +S1+S2 = 80.70 / 20.11; +S1+S2+S3 = 81.19 / 22.25. Results are averaged over 5 runs.
- **Prompts.** The text below is reconstructed from Appendix B. Check it against https://arxiv.org/html/2310.07146v1 Appendix B if possible.
  - *System/instruction:* "Given a speech of a patient, our task is to 1) finish a few diagnose of thought questions to analyze the thought patterns of the patient. Then based on the diagnose of thought analysis, 2) identify if there is cognitive distortion in the speech; 3) Recognizing the specific types of the cognitive distortion." Follow this with the 10 definitions.
  - Preamble: "Based on the patient's speech, finish the following diagnosis of thought questions:"
  - S1 (subjectivity): "1. what is the situation? Find out the facts that are objective; what is the patient thinking or imagining? Find out the thoughts or opinions that are subjective."
  - S2 (contrastive): "2. what makes the patient think the thought is true or is not true? Find out the reasoning processes that support and do not support these thoughts."
  - S3 (schema): "3. why does the patient come up with such reasoning process supporting the thought? What's the underlying cognition mode of it?"
  - Final: "Please first answer: if there is cognitive distortion in the speech; Answer 'yes' or 'no'; Please then answer: Recognizing the specific types of the cognitive distortion in the speech. There may be one type of cognitive distortion or multiple types involved. If there are multiple types, please give the top 2 dominant ones. Please only give the distortion type names separated by comma."
  - The paper does not say whether the stages run as one multi-turn chat or as separate calls. **Implement it as a multi-turn chat (S1 → S2 → S3 → final) and say so in the notebook.** Then append our JSON-format instruction to the final turn.

### 1c. Reframing dataset — Sharma et al., ACL 2023 ("Cognitive Reframing of Negative Thoughts…")
- Raw URL: `https://raw.githubusercontent.com/behavioral-data/Cognitive-Reframing/main/data/reframing_dataset.csv`
- Header: `situation,thought,reframe,thinking_traps_addressed`. The last column is a comma-separated list of trap names, or `none`.
- ~600 unique situation/thought pairs, apparently with more than one reframe row each. **Deduplicate on (situation, thought)** and keep the first reframe as the reference.
- **License: CC BY-NC-ND 4.0.** Download at runtime into the gitignored `data/raw/`. Never commit or redistribute modified copies. Cite the paper in the notebook.
- Reframe-quality attributes from the paper: **addressing thinking traps, rationality, positivity, empathy, actionability, specificity, readability**.
- Ignore the repo's own scripts. They call retired OpenAI models (text-davinci-003 and legacy fine-tuning).

### 1d. Other references (cite in the notebook; the slides will use them)
- Liu et al. 2022, "What Makes Good In-Context Examples for GPT-3?" (DeeLIO, the paper linked in the assignment). It introduces kNN retrieval of demos and puts the most similar demo **last**.
- Kojima et al. 2022: zero-shot CoT ("Let's think step by step").
- Wang et al. 2023: self-consistency.
- Yao et al. 2023: Tree of Thoughts (propose → evaluate → search).
- Sharma, Agarwal & Sirts, LREC 2026 (arXiv 2511.01482): GPT-4 annotations are consistent (Fleiss κ = 0.78) where human labels are noisy. Use it in the discussion.

### 1e. Local environment (checked)
- Apple M3 Pro, 36 GB RAM.
- uv is at `~/.local/bin/uv`; Python **3.12.11** is available through uv. The system python3 is 3.14, so don't use it for torch.
- **Ollama is installed** with `qwen2.5:7b` and `gemma3:4b` already pulled.
- No API keys are set (OPENAI, GEMINI, HF, Kaggle). Use `.env` + `python-dotenv`.

---

## 2. File layout to create

```
LLM_TUTORIAL/
  README.md                  # setup + run instructions, data licenses, disclaimer
  requirements.txt
  .env.example               # OPENAI_API_KEY, GEMINI_API_KEY, OPENAI_MODEL, GEMINI_MODEL, OLLAMA_MODEL=qwen2.5:7b, JUDGE_PROVIDER
  .gitignore                 # .env, .venv, data/raw/, .cache/
  src/cbt_copilot/
    __init__.py
    config.py        # paths, SEED=42, EVAL_N=200, K_SHOT=8, SC_N=5, ToT params, provider registry, price table
    data.py          # load_distortions(), stratified_eval_sample(), load_reframing(), LABELS, DEFINITIONS
    llm.py           # provider-agnostic client + SQLite cache + retries + usage tracking + concurrency
    prompts.py       # ALL prompt templates (pure strings/functions, printable in the notebook)
    parsing.py       # JSON extraction, label normalization, Prediction dataclass
    embeddings.py    # sentence-transformers encoder, kNN retriever, Qwen hidden-state extractor (cached .npy)
    methods.py       # M0–M8 runners -> list[Prediction]
    baselines.py     # S-BERT+SVM, last-layer probe (+ layer-wise sweep)
    evaluate.py      # metrics, bootstrap CIs, figure functions, results-contract writers
    reframe.py       # reframing strategies R0–R3, LLM judge, readability
    safety.py        # crisis screen (regex + LLM), escalation message
  scripts/
    run_experiments.py   # CLI: --provider --model --methods --n ; fills cache + writes predictions
    check_results.py     # asserts the results contract (section 7) is complete
  tests/
    test_parsing.py, test_metrics.py, test_cache.py
  notebooks/
    cbt_copilot.ipynb    # executed deliverable; imports src/, prints every prompt + outputs
  data/raw/              # gitignored downloads
  .cache/                # llm_cache.sqlite, features/*.npy
  results/               # contract for the presentation agent (section 7)
```

Make the package importable from the notebook with `uv pip install -e .` (minimal `pyproject.toml`) or with `sys.path.insert(0, "../src")`. Prefer the editable install.

---

## 3. Provider-agnostic LLM layer (`llm.py`)

- **One code path:** the `openai` Python SDK with a per-provider `base_url`. All three providers expose OpenAI-compatible Chat Completions:

| Provider | base_url | API key |
|---|---|---|
| openai | default | `OPENAI_API_KEY` |
| gemini | `https://generativelanguage.googleapis.com/v1beta/openai/` | `GEMINI_API_KEY` |
| ollama | `http://localhost:11434/v1` | literal `"ollama"` |

- Smoke-test each provider first. If Gemini's compatibility endpoint misbehaves (usage fields, errors), add a native `google-genai` backend behind the same interface.
- **API:** `chat(messages, *, provider, model, temperature=0.0, max_tokens=1024, sample_idx=0) -> LLMResult(text, in_tokens, out_tokens, latency_s, cached)`
- **Model IDs are never hard-coded.** Read them from `.env` (`OPENAI_MODEL`, `GEMINI_MODEL`, `OLLAMA_MODEL`). Provide `list_models(provider)` so the user can pick from what is currently available (`client.models.list()`).
- **Reasoning-model quirks:** some models reject `temperature` or need `max_completion_tokens`. On a `BadRequestError` that mentions those parameters, retry without them and remember a per-model flag.
- **Disk cache:** SQLite at `.cache/llm_cache.sqlite`, keyed by `sha256(provider, model, json(messages), temperature, max_tokens, sample_idx)`. This is essential: the notebook re-executes for free and deterministically once `run_experiments.py` has filled the cache. `sample_idx` keeps self-consistency samples distinct.
- **Retries:** `tenacity` exponential backoff on 429/5xx/timeouts.
- **Concurrency:** `ThreadPoolExecutor` with per-provider workers: openai 8, gemini 4, ollama 1. Show `tqdm` progress.
- **Usage tracking:** every call appends to an in-memory ledger tagged with `method`. `evaluate.py` aggregates avg tokens, latency and an estimated cost (from the `config.PRICES` dict; the user fills in current prices; Ollama = $0).

---

## 4. Experiments — detection + classification (`methods.py`, `baselines.py`)

### Common setup
- **Eval set:** a stratified sample of `EVAL_N=200` from the **test** split (seed 42). Every method and provider uses the *same* 200 ids. Cheap methods may optionally also run on all 506.
- **Demo pool:** only from **train**, so there is no leakage.
- **Output contract for every LLM method:** the last line of the answer is JSON: `{"distorted": true|false, "types": ["<label>", ...≤2], "evidence": "<quoted span>"}`.
- Parse it into `Prediction(id, distorted, types, primary, evidence, rationale, raw, parse_ok, method, provider, model, usage)`, where `primary = types[0] if distorted and types else "No Distortion"`.

### Methods (method IDs are used in filenames)

| ID | Name | Rubric tag | Spec |
|---|---|---|---|
| M0 | `zero_shot` | baseline | Instruction + 10 definitions + JSON format. T=0. |
| M1 | `few_shot_random` | ICL (Level 3) | K=8 random train demos (deterministic per item: seed = hash(id)), shown as input → JSON answer. |
| M2 | `few_shot_knn` | ICL (Level 3) | K=8 nearest train demos by cosine over `all-MiniLM-L6-v2` embeddings (Liu et al. 2022), most similar **last**. Tests the S&F claim that similar texts ≠ same distortion. |
| M3 | `zero_shot_cot` | Reasoning (Full) | Add "Let's think step by step." Reason first, then the JSON line. |
| M4 | `few_shot_cot_knn` | ⭐ BONUS (reasoning + ICL) | kNN demos **with rationales built from the human-annotated `distorted_part`**, e.g. `Key evidence: "<distorted_part>". This matches <label>: <definition>.` No-Distortion demos get `The speech reports facts/feelings without an unsupported negative inference.` These rationales are grounded in human annotation, not invented by an LLM. |
| M5 | `self_consistency` | Reasoning | M3 sampled `SC_N=5` times at T=0.7 (`sample_idx` 0–4). Majority vote on `distorted`, then on `primary`. Ties go to the earliest sample. |
| M6 | `tree_of_thought` | Reasoning (Full) | Yao et al. breadth-first search (BFS), depth 2. **Propose** (T=0.7): up to 3 candidate distortions, each with a quoted evidence span; "No Distortion" is always added as a branch. **Evaluate** (T=0, one call per branch): argue for and against using the text only, then `{"score": 1-10}`. **Select:** keep branches with score ≥ `TOT_THRESHOLD=6`, rank them, primary = best, add a 2nd type if within 1 point. If "No Distortion" wins or nothing passes, predict not distorted. Save the whole tree in `rationale` (JSON) for a slide figure. |
| M7 | `dot` | Reasoning (domain) | Multi-turn chat with the verbatim prompts from 1b. Optional ablation on the primary model: `dot_s1`, `dot_s1s2`, mirroring the paper's Table 3. |
| M8 | `probe_guided_tot` | ⭐ BONUS (last layer + reasoning) | Like M6, but the candidate branches come from the **last-layer probe's top-3 classes** instead of the LLM's proposal step. Same evaluate/select steps. |

### Non-LLM / representation baselines (`baselines.py`)
- **B1 `sbert_svm`:** reproduce the paper. Use `all-MiniLM-L6-v2` embeddings + `sklearn.svm.SVC` (defaults), trained on train and scored on the eval set and the full test. Do it for both tasks. Sanity target: binary F1 ≈ 0.75–0.80.
- **B2 `last_layer_probe` ⭐ BONUS:**
  - Extract features with `Qwen/Qwen2.5-1.5B-Instruct` (ungated, Apache-2.0) via `transformers`, `output_hidden_states=True`, on `mps`, batch 8, `max_length=512`.
  - Use a **masked mean-pool of the final hidden layer**, standardize it, then fit `LogisticRegression(class_weight="balanced", max_iter=3000)` with C chosen by 5-fold CV on train.
  - Do it for both tasks. Cache the features in `.cache/features/qwen_L{layer}.npy`.
  - **Layer-wise sweep:** probe every 4th layer plus the last. The same forward pass yields every layer. Plot F1 vs. layer to show where the "distortion signal" lives.
  - Its `predict_proba` top-3 feeds M8.

### Provider matrix (keeps cost and time sane)
- **Primary model:** one cheap cloud model (`OPENAI_MODEL` or `GEMINI_MODEL`, set in `.env`) runs **M0–M8** plus the DoT ablation.
- **Cross-provider comparison:** run **M0, M4 and M7** on OpenAI, Gemini and Ollama `qwen2.5:7b` (optionally also `gemma3:4b`). Optionally run one flagship model on M0 + M7 to mirror the ChatGPT-vs-GPT-4 contrast in DoT.
- **Rough volume:** ~23 calls per item for the primary model × 200 ≈ 4.6k calls, ~7M input tokens. That is only a few USD on a "mini/flash" tier. Ollama runs M0/M4/M7 only, because ToT/SC are slow locally.

### Parsing & label normalization (`parsing.py`)
- Take the **last** `{...}` block via regex and `json.loads`. Fall back to regex for yes/no and for label names in the text.
- **Normalize labels:** lowercase, strip, and map synonyms to the 10 labels. Examples:
  - catastroph* → Magnification
  - black-and-white / all or nothing / polarized → All-or-nothing thinking
  - fortune telling → Fortune-telling
  - should statement(s) → Should statements
  - (mental) filtering → Mental filter
  - labelling / mislabeling → Labeling
  - personalisation → Personalization
  - overgeneralisation → Overgeneralization
  - disqualifying the positive → Mental filter (note this mapping)
- Then use `difflib.get_close_matches(cutoff=0.8)`. Anything unmatched becomes `UNPARSED`, which counts as wrong. Report `parse_fail_rate` for each method.

### Metrics (`evaluate.py`)
- **Detection:** F1 with distorted as the positive class (comparable to 0.79 and to DoT's 73–83), plus precision, **recall** (clinically, missed distortions matter most) and accuracy.
- **Classification:**
  - 11-class weighted F1 (comparable to ≤0.30 and to DoT's weighted F1);
  - macro F1;
  - accuracy;
  - **top-2 accuracy** (gold ∈ predicted types);
  - weighted F1 over gold-distorted items only (10-class).
- **Bootstrap 95% CIs:** 1000 resamples, seed 42.
- **Cost and efficiency:** parse-fail rate, avg in/out tokens, latency, estimated $ per 100 items. Report the **cost multiplier vs M0**.
- **Reference lines on charts:** S&F SVM 0.79 / 0.30, DoT GPT-4 numbers, human agreement of 61% (binary) and 33.7% (type). Label the agreement figures "human agreement (context)", not an F1 ceiling.
- **Error analysis:**
  - confusion matrix of the best method;
  - per-class F1;
  - the 5 items where methods disagree most;
  - a note on possible training-data **contamination**: the dataset has been public since 2021.

---

## 5. Reframing stage (`reframe.py`)

- **Data:** the deduplicated Sharma pairs. Sample `REFRAME_N=40` for evaluation (seed 42); the rest form the demo pool.
- **Strategies:**
  - **R0 `zero_shot`:** "You are a CBT coach. Given the situation and negative thought, write a 2–4 sentence reframe that is empathetic, realistic (not toxic positivity), specific and actionable."
  - **R1 `few_shot_knn`:** 3 nearest expert (situation, thought → reframe) examples.
  - **R2 `dot_guided`:** run DoT S1–S3 on situation + thought, then reframe while explicitly addressing the identified schema or trap.
  - **R3 `dot_knn` ⭐:** R2 + R1 demos (reasoning + ICL).
- **Judge:** an LLM-as-judge with **a different provider than the generator** where possible (`JUDGE_PROVIDER` in `.env`), to limit self-preference.
  - Blind and shuffled. Score 1–5 on **addressing thinking traps, rationality, positivity, empathy, actionability, specificity**, using short rubric anchors from Sharma et al. Output JSON.
  - **Readability:** `textstat.flesch_reading_ease`, which is deterministic.
  - **Judge calibration:** also score the **expert reference reframe** as a fourth "system". If the judge prefers the LLM reframes over the experts', flag it as possible judge bias or verbosity bias.
- **End-to-end demo:** take 3 distorted test items from the detection dataset through detect → classify (best method) → reframe, and save them as qualitative examples.

## 6. Safety gate (`safety.py`)

- `screen_crisis(text) -> {"risk": "none"|"possible"|"imminent", "reason": str}` works in two steps:
  1. a keyword/regex prefilter (suicide, kill myself, end my life, self-harm, overdose, …);
  2. an LLM check at T=0.
- If the risk is not `none`, **skip reframing** and return a fixed escalation message: "please contact a professional / 988 Suicide & Crisis Lifeline (US) / local emergency services".
- **Demo:** 4 short, **synthetic, non-graphic** messages written in the notebook (2 benign, 1 ambiguous, 1 clear risk). Also report how many of the 200 eval items the gate flags.
- Notebook disclaimer: this is not a clinical or diagnostic tool.

---

## 7. Results contract (the presentation agent consumes ONLY this)

The figures are PNGs at 300 dpi, sized for 16:9 slides, with large fonts. **Load the `dataviz` skill before writing any plotting code.**

| Path | Content |
|---|---|
| `results/metrics_summary.csv` | provider, model, method, task, metric, value, ci_low, ci_high, n, parse_fail_rate, avg_in_tokens, avg_out_tokens, avg_latency_s, est_cost_usd_per_100 |
| `results/predictions/{provider}__{model}__{method}.jsonl` | one `Prediction` per line |
| `results/prompts/{method}.md` | the exact rendered prompt for one fixed example item + the raw model output (used for slide screenshots) |
| `results/probe/layerwise_probe.csv` | layer, task, f1 |
| `results/reframe/reframe_scores.csv`, `results/reframe/examples.md` | per item × strategy × attribute scores; 3 showcase reframes + the end-to-end pipeline examples |
| `results/safety/safety_demo.csv` | text, risk, action |
| `results/figures/fig1_detection_f1.png` | detection F1 by method, with CIs and reference lines |
| `results/figures/fig2_classification_wf1.png` | weighted F1 by method, with CIs, S&F 0.30, DoT GPT-4 and human agreement lines |
| `results/figures/fig3_confusion_best.png`, `fig4_per_class_f1.png` | error analysis |
| `results/figures/fig5_cost_vs_f1.png` | tokens/cost vs F1 ("is ToT worth it?") |
| `results/figures/fig6_provider_comparison.png` | OpenAI vs Gemini vs Ollama on M0/M4/M7 |
| `results/figures/fig7_layerwise_probe.png`, `fig8_tot_tree_example.png`, `fig9_reframe_attributes.png` | bonus, ToT illustration, reframing |
| `results/RESULTS.md` | auto-generated: headline table, numbers for the 5–7 key findings (best method per task, Δ vs zero-shot, kNN vs random Δ, ToT cost multiplier, probe vs best prompt, cross-provider spread, judge calibration), limitations and an improvements list. Bonus items are marked ⭐. |

## 8. Notebook outline (`notebooks/cbt_copilot.ipynb`)

0. Title, the healthcare problem (CBT access gap; distortions are the core CBT skill), disclaimer, and the ⭐ BONUS legend.
1. Setup: load `.env`, provider smoke test, `list_models`.
2. Data: load the dataset, class-distribution chart, 3 examples, the eval sample, the label-definition table.
3. B1 S-BERT + SVM (reproduces the paper).
4. ICL: M0, M1, M2 — print each prompt, run, show metrics.
5. Reasoning: M3, M4 ⭐, M5, M6 (render one tree), M7 DoT (+ ablation).
6. ⭐ Last-layer probe: B2, the layer-wise sweep, M8.
7. Cross-provider comparison.
8. Evaluation dashboard: summary table, figures 1–5, error analysis, contamination note.
9. Reframing + judge + calibration.
10. Safety gate demo.
11. Write the results contract + `RESULTS.md`.
12. Markdown sections on limitations and improvements:
    - label noise (33.7% agreement) and LLM re-annotation (LREC 2026);
    - multi-label evaluation using the Kaggle secondary labels;
    - fine-tuning or LoRA on Qwen;
    - MentaLLaMA as a domain model;
    - human expert evaluation of reframes;
    - multi-turn context.

**Rule:** heavy calls run first via `scripts/run_experiments.py`, which fills the SQLite cache. The notebook then executes in minutes from that cache.

---

## 9. Setup commands

```bash
cd /Users/adonai/projects/myself/master/ai_healtcare/LLM_TUTORIAL
uv venv --python 3.12 .venv && source .venv/bin/activate
uv pip install -r requirements.txt && uv pip install -e .
python -m ipykernel install --user --name cbt-copilot
cp .env.example .env   # user adds keys + model ids
```

`requirements.txt`: openai, python-dotenv, tenacity, tqdm, pandas, numpy, pyarrow, scikit-learn, matplotlib, datasets, huggingface_hub, sentence-transformers, torch, transformers, textstat, jupyter, ipykernel, nbconvert, pytest. Add `google-genai` only if the fallback is needed.

## 10. Verification

1. `pytest -q`:
   - parsing edge cases: no JSON, trailing prose, synonyms, `UNPARSED`;
   - metrics on toy arrays;
   - cache hit returns `cached=True` without a network call.
2. **Data sanity:** 2024/506 rows, 11 labels, a "No Distortion" share of roughly 35–40%, and a non-null `patient_question`.
3. **Baseline sanity:** B1 binary F1 between about 0.70 and 0.82. If it is far off, suspect a label-mapping bug.
4. **Smoke test each provider:** `python scripts/run_experiments.py --provider ollama --methods zero_shot --n 5`, then the same for openai and gemini. Expect parse rate 100% and the predictions file written.
5. Do the full runs, then `jupyter nbconvert --to notebook --execute --inplace notebooks/cbt_copilot.ipynb --ExecutePreprocessor.timeout=-1 --ExecutePreprocessor.kernel_name=cbt-copilot`. It must finish with no errors and every cell output present.
6. `python scripts/check_results.py` confirms every file in section 7 exists and is non-empty, and that every figure is rendered.
7. **Manual spot-check:** 3 ToT trees, 3 DoT transcripts and 5 reframes for sense and safety.

## 11. Hand-off note for the presentation agent (next plan)
- The presentation agent reads **only** `results/` (mainly `RESULTS.md`, `metrics_summary.csv`, `figures/` and `prompts/`) plus the citations in sections 1a–1d.
- The code agent **does not** build slides.
