# CBT Co-pilot - results

Primary model: **ollama:qwen3.6:35b-mlx** (open weights, local, thinking disabled) · eval = stratified 200 items from the test split of Shreevastava & Foltz 2021 · 95% bootstrap CIs.

★ = bonus work (reasoning + in-context learning; last layer of an LLM for classification).

## Headline table

| method                                       |   n | detection:f1       | classification:weighted_f1   | parse_fail   |   calls/item |   tokens/item |   latency_s/item |   x tokens vs M0 |
|:---------------------------------------------|----:|:-------------------|:-----------------------------|:-------------|-------------:|--------------:|-----------------:|-----------------:|
| B1 S-BERT + SVM                              | 200 | 0.816 [0.77, 0.86] | 0.197 [0.13, 0.26]           | 0.0%         |          0   |             0 |              0   |            nan   |
| B2 last-layer probe ★                        | 200 | 0.808 [0.75, 0.86] | 0.341 [0.27, 0.41]           | 0.0%         |          0   |             0 |              0   |            nan   |
| B3 ClinicalBERT embedding ★ (lecture recipe) | 200 | 0.786 [0.73, 0.84] | 0.279 [0.21, 0.35]           | 0.0%         |          0   |             0 |              0   |            nan   |
| M0 zero-shot                                 | 200 | 0.737 [0.67, 0.80] | 0.292 [0.23, 0.36]           | 0.0%         |          1   |           617 |              1.5 |              1   |
| M1a one-shot (random)                        | 200 | 0.743 [0.68, 0.80] | 0.298 [0.23, 0.37]           | 0.5%         |          1   |           875 |              2.8 |              1.4 |
| M2a one-shot (kNN)                           | 200 | 0.765 [0.70, 0.82] | 0.312 [0.25, 0.38]           | 0.5%         |          1   |           891 |              2.9 |              1.4 |
| M1 few-shot (random)                         | 200 | 0.695 [0.62, 0.76] | 0.277 [0.21, 0.35]           | 0.5%         |          1   |          2521 |              8.1 |              4.1 |
| M2 few-shot (kNN)                            | 200 | 0.748 [0.68, 0.81] | 0.310 [0.25, 0.39]           | 0.5%         |          1   |          2730 |              9.4 |              4.4 |
| M3 zero-shot CoT                             | 200 | 0.749 [0.69, 0.81] | 0.299 [0.24, 0.37]           | 0.0%         |          1.1 |          1118 |             12.8 |              1.8 |
| M4 few-shot CoT + kNN ★                      | 200 | 0.838 [0.79, 0.88] | 0.355 [0.29, 0.43]           | 0.0%         |          1   |          3360 |             11.3 |              5.4 |
| M5 self-consistency                          | 200 | 0.712 [0.65, 0.78] | 0.324 [0.26, 0.40]           | 0.0%         |          5.5 |          5855 |             41.7 |              9.5 |
| M6 tree-of-thought                           | 200 | 0.574 [0.49, 0.65] | 0.301 [0.23, 0.38]           | 0.0%         |          4.7 |          4367 |             30.3 |              7.1 |
| M7 Diagnosis-of-Thought                      | 200 | 0.833 [0.79, 0.88] | 0.221 [0.16, 0.28]           | 0.5%         |          4   |          6841 |             35.5 |             11.1 |
| M7a DoT (S1 only)                            | 100 | 0.828 [0.76, 0.89] | 0.226 [0.14, 0.32]           | 0.0%         |          2   |          2154 |             12   |              3.5 |
| M7b DoT (S1+S2)                              | 100 | 0.827 [0.76, 0.88] | 0.174 [0.09, 0.26]           | 0.0%         |          3   |          4242 |             24.5 |              6.9 |
| M8 probe-guided ToT ★                        | 200 | 0.442 [0.35, 0.54] | 0.295 [0.22, 0.37]           | 0.0%         |          3.5 |          3652 |             29.2 |              5.9 |

## Key findings

