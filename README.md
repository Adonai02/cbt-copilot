# CBT Co-pilot: LLM detection, classification and reframing of cognitive distortions

Course assignment, *LLM Tutorial: Generative AI for Healthcare*. See `PLAN_CODE.md` for the design.

The co-pilot does three things:
1. **Detects** CBT cognitive distortions ("thinking traps") in patient messages.
2. **Classifies** the type of distortion.
3. **Reframes** the thought, behind a crisis-language **safety gate**.

It compares in-context learning (zero-shot, one-shot and few-shot, each with random or kNN demos) with reasoning
methods (CoT, self-consistency, tree-of-thought, Diagnosis-of-Thought). ★ Bonus work:
- few-shot CoT with kNN demos (reasoning + ICL);
- a logistic-regression probe on an LLM's last hidden layer, plus a layer-wise sweep (B2);
- the course lecture's ClinicalBERT embedding recipe ("BERT and ClinicalBERT", slides 13 and 17–19) with the same
  probe (B3);
- probe-guided ToT;
- DoT + kNN reframing.

**Technique showcase (notebook §4, slides 6–13).** Zero-shot, one-shot, few-shot, chain-of-thought and tree-of-thought
run on the same post (eval item 1007, gold *Labeling*). Each is shown as template → exact HTTP request → JSON response,
followed by notes on how it behaved. The exchanges were recorded live with `llm.record_api_calls()` and saved to
`results/api_requests/<technique>.json`. The notebook replays them by default, because local inference is not
bit-reproducible: at temperature 0 with a fixed seed, few-shot and ToT still changed answers between identical calls.
The notebook also sends one fresh live zero-shot call. Set `SHOWCASE_LIVE=1` to re-send and re-record every
technique.

> ⚠️ This is a course tutorial, **not a clinical or diagnostic tool**. If you are in crisis, call or text 988 (US)
> or your local emergency number.

## Models

| Role | Model | How it runs |
|---|---|---|
| Primary LLM (M0–M8, reframing, safety) | **`qwen3.6:35b-mlx`**: Qwen3.6-35B-A3B MoE (36B params, 3B active), 4-bit NVFP4, 23 GB | Ollama's MLX engine, local. The largest open model that fits a 36 GB M3 Pro. Thinking is disabled (`reasoning_effort="none"`) |
| Cross-model comparison, 1st judge | `gemma3:4b` | Ollama, local |
| Last-layer probe (★ B2) | `Qwen/Qwen2.5-1.5B-Instruct` | `transformers` on the Mac GPU (`mps`) |
| Lecture-recipe embeddings (★ B3) | `emilyalsentzer/Bio_ClinicalBERT` | `transformers`, one post at a time (about 1 min) |
| kNN retrieval, S-BERT baseline | `sentence-transformers/all-MiniLM-L6-v2` | `sentence-transformers` |
| Optional cloud models | any OpenAI / Gemini chat model | Same code path (OpenAI-compatible API). Set the keys in `.env` |

Measured on this machine:
- The MLX build decodes about 45 output tokens/s.
- The GGUF build (`qwen3.6:35b`, Q4_K_M, llama.cpp engine) decodes about 29 tok/s, so the MLX build was chosen.
- Parallel requests give no extra throughput, so calls run sequentially. That is why heavy runs fill an SQLite cache
  first.

## Setup

```bash
cd LLM_TUTORIAL
~/.local/bin/uv venv --python 3.12 .venv && source .venv/bin/activate
uv pip install -r requirements.txt && uv pip install -e .
python -m ipykernel install --user --name cbt-copilot
cp .env.example .env          # optional: add OPENAI/GEMINI keys + model ids
ollama pull qwen3.6:35b-mlx && ollama pull gemma3:4b
```

## Run

