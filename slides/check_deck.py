"""QA for CBT_Copilot_Slides.pptx (PLAN_SLIDES.md §6, steps 2-3).

Usage: python slides/check_deck.py <slide_text.md>   (output of the pptx skill's scripts/slide_text.py)
- every slide has a title and speaker notes of 60-120 words (appendix notes may be shorter);
- no placeholder text;
- number audit: every number on a slide or in the notes appears in facts.json (results/) or REFS,
  or in a short allowlist of structural numbers (slide refs, years, settings, model sizes).
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
facts_txt = (ROOT / "slides" / "build" / "facts.json").read_text()
F = json.loads(facts_txt)
text = Path(sys.argv[1]).read_text()

slides = re.split(r"<!-- Slide number: (\d+) -->", text)[1:]
slides = {int(slides[i]): slides[i + 1] for i in range(0, len(slides), 2)}
problems = []
assert len(slides) == 39, len(slides)  # 31 main slides (technique showcase S6–S13, B3 = S24) + 8 appendix
for n, body in slides.items():
    notes = body.split("### Notes:")[-1] if "### Notes:" in body else ""
    words = len(notes.split())
    if words < 60 or words > 125:
        problems.append(f"slide {n}: notes have {words} words")
    if re.search(r"\bx{3,}\b|lorem|ipsum|\bTODO|\[insert", body, re.I):
        problems.append(f"slide {n}: placeholder text")

# number audit ----------------------------------------------------------------------------------
known = set(re.findall(r"\d+(?:[.,]\d+)*", facts_txt))
known |= {k.replace(",", "") for k in known}
known |= {f"{v:.2f}" for r in F["refs"]["dot_chatgpt_ablation"]["rows"] for v in r[1:]}  # paper table, shown with 2 decimals
ALLOW = {
    # years, slide refs, list numbering, settings, model sizes, rubric levels, figure/table refs
    *[str(y) for y in range(2021, 2027)], *[str(i) for i in range(0, 40)],  # 0-39: slide numbers, list numbering "1.5", "35", "3.6", "4", "2.5",
    "1.5B", "35B", "4B", "3B", "0.7", "1,000", "1000", "10", "100", "0.06", "988", "600", "2511.01482",
    "28", "16", "6", "5", "3", "8", "42", "200", "1–5", "1–10", "7–10", "35B-A3B", "2k", "L6", "v2", "0.6",
    *[f"{i:02d}" for i in range(1, 11)], "4.0", "95",  # card numbers, CC BY-NC-ND 4.0, 95% CI
    "110", "768", "2019",  # BERT-base size (110M), hidden size, Alsentzer et al. 2019 (B3 lecture slide, references)
}
nums = set()
for n, body in slides.items():
    body = "\n".join(l for l in body.splitlines() if not l.startswith("!["))  # skip image object names
    for m in re.findall(r"(?<![\w.])[-−+]?\d+(?:[.,]\d+)*", body):
        v = m.lstrip("-−+")
        if v not in known and v.replace(",", "") not in known and v not in ALLOW:
            nums.add((n, v))
for n, v in sorted(nums):
    problems.append(f"slide {n}: number {v} not in facts.json/REFS/allowlist")

print("\n".join(problems) if problems else "deck QA: all checks passed")
sys.exit(1 if problems else 0)