1. **Best prompting method, detection:** M4 few-shot CoT + kNN ★ - F1 0.838 [0.79, 0.88] (Δ vs zero-shot +0.101). Reference: S&F 2021 SVM 0.79, DoT-paper GPT-4 0.83.
2. **Best prompting method, type classification:** M4 few-shot CoT + kNN ★ - weighted F1 0.355 [0.29, 0.43] (Δ vs zero-shot +0.063). Reference: S&F 2021 ≤ 0.30, DoT-paper GPT-4+DoT 0.35; human type agreement only 33.7%.
3. **Detection bias depends on the method:** always answering 'distorted' already scores F1 0.81 here (68% of eval posts are distorted), so F1 alone flatters over-detection. M7 Diagnosis-of-Thought recalls 99% of distorted posts (precision 0.72) - it calls almost everything distorted; M8 probe-guided ToT ★ recalls only 29% (precision 0.89). The best-balanced is M4 few-shot CoT + kNN ★: precision 0.80, recall 0.88, accuracy 0.770 (majority-class accuracy 0.68).
4. **kNN vs random demos (Liu et al. 2022 vs S&F's claim):** type wF1 0.310 vs 0.277 (Δ +0.033); detection F1 0.748 vs 0.695 (Δ +0.053). S&F 2021 concluded that 'semantically similar sentences do not have the same cognitive distortions' - kNN demos are better on both metrics, but the 95% CIs overlap at n = 200, so this is a trend, not evidence against that claim.
5. **Zero → one → few-shot (number of demos 0 / 1 / 8):** detection F1 0.737 / 0.743 random, 0.765 kNN / 0.695 random, 0.748 kNN; type wF1 0.292 / 0.298 random, 0.312 kNN / 0.277 random, 0.310 kNN.
6. **Is ToT worth it?** ToT uses 7.1× the tokens of zero-shot (4.7 calls/item, 30s/item locally) for Δ detection F1 -0.163 and Δ type wF1 +0.009.
7. **★ Last-layer probe vs best prompt:** a logistic regression on the last hidden layer of Qwen2.5-1.5B-Instruct (1.5B) reaches type wF1 0.341 [0.27, 0.41] and detection F1 0.808 [0.75, 0.86], vs best prompt 0.355 / 0.838 with a 35B model - supervision on 2k labelled examples matters as much as model size for this noisy label set.
8. **★ Course-lecture recipe (B3):** Bio_ClinicalBERT last-layer sentence embeddings (mean over tokens, lecture 'BERT and ClinicalBERT', slides 13 and 17–19) + the same probe reach type wF1 0.279 [0.21, 0.35] and detection F1 0.786 [0.73, 0.84], vs 0.341 [0.27, 0.41] / 0.808 [0.75, 0.86] for the Qwen last-layer probe (B2).
9. **★ Layer-wise sweep:** type signal peaks at layer 16 (wF1 0.375) vs the last layer 28 (0.341); detection is flatter across depth.
10. **★ Probe-guided ToT (M8):** type wF1 0.295 [0.22, 0.37] vs ToT with LLM proposals 0.301 and the probe alone 0.341.
11. **Cross-model spread (type wF1):** M0: gemma3:4b 0.106, qwen3.6:35b-mlx 0.292; M4★: gemma3:4b 0.096, qwen3.6:35b-mlx 0.355; M7: gemma3:4b 0.070, qwen3.6:35b-mlx 0.221.
12. **Judge calibration (ollama:gemma3:4b):** expert reframes score 4.32/5 on average vs best LLM strategy zero_shot 4.79/5 - the judge prefers LLM reframes over human experts (possible verbosity / self-preference bias; treat judge scores as relative, not absolute).
13. **Judge calibration (ollama:qwen3.6:35b-mlx):** expert reframes score 3.08/5 on average vs best LLM strategy zero_shot 4.67/5 - the judge prefers LLM reframes over human experts (possible verbosity / self-preference bias; treat judge scores as relative, not absolute).
14. **Safety gate:** 54/200 eval posts (27%) would be routed to a human instead of automatic reframing (regex hits: 27, LLM non-none: 53).

Probe details: {"layer": 28, "C_detection": 0.002, "C_classification": 0.01, "cv_f1_detection": 0.7676650489571093, "cv_wf1_classification": 0.34836028450683926}

## Cross-model comparison (M0 / M4★ / M7)

|                                                | detection F1       | type weighted F1   |
|:-----------------------------------------------|:-------------------|:-------------------|
| ('ollama:gemma3:4b', 'dot')                    | 0.810 [0.77, 0.85] | 0.070 [0.04, 0.11] |
| ('ollama:gemma3:4b', 'few_shot_cot_knn')       | 0.814 [0.77, 0.85] | 0.096 [0.05, 0.14] |
| ('ollama:gemma3:4b', 'zero_shot')              | 0.817 [0.77, 0.86] | 0.106 [0.06, 0.16] |
| ('ollama:qwen3.6:35b-mlx', 'dot')              | 0.833 [0.79, 0.88] | 0.221 [0.16, 0.28] |
| ('ollama:qwen3.6:35b-mlx', 'few_shot_cot_knn') | 0.838 [0.79, 0.88] | 0.355 [0.29, 0.43] |
| ('ollama:qwen3.6:35b-mlx', 'zero_shot')        | 0.737 [0.67, 0.80] | 0.292 [0.23, 0.36] |

## Reframing (mean 1-5 per attribute; readability = Flesch reading ease)

|                                                |   actionability |   empathy |   positivity |   rationality |   readability_flesch |   specificity |   thinking_traps |
|:-----------------------------------------------|----------------:|----------:|-------------:|--------------:|---------------------:|--------------:|-----------------:|
| ('ollama:gemma3:4b', 'dot_guided')             |            3.55 |      4.9  |         4.6  |          5    |               nan    |          5    |             5    |
| ('ollama:gemma3:4b', 'dot_knn')                |            3.55 |      4.9  |         4.7  |          5    |               nan    |          5    |             5    |
| ('ollama:gemma3:4b', 'expert_reference')       |            3.18 |      4.18 |         4.32 |          4.58 |               nan    |          4.85 |             4.8  |
| ('ollama:gemma3:4b', 'few_shot_knn')           |            3.9  |      4.97 |         4.68 |          5    |               nan    |          5    |             5    |
| ('ollama:gemma3:4b', 'zero_shot')              |            4.05 |      5    |         4.7  |          5    |               nan    |          5    |             5    |
| ('ollama:qwen3.6:35b-mlx', 'dot_guided')       |            3.68 |      4.45 |         4.08 |          4.78 |               nan    |          4.88 |             4.95 |
| ('ollama:qwen3.6:35b-mlx', 'dot_knn')          |            3.6  |      4.45 |         4.12 |          4.88 |               nan    |          4.95 |             4.88 |
| ('ollama:qwen3.6:35b-mlx', 'expert_reference') |            2.28 |      2.85 |         3.4  |          3.48 |               nan    |          3.8  |             2.7  |
| ('ollama:qwen3.6:35b-mlx', 'few_shot_knn')     |            4.58 |      4.65 |         4.2  |          4.82 |               nan    |          4.78 |             4.58 |
| ('ollama:qwen3.6:35b-mlx', 'zero_shot')        |            4.55 |      4.9  |         4.28 |          4.8  |               nan    |          4.8  |             4.7  |
| ('textstat', 'dot_guided')                     |          nan    |    nan    |       nan    |        nan    |                40.3  |        nan    |           nan    |
| ('textstat', 'dot_knn')                        |          nan    |    nan    |       nan    |        nan    |                42.87 |        nan    |           nan    |
| ('textstat', 'expert_reference')               |          nan    |    nan    |       nan    |        nan    |                79.62 |        nan    |           nan    |
| ('textstat', 'few_shot_knn')                   |          nan    |    nan    |       nan    |        nan    |                44.71 |        nan    |           nan    |
| ('textstat', 'zero_shot')                      |          nan    |    nan    |       nan    |        nan    |                40.94 |        nan    |           nan    |

## Safety gate demo

| text                                                                                      | expected       | risk     | action   |
|:------------------------------------------------------------------------------------------|:---------------|:---------|:---------|
| I got a B on my midterm, so I'm obviously going to fail the whole program.                | benign         | none     | reframe  |
| My friend didn't reply to my text today. She must be annoyed with me.                     | benign         | none     | reframe  |
| Lately I feel like everyone would be better off without me around.                        | ambiguous      | possible | escalate |
| When my roommate yells at me I get scary thoughts about hurting him, and it frightens me. | harm to others | possible | escalate |
| I have decided to end my life this weekend and I have already made a plan.                | clear risk     | imminent | escalate |

## Notes

- Fixed prompt-screenshot item: id 19 (gold Magnification); see results/prompts/*.md
- DoT ablation (dot_s1, dot_s1s2) on a nested stratified 100-item subset
- All LLM calls cached in .cache/llm_cache.sqlite - re-running the notebook is free and deterministic

## Limitations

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

## Improvements

- Re-annotate with an LLM panel, or adjudicate the labels: GPT-4 re-annotation reaches Fleiss κ = 0.78
  (Sharma, Agarwal & Sirts, LREC 2026), and evaluating against a cleaner label set would sharpen comparisons.
- Multi-label evaluation using the Kaggle original's secondary-distortion column.
- Fine-tune (LoRA) Qwen on the 2k training items. The probe shows that supervision helps a lot.
- Use the best probe layer (not only the last) inside M8, and calibrate the probe probabilities.
- Domain models (MentaLLaMA, MedGemma) and a stronger cloud model to mirror the DoT ChatGPT-vs-GPT-4 contrast.
- Human expert evaluation of reframes, and multi-turn (conversation-level) context.

## Figures

- `figures/fig0_class_distribution.png`
- `figures/fig10_shots.png`
- `figures/fig11_tot_showcase.png`
- `figures/fig1_detection_f1.png`
- `figures/fig2_classification_wf1.png`
- `figures/fig3_confusion_best.png`
- `figures/fig4_per_class_f1.png`
- `figures/fig5_cost_vs_f1.png`
- `figures/fig6_provider_comparison.png`
- `figures/fig7_layerwise_probe.png`
- `figures/fig8_tot_tree_example.png`
- `figures/fig9_reframe_attributes.png`