```bash
# 1. baselines: S-BERT + SVM, last-layer probe + layer sweep (needs ~10 min of GPU for the hidden states)
python scripts/run_experiments.py --task baselines
# 2. smoke test
python scripts/run_experiments.py --provider ollama --methods zero_shot --n 5
# 3. heavy LLM runs (fill .cache/llm_cache.sqlite; ~12-15 h for everything on the 35B local model)
python scripts/run_experiments.py --provider ollama --methods primary             # M0-M8, 200 items
python scripts/run_experiments.py --provider ollama --methods ablation --n 100    # DoT S1 / S1+S2
python scripts/run_experiments.py --provider ollama --model gemma3:4b --methods cross
python scripts/run_experiments.py --task reframe --provider ollama
python scripts/run_experiments.py --task safety --provider ollama
python scripts/run_experiments.py --task judge
#    or everything after step 1 in one go:  caffeinate -is bash scripts/run_queue.sh
# 4. build + execute the notebook from the cache (minutes; Ollama must be running for the one live call in §4)
python scripts/build_notebook.py
jupyter nbconvert --to notebook --execute --inplace notebooks/cbt_copilot.ipynb \
    --ExecutePreprocessor.timeout=-1 --ExecutePreprocessor.kernel_name=cbt-copilot
# 5. checks
pytest -q
python scripts/check_results.py
# 6. slides: facts from results/ -> deck (needs node; pptxgenjs and sharp are in slides/package.json)
python slides/extract_facts.py && (cd slides && node build_deck.js)
```

`SHOWCASE_LIVE=1` before step 4 re-sends every §4 request and overwrites `results/api_requests/`. The behaviour notes
in the notebook and the slides describe the recorded exchanges, so re-read them after re-recording.
`slides/extract_facts.py` asserts that the quoted reasoning excerpts are still verbatim.

Add a cloud model with `OPENAI_API_KEY` + `OPENAI_MODEL` (or the `GEMINI_*` pair) in `.env`. Then:
- add `openai:` / `gemini:` to `COMPARE_MODELS`;
- run `--provider openai --methods cross`;
- re-execute the notebook.

To make a cloud model the primary model, set `PRIMARY_PROVIDER`. List the available model ids with
`cbt_copilot.llm.list_models("openai")`.

## Layout

```
src/cbt_copilot/   config, data, llm (provider-agnostic client + SQLite cache), prompts, parsing, embeddings,
                   methods (M0-M8), baselines (B1, B2★, B3★), evaluate (metrics, CIs, figures), reframe, safety,
                   showcase (technique template + API request/response), report, io
scripts/           run_experiments.py, run_queue.sh, build_notebook.py, check_results.py
tests/             parsing, metrics, cache, methods (answer extraction), safety (regex screen)
notebooks/         cbt_copilot.ipynb  (executed deliverable)
results/           contract for the slides: metrics_summary.csv, predictions/, prompts/, probe/, reframe/, safety/,
                   api_requests/ (recorded HTTP exchanges), figures/, RESULTS.md
slides/            extract_facts.py (results -> build/facts.json), build_deck.js (-> CBT_Copilot_Slides.pptx)
```

## Data and licenses

- **Shreevastava & Foltz 2021** (CLPsych), *Detecting Cognitive Distortions from Patient-Therapist Interactions*.
  We use the Hugging Face mirror `danthareja/cognitive-distortion`, which is ungated.
- **Sharma et al. 2023** (ACL), *Cognitive Reframing of Negative Thoughts through Human-Language Model Interaction*.
  The data is **CC BY-NC-ND 4.0**. It is downloaded at runtime into the gitignored `data/raw/` and is never committed
  or redistributed in modified form.
- All safety-demo messages are synthetic.

## References

- Chen, Lu & Wang 2023, *Empowering Psychotherapy with LLMs: Cognitive Distortion Detection through Diagnosis of
  Thought Prompting* (EMNLP Findings).
- Liu et al. 2022, *What Makes Good In-Context Examples for GPT-3?* (DeeLIO).
- Kojima et al. 2022, *Large Language Models are Zero-Shot Reasoners*.
- Wang et al. 2023, *Self-Consistency Improves Chain of Thought Reasoning*.
- Yao et al. 2023, *Tree of Thoughts*.
- Sharma, Agarwal & Sirts 2026 (LREC), LLM re-annotation of cognitive distortions.
- Course lecture *BERT and ClinicalBERT*, slides 13 and 17–19 (ClinicalBERT tutorial adapted from McCormick & Ryan);
  Alsentzer et al. 2019, *Publicly Available Clinical BERT Embeddings* (ClinicalNLP).
