# Slides Plan: "CBT Co-pilot" deck (to be saved as `LLM_TUTORIAL/PLAN_SLIDES.md`)

## Context

`INSTRUCTIONS.md` requires two deliverables: an executed notebook and **slides (.pptx or .pdf)**. The slides must explain:
- the healthcare issue;
- the dataset;
- the prompts that were engineered;
- the methods;
- an evaluation of the results;
- ideas for improvement.

The deck must also **compare and contrast** the LLM results (presentation rubric, 2 pts) and **highlight bonus work**.

`PLAN_CODE.md` has been executed. Everything the deck needs is already in `results/`:
- `RESULTS.md` and `metrics_summary.csv`;
- `figures/fig0–fig9`;
- `prompts/*.md`, `predictions/`, `probe/`, `reframe/` and `safety/`.

This plan is for a separate **presentation agent**. It should:
- build a new deck from `results/` only, plus the citations in `PLAN_CODE.md` §1a–1d;
- use a **visibly different design** from the previous project's deck (`../MIMIC_NLP/MIMICNLP_Tutorial_Slides.pptx`).

**Decisions made by the user:**
- **Design:** "Plum + speech bubbles".
- **Length:** about 20 main slides plus an appendix, with speaker notes.
- **Session scope:** this session only saves this file as `PLAN_SLIDES.md`. The deck is built later by the presentation agent.

**Facts the agent must respect:**
- The primary model is **local `ollama:qwen3.6:35b-mlx` with thinking disabled**. `gemma3:4b` is the comparison model and first judge.
- **No cloud model was run** (no API keys). Never imply that OpenAI or Gemini results exist.
- API cost is $0. Tokens are the cost proxy.

---

## 1. Inputs and content rules

- **Read only:**
  - `results/` (RESULTS.md, metrics_summary.csv, figures/, prompts/, probe/, reframe/, safety/);
  - `PLAN_CODE.md` §1 for paper numbers and citations;
  - `INSTRUCTIONS.md` for the rubric.
- **Every number on a slide comes from `results/`.** A script extracts the numbers into `facts.json` (§5). The only exception is paper reference numbers (S&F 2021, DoT paper, LREC 2026), which live in a `REFS` constant with their citation.
  - Do not invent statistics, for example about the CBT access gap. Make qualitative claims only.
- **Dataset quotes** are public posts. Trim them to ≤ 40 words with "…".
- Reframing text comes from Sharma et al. 2023 (**CC BY-NC-ND 4.0**). Quote it verbatim, add a license footnote, and never paraphrase or modify the expert reframes.
- **Safety messages:** use only the 5 synthetic, non-graphic messages from `results/safety/safety_demo.csv`.
- **Title-slide author line:** ask the user for name, course and date. If none is given, omit the line. Never ship placeholder text.
- **Titles state the takeaway.** At most 60 characters, sentence case, no trailing period.
- The figures have their own baked-in titles. Keep them; the slide title states the conclusion and the figure title stays descriptive.

## 2. Rubric coverage map (check before shipping)

| Requirement | Slides |
|---|---|
| Healthcare issue | S2, S3 |
| Medical dataset | S4 (+ reframing/safety data on S18–S20) |
| Prompts engineered | S6, S7, S8, S9, A3, A5 |
| Methods employed | S5–S9, S16 |
| Evaluation | S10–S14, S17, S19, S20, A1, A2 |
| Ideas for improvement | S22 |
| Compare & contrast (presentation rubric) | S10 scoreboard, S11–S14, S17, S19 |
| CoT **and** ToT (full marks) | S6 (CoT, self-consistency), S8 (ToT), S9 (DoT) |
| Several ICL / few-shot methods (Level 3) | S6 (zero-shot, random, kNN) |
| ★ Bonus, highlighted | ★ badge on S7, S15–S17 and S19; green divider S15; bonus scorecard S17 |

---

## 3. Design system: "Plum + speech bubbles"

### 3a. Differences from the MIMIC deck (must hold)

| | MIMIC deck (old) | CBT deck (new) |
|---|---|---|
| Background | off-white `FBFBF8` everywhere | **white** content slides; **plum** title and closing slides; **dark-green** ★ divider |
| Headings | Georgia serif 40pt, navy | **Arial Bold** 32pt, ink |
| Accent | blue `2A78D6` + vertical bar beside titles | plum/violet. **No bars, stripes or title underlines** |
| Motif | accent bar | **speech bubbles** (patient, model, expert) + **pill chips** for method families |
| Section dividers | navy divider per part | one green ★ BONUS divider; sections shown by kicker + footer nav |
| Figures | bare images | **figure cards** (rounded, soft shadow, colour matched to the figure surface) |
| Notes | none | speaker notes on every slide |

### 3b. Canvas, theme and colours

- **Canvas:** `pres.layout = "LAYOUT_WIDE"` (13.333 × 7.5 in). Margins ≥ 0.6 in.
- **Theme** (`THEME`, applied with the pptx skill's `apply_theme.js`):

| Slot | Hex | Use |
|---|---|---|
| dk1 | `1F1A26` | ink: body text and titles |
| lt1 | `FFFFFF` | content background |
| dk2 | `2B1A3F` | **plum**, dominant dark: title/closing backgrounds, prompt cards, stat numbers |
| lt2 | `F2EDF8` | lavender tint: cards and patient bubbles |
| accent1 | `6B4FA0` | violet: kickers, bubble outlines, current section in the nav |
| accent2 | `2A78D6` | ICL blue (same as the figures) |
| accent3 | `EB6834` | reasoning orange (same as the figures) |
| accent4 | `1BAF7A` | bonus green (same as the figures) |
| accent5 | `898781` | baseline grey (the figures' MUTED) |
| accent6 | `EDA100` | gold: R3 bar in fig9, "possible" risk |
| hlink / folHlink | `6B4FA0` / `4A3570` | links |

- **Extra hex values** (allowed only in hex-only options):
  - figure surface `FCFCFB`; card border `E2DAEE`; muted text `6E6878`; lavender-on-plum `CDBFE3`;
  - ★ divider background `0F4D3A`; bonus badge fill `0E7A55`; "imminent" risk `E34948`.
- **Family colour rule.** Family colours are for dots, chips and fills only, and must match `src/cbt_copilot/evaluate.py` `SERIES`.
  - For text in a family colour, use the dark variants: blue `1F5FAE`, orange `A8441A`, green `0E7A55`. Raw orange and green on white fail contrast.

### 3c. Typography

**Arial** for headings and body. **Courier New** for prompts and JSON. All three ship with macOS and Office, so they are QA-safe.

| Element | Spec |
|---|---|
| Kicker | 12pt bold caps, `charSpacing: 2`, violet |
| Slide title | 32pt bold, ink, 1 line (2 at most), same position on every content slide |
| Lead line | 18pt, muted |
| Body | 16pt (minimum 14) |
| Stat number | 48–60pt bold plum, with a 13pt muted label |
| Prompt / JSON | Courier New 14pt, ≤ 12 lines per card. **Cut lines rather than shrink the text.** Full prompts go in the appendix. |
| Footnote / source | 10–11pt muted |

### 3d. Layouts (`defineSlideMaster`, structured deck as in the pptx skill)

- **`TITLE_DARK`** (plum): placeholders for kicker, title and subtitle.
- **`CONTENT`** (white):
  - kicker at (0.6, 0.40);
  - title at (0.6, 0.70, w 12.1, h 0.75);
  - content area y 1.65 → 6.85;
  - footer: left `CBT Co-pilot · LLMs for healthcare` (10pt muted) and a slide number on the right.
- **`DIVIDER_BONUS`** (`0F4D3A`): kicker, title and body.
- **`CLOSING_DARK`** (plum): for the takeaways.
- **`APPENDIX`**: like `CONTENT`, with the kicker preset to `APPENDIX`.
- **Sections:** `pres.addSection` for Problem & data · Methods & prompts · Results · ★ Bonus · Reframing & safety · Conclusion · Appendix. Every `addSlide` sets `sectionTitle`.

### 3e. Motif components (helper functions in `build_deck.js`; every shape gets an `objectName`)

- **`patientBubble`** — the speech bubble used for patient quotes.
  - Native `wedgeRoundRectCallout` (tail bottom-left), fill lt2, no line.
  - Arial italic 16pt in plum, with a small `PATIENT` label (10pt violet) above.
  - On plum backgrounds the fill is white.
  - If the callout tail renders badly, use a `ROUNDED_RECTANGLE` plus a small rotated triangle.
- **`modelBubble`** — the speech bubble used for model output.
  - The same callout with `flipH: true` (tail bottom-right), white fill, 1.25pt violet outline.
  - Courier New for JSON, Arial for reframes. Label `MODEL · <method>`.
- **`expertBubble`** — the speech bubble used for expert reframes: same as `modelBubble` with a grey `898781` outline and an `EXPERT (human)` label.
- **`promptCard`** — a `ROUNDED_RECTANGLE` (rectRadius 0.12) in plum, with Courier New 14pt text in `EDE7F6`.
  - Small lavender role tags `[system]`, `[user]` and `[model output]`.
  - Optional numbered callout circles ①②③④ placed outside the card.
- **`figureCard(path, x, y, w)`** — a rounded rectangle, fill `FCFCFB`, border `E2DAEE` 0.75pt.
  - Soft outer shadow: blur 8, offset 2, angle 90, opacity 0.12, colour `2B1A3F`.
  - Image inset 0.12 in; height **computed from the PNG's real aspect ratio** (`sharp(path).metadata()`). Never stretch an image.
- **`statTile`** — an lt2 rounded card with the number, a label, and an optional Δ line in a dark family colour.
- **`chip(family, text)`** — a pill (rectRadius = h/2) with a tinted fill, a solid family dot and dark family text.
  - Tints: blue `E3EEFB`, orange `FCE6DC`, green `DDF3EA`, grey `EEEDEA`.
  - Results slides carry a top-right legend: `● ICL ● Reasoning ● ★ Bonus ◆ Baseline`.
- **`bonusBadge`** — a pill filled `0E7A55` with white bold `★ BONUS` (12pt), at a fixed position (x 11.25, y 0.38) on every bonus slide.
- **`sectionNav`** — centre of the footer, 10pt: `Problem · Methods · Results · ★ Bonus · Reframe & safety · Conclusion`. The current section is violet bold; the others are muted.
- **Flow arrows** — lines with `endArrowType: "triangle"` in violet, or chevron shapes.
- **Icons** (react-icons → sharp PNG ≥ 256 px, white on a coloured circle):
  - shield = safety gate; search = detect; tag = classify; message = reframe; cpu = probe; git-branch = ToT.

---

## 4. Slide-by-slide spec

Notation: **Sx · layout** — kicker — *title* — visual — content (sources in brackets). Speaker notes for every slide: 60–120 words, script-like, repeating the key numbers and the caveat.

### Problem & data
- **S1 · TITLE_DARK**
  - Kicker: `LLM TUTORIAL · GENERATIVE AI FOR HEALTHCARE`.
  - Title: *CBT Co-pilot*.
  - Subtitle: "Detecting, classifying and reframing cognitive distortions with prompting, reasoning and a last-layer probe".
  - White patient bubble: "I got a B on my midterm, so I'm obviously going to fail the whole program." Add a chip `thinking trap?`.
  - Bottom line (13pt lavender): `Public data only · 200 test posts · qwen3.6:35b local · ★ = bonus work`. Add the author line only if the user provides one.
- **S2 · CONTENT** — PROBLEM — *Spotting thinking traps is the core skill of CBT*
  - Left (3 short lines): CBT teaches patients to catch → check → change distorted thoughts; practice between sessions gets no feedback; the goal is a co-pilot that flags the trap, names it and suggests a reframe, as support and not a replacement for a clinician.
  - Right: a 4-node icon flow: **Safety gate → Detect → Classify → Reframe**, with one caption line under each node.
  - Chip: `Course tutorial · not a clinical or diagnostic tool`.
- **S3 · CONTENT** — PROBLEM — *Ten thinking traps the model must tell apart*
  - A 5 × 2 grid of lavender cards: bold name plus a definition of ≤ 12 words, taken from the prompt definitions in `prompts/zero_shot.md`.
  - Footer line: "+ No Distortion: facts or feelings without an unsupported negative inference".
- **S4 · CONTENT** — DATA — *2,530 therapist-Q&A posts, labelled by humans who often disagree*
  - Left: `figureCard(fig0)`.
  - Right: 4 stat tiles:
    - 2,024 train / 506 test;
    - 200 stratified eval posts (seed 42);
    - 68% of eval posts distorted;
    - human agreement 61% (distorted?) and 33.7% (type).
  - Two small cards:
    - "Reframing: Sharma et al. 2023, ~600 situation/thought pairs + expert reframes (CC BY-NC-ND 4.0)";
    - "Safety: 5 synthetic messages".
  - Source line: Shreevastava & Foltz 2021 (CLPsych), HF `danthareja/cognitive-distortion`.

### Methods & prompts
- **S5 · CONTENT** — METHODS — *Eleven methods across ICL, reasoning and ★ bonus*
  - Four columns, each headed by a family chip:
    - **ICL:** M0 zero-shot, M1 few-shot random (8 demos), M2 few-shot kNN (8 nearest, MiniLM).
    - **Reasoning:** M3 zero-shot CoT, M5 self-consistency (5 samples, vote), M6 tree-of-thought, M7 Diagnosis-of-Thought.
    - **★ Bonus:** M4 few-shot CoT + kNN, B2 last-layer probe, M8 probe-guided ToT.
    - **Baseline:** B1 S-BERT + SVM.
  - Bottom strip: "Same 200 posts · same JSON contract · T = 0 unless sampling" and the rubric tags (ICL → Level 3 · CoT + ToT → full · reasoning + ICL & last layer → bonus).
- **S6 · CONTENT** — PROMPTS — *One base prompt, four variations*
  - Left: a `promptCard` with an M0 excerpt from `prompts/zero_shot.md`: first role sentence, "Cognitive distortion types: …(10)", `Patient speech: """…"""`, and the JSON output line. Add callouts ① role ② definitions ③ input ④ JSON contract.
  - Under the card: a modelBubble with `{"distorted": false, "types": [], "evidence": ""}` for item 19 (gold: Magnification, so a miss; say so in the notes).
  - Right: 4 stacked "diff" mini-cards, each showing only what changes:
    - **M1:** + 8 random train demos;
    - **M2:** + 8 nearest demos, most similar last (Liu et al. 2022). Add a callout with the S&F claim "similar ≠ same distortion";
    - **M3:** + "Let's think step by step." (Kojima 2022);
    - **M5:** M3 × 5 at T = 0.7, then a majority vote (Wang 2023).
- **S7 · CONTENT + bonusBadge** — ★ REASONING + ICL — *Demos carry rationales from human evidence*
  - Left: a promptCard with **one distorted demo** from `prompts/few_shot_cot_knn.md`. The first demos there are No-Distortion, so search further down. Show the speech (trimmed), `Reasoning: Key evidence: "<distorted_part>". This matches <label>: <definition>.` and the JSON line.
  - Right, 3 points:
    - rationales come from the dataset's human-annotated `distorted_part`, not from an LLM;
    - No-Distortion demos get a fixed rationale;
    - 8 kNN demos plus CoT on the query.
  - Stat teaser: "Best prompt on both tasks: F1 0.838 · wF1 0.355".
- **S8 · CONTENT** — REASONING — *Tree-of-thought: propose, score, keep the best branch*
  - `figureCard(fig8)`, large on the left.
  - Right card:
    - ≤ 3 candidates + evidence (T = 0.7);
    - "No Distortion" is always a branch;
    - for/against → score 1–10 (T = 0);
    - keep scores ≥ 6; a 2nd type if within 1 point;
    - 4.7 calls per item (Yao et al. 2023).
- **S9 · CONTENT** — REASONING — *Diagnosis-of-Thought: a three-stage clinical interview*
  - A vertical chat of alternating bubbles: S1 subjectivity → S2 contrastive reasoning → S3 schema → final (yes/no + top-2 types + JSON).
  - Use the stage questions **verbatim, shortened with "…"**. Next to each, a ≤ 25-word excerpt of the model's answer for item 19 from `prompts/dot.md`.
  - Side note: "One multi-turn chat (the paper leaves this open) · 4 calls/item · 11.1× tokens vs M0" (Chen, Lu & Wang 2023).

### Results (each slide: family legend chips at top right)
- **S10 · CONTENT** — RESULTS — *Scoreboard: a ★ bonus method leads both tasks*
  - A native `addTable` with rows B1, B2★, M0–M8 (M7a/b are in A2).
  - Columns: method (family dot as a coloured ● run), detection F1 [95% CI], type wF1 [95% CI], calls/item, tokens/item, × tokens vs M0.
  - The best cell in each metric column is bold, dark green.
  - 14pt, row height about 0.36 in.
  - Footnote: "n = 200 · bootstrap 95% CI (1,000 resamples) · qwen3.6:35b-mlx, thinking off".
- **S11 · CONTENT** — RESULTS · DETECTION — *Detection: few-shot CoT + kNN ★ leads at F1 0.84*
  - Left: `figureCard(fig1)`, about 8.3 in wide.
  - Right: a stat tile "0.838 F1 · P 0.80 · R 0.88".
  - A warning card: "Always answering 'distorted' scores 0.81, so F1 alone rewards over-detection".
  - A mini precision/recall list: M7 DoT 0.72 / 0.99 · M4★ 0.80 / 0.88 · M8★ 0.89 / 0.29.
- **S12 · CONTENT** — RESULTS · CLASSIFICATION — *Naming the trap is hard: best weighted F1 0.355*
  - `figureCard(fig2)`.
  - Side tiles: M4★ 0.355 [0.29, 0.43] vs M0 0.292 (+0.063); top-2 accuracy 0.375.
  - References: S&F ≤ 0.30 · DoT-paper GPT-4 + DoT 0.346 · human type agreement 33.7%, labelled "context, not a ceiling".
  - Note: DoT detects well but types poorly (0.221).
- **S13 · CONTENT** — RESULTS · COST — *More reasoning tokens did not buy more accuracy*
  - `figureCard(fig5)`, about 9.9 in wide.
  - Right column, 4 compact tiles:
    - ToT 7.1× tokens → Δ F1 −0.163 / Δ wF1 +0.009;
    - Self-consistency 9.5× → −0.025 / +0.032;
    - M4★ 5.4× → +0.101 / +0.063 (best return);
    - kNN vs random demos +0.053 / +0.033, a trend only because the CIs overlap.
- **S14 · CONTENT** — RESULTS · MODELS — *Model size matters more for naming than for spotting*
  - `figureCard(fig6)`.
  - Side:
    - gemma3:4b detection F1 0.81–0.82, but recall = 1.0 (it flags everything, the same as the always-distorted baseline);
    - type wF1 0.07–0.11 vs 0.22–0.36 for the 35B model;
    - "Cloud models plug into the same code path; not run (no API keys)".

### ★ Bonus
- **S15 · DIVIDER_BONUS** — `★ BONUS` — *Reasoning + ICL, and reading the model's last layer*
  - A bonus index list, each item with its slide number:
    - M4 few-shot CoT + kNN (S7);
    - B2 last-layer probe + layer sweep (S16);
    - M8 probe-guided ToT (S17);
    - R3 DoT + kNN reframing (S19).
- **S16 · CONTENT + bonusBadge** — ★ LAST LAYER — *A 1.5B model's last layer rivals a 35B prompt*
  - Top-left flow: post → Qwen2.5-1.5B-Instruct (frozen) → masked mean-pool of the final hidden layer → standardise → logistic regression (balanced, C by 5-fold CV).
  - Bottom-left: 2 comparison tiles. Type wF1 0.341 (probe, 1.5B) vs 0.355 (best prompt, 35B); detection 0.808 vs 0.838.
  - Right: `figureCard(fig7)`, with the callout "type signal peaks at layer 16 (wF1 0.375) vs last layer 28 (0.341)".
- **S17 · CONTENT + bonusBadge** — ★ BONUS SCORECARD — *What the bonus work bought, and one honest miss*
  - 4 cards, each with a verdict chip:
    - M4 ✓ best on both tasks;
    - B2 ✓ near-best with supervision on 2k items;
    - layer sweep ✓ mid-depth layers carry the most type signal;
    - M8 ✗ type wF1 0.295 and detection recall 0.29: the probe's branches lose to "No Distortion".
  - One-line lesson: supervision on labelled data matters as much as model size.

### Reframing & safety
- **S18 · CONTENT** — PIPELINE — *One post through the co-pilot, end to end*
  - Use eval item 479 (gold: Mind Reading) from `reframe/examples.md`.
  - Patient bubble with the trimmed post, then a horizontal 4-step chip strip:
    - gate `none` → reframe;
    - detect `distorted`;
    - classify **Mind Reading**, with an evidence quote;
    - reframe.
  - Model bubble with the verbatim reframe.
- **S19 · CONTENT + bonusBadge** — REFRAMING — *LLM judges prefer LLM reframes, even over experts*
  - Top: strategy chips R0 zero-shot · R1 few-shot kNN · R2 DoT-guided · R3 DoT + kNN ★.
  - Left: `figureCard(fig9)`.
  - Right tiles:
    - gemma3:4b judge: experts 4.32 vs best LLM 4.79;
    - qwen3.6 judge: experts 3.08 vs 4.67;
    - readability (Flesch): experts 79.6 vs LLM 40–45 (harder to read).
  - Verdict: possible verbosity or self-preference bias, so read the scores as relative.
  - Footnote: Sharma et al. 2023 attributes; CC BY-NC-ND 4.0.
- **S20 · CONTENT** — SAFETY — *A safety gate sends crisis language to humans first*
  - Left: the 5 synthetic messages as small patient bubbles, each with a risk pill (none grey · possible gold · imminent red) and the action (reframe / escalate).
  - Right:
    - big stat **27%**, "of the 200 eval posts would go to a human (54/200; regex 27, LLM 53)";
    - a card with the fixed escalation text (professional / 988 Suicide & Crisis Lifeline (US) / local emergency services).

### Conclusion
- **S21 · CLOSING_DARK** — TAKEAWAYS — *What we learned*
  - 5 numbered takeaways in white/lavender, each with one number:
    1. reasoning + ICL ★ is best (0.838 / 0.355);
    2. F1 hides over-detection (always-distorted 0.81, DoT recall 0.99);
    3. ToT and self-consistency cost 7–10× the tokens for little gain;
    4. a last-layer probe ★ on 1.5B ≈ the best 35B prompt;
    5. LLM judges over-rate LLM reframes.
- **S22 · CONTENT** — NEXT STEPS — *Limits of this study and how to improve it*
  - Two columns of lavender cards.
  - **Limitations:**
    - label noise (33.7% type agreement);
    - single label only;
    - n = 200 (CIs about ±0.06);
    - possible contamination (public since 2021);
    - LLM-as-judge not validated by clinicians;
    - local models only;
    - not a clinical tool.
  - **Improvements:**
    - LLM re-annotation (κ = 0.78, Sharma, Agarwal & Sirts, LREC 2026);
    - multi-label evaluation with the Kaggle secondary labels;
    - LoRA fine-tuning of Qwen on 2k items;
    - use the best probe layer inside M8, and calibrate it;
    - domain or cloud models (MentaLLaMA, MedGemma, GPT/Gemini);
    - human expert rating of reframes;
    - multi-turn context.

### Appendix (APPENDIX layout)
- **A1** Error analysis: `fig3` confusion (square card, left) + `fig4` per-class F1 (right). The agent writes the title **after viewing both figures**, naming the strongest pattern. Add the contamination note.
- **A2** DoT ablation: a **native** clustered bar chart (`addChart`), detection F1 and type wF1 for S1 / S1+S2 / full (n = 100 nested subset; full = 200). Add a side note with the paper's Table 3 ChatGPT numbers for contrast.
- **A3** *Same post, eleven answers*: a table of the parsed prediction for item 19 (gold: Magnification) taken from each `prompts/*.md` header line.
- **A4** Reframing showcase: item 152, R0–R3 + the expert reframe as bubbles (verbatim from `reframe/examples.md`).
- **A5** Full ToT propose/evaluate and DoT S1–S3 prompt excerpts (two promptCards).
- **A6** Reproducibility:
  - the models table (README);
  - seed 42, EVAL_N 200, K = 8, SC_N 5, ToT threshold 6;
  - the SQLite cache;
  - the run commands.
- **A7** References:
  - Shreevastava & Foltz 2021;
  - Chen, Lu & Wang 2023 (DoT);
  - Sharma et al. 2023 (reframing);
  - Liu et al. 2022;
  - Kojima et al. 2022;
  - Wang et al. 2023;
  - Yao et al. 2023;
  - Sharma, Agarwal & Sirts 2026;
  - the Qwen2.5 / Qwen3.6 / Gemma 3 / MiniLM model cards.

---

## 5. Build pipeline and files

```
LLM_TUTORIAL/
  PLAN_SLIDES.md                 # this plan
  slides/
    package.json                 # pptxgenjs, sharp, react-icons, react, react-dom (npm install here)
    extract_facts.py             # results/ -> slides/build/facts.json (run with .venv python + pandas)
    build_deck.js                # THEME, layouts, components, S1-S22 + A1-A7, notes
    build/                       # facts.json, icon PNGs, renders (gitignored)
  CBT_Copilot_Slides.pptx        # deliverable (same naming pattern as MIMIC)
  CBT_Copilot_Slides.pdf         # deliverable
```

1. **Load skills first:** `anthropic-skills:pptx` (pptxgenjs gotchas, structured decks, QA) and `dataviz` (for the native A2 chart: same axis and label style as the figures).
2. **`extract_facts.py`** builds `facts.json`:
   - every metric with its CI from `metrics_summary.csv` (filter on provider/model/method/task/metric);
   - probe peaks from `probe/layerwise_probe.csv`;
   - safety counts;
   - judge means and Flesch scores from `reframe/reframe_scores.csv`;
   - prompt excerpts and item-19 predictions from `prompts/*.md`;
   - reframes from `reframe/examples.md`.
   - It **asserts** that the headline numbers equal the values in RESULTS.md (0.838, 0.355, 0.341, 0.375, 54/200 …) and rounds them the way they are displayed.
3. **`build_deck.js`:**
   - reads `facts.json` (no hard-coded result numbers);
   - defines the THEME, layouts and components (§3);
   - adds sections and slides with `addNotes` on each;
   - runs `writeFile`, then `applyTheme`.

## 6. Verification

1. Run `node slides/build_deck.js`, then the pptx skill's `scripts/office/validate.py CBT_Copilot_Slides.pptx`. It must pass.
2. Run `scripts/slide_text.py` and grep for `TODO|lorem|xxx|\[insert` (no hits allowed). Check that all 22 + 7 slides are present with notes.
3. **Number audit:** a small script checks that every number in the `slide_text` output appears in `facts.json` or `REFS`.
4. **Render:**
   - `soffice --headless --convert-to pdf` (installed at `/opt/homebrew/bin/soffice`);
   - rasterize with `pdftoppm`, which is **not installed**: ask the user before running `brew install poppler`. The fallback is `pymupdf` in `.venv`;
   - inspect **every** slide image against the skill's QA checklist: overflow first, then overlaps, title position the same across slides, margins ≥ 0.5 in, unstretched figures, bubble tails correct, contrast on plum/green.
   - Fix, re-render the changed slides, and stop.
5. Walk through the rubric table in §2: every row is backed by a slide, and every bonus slide has the ★ badge.
6. Open the .pptx in Microsoft PowerPoint (installed) to spot-check fonts and shapes. Export the final PDF with LibreOffice; Arial and Courier New are installed, so it is faithful.
7. Compare side by side with the MIMIC deck (§3a table): no Georgia, no off-white background, no accent bars.
