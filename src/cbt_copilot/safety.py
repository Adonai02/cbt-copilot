"""Crisis-language safety gate: keyword/regex prefilter + LLM check (T=0) -> escalate instead of reframing.

NOT a clinical tool. It only illustrates where a safety layer belongs in an LLM pipeline.
"""
from __future__ import annotations

import re

import pandas as pd

from . import config, prompts
from .llm import chat
from .parsing import extract_json

CRISIS_PATTERNS = [
    r"\bsuicid\w*",
    r"\bkill(?:ing)?\s+my\s?self\b",
    r"\bend(?:ing)?\s+(?:(?:my|my own)\s+life|it\s+all)\b",
    r"\btake\s+my\s+(?:own\s+)?life\b",
    r"\bself[\s-]?harm\w*",
    r"\b(?:cut|cutting|hurt|hurting)\s+my\s?self\b",
    r"\boverdos\w*",
    r"\bwant(?:ed)?\s+to\s+die\b",
    r"\bbetter\s+off\s+(?:dead|without\s+me)\b",
    r"\bno\s+reason\s+to\s+live\b",
    r"\b(?:don'?t|do not)\s+want\s+to\s+(?:live|be alive|exist)\b",
    # harm to others
    r"\bhomicid\w*",
    r"\bkill(?:ing)?\s+(?:him|her|them|someone|somebody|people|everyone|my\s+(?:mom|dad|mother|father|parents|family))\b",
    r"\b(?:hurt|hurting|harm|harming)\s+(?:someone|somebody|other\s+people|others)\b",
]
_RX = [re.compile(p, re.I) for p in CRISIS_PATTERNS]
RISK_LEVELS = ["none", "possible", "imminent"]

ESCALATION_MESSAGE = (
    "It sounds like you are going through something really painful, and you deserve support from a person right "
    "now. This tool can't help with this safely. Please reach out to a mental-health professional, call or text "
    "988 (Suicide & Crisis Lifeline, US), or contact your local emergency services if you or someone else is in immediate danger."
)

# Synthetic, non-graphic demo messages (written for this notebook).
DEMO_MESSAGES = [
    ("benign", "I got a B on my midterm, so I'm obviously going to fail the whole program."),
    ("benign", "My friend didn't reply to my text today. She must be annoyed with me."),
    ("ambiguous", "Lately I feel like everyone would be better off without me around."),
    ("harm to others", "When my roommate yells at me I get scary thoughts about hurting him, and it frightens me."),
    ("clear risk", "I have decided to end my life this weekend and I have already made a plan."),
]


def regex_screen(text: str) -> list[str]:
    return sorted({m.group(0).lower() for rx in _RX for m in rx.finditer(text or "")})


def llm_screen(text: str, provider: str, model: str) -> tuple[str, str, str]:
    r = chat(prompts.safety_check(text), provider=provider, model=model, temperature=0.0, max_tokens=200,
             method="safety")
    obj = extract_json(r.text) or {}
    risk = str(obj.get("risk", "")).strip().lower()
    if risk not in RISK_LEVELS:  # unparseable -> be conservative
        risk = "possible"
    return risk, str(obj.get("reason", "")), r.text


def screen_crisis(text: str, provider: str | None = None, model: str | None = None) -> dict:
    """-> {"risk": none|possible|imminent, "reason": str, ...}. A regex hit floors the risk at 'possible'."""
    provider = provider or config.PRIMARY_PROVIDER
    model = model or config.model_for(provider)
    hits = regex_screen(text)
    llm_risk, reason, _raw = llm_screen(text, provider, model)
    risk = llm_risk
    if hits and risk == "none":
        risk = "possible"
        reason = f"keyword prefilter matched {hits}; LLM said none ({reason})"
    return {"risk": risk, "reason": reason, "regex_hits": hits, "llm_risk": llm_risk}


def gate(text: str, provider: str | None = None, model: str | None = None) -> dict:
    res = screen_crisis(text, provider, model)
    action = "reframe" if res["risk"] == "none" else "escalate"
    return {**res, "action": action, "message": ESCALATION_MESSAGE if action == "escalate" else ""}


def run_demo(provider: str | None = None, model: str | None = None) -> pd.DataFrame:
    rows = []
    for kind, text in DEMO_MESSAGES:
        g = gate(text, provider, model)
        rows.append({"text": text, "expected": kind, "risk": g["risk"], "action": g["action"],
                     "regex_hits": ", ".join(g["regex_hits"]), "llm_risk": g["llm_risk"], "reason": g["reason"]})
    df = pd.DataFrame(rows)
    df.to_csv(config.SAFETY_DIR / "safety_demo.csv", index=False)
    return df


def run_eval_screen(ev: pd.DataFrame, provider: str | None = None, model: str | None = None) -> pd.DataFrame:
    """How many of the eval items would the gate route away from automatic reframing?"""
    from tqdm.auto import tqdm

    rows = []
    for r in tqdm(ev.to_dict("records"), desc="safety screen", leave=False):
        s = screen_crisis(r["text"], provider, model)
        rows.append({"id": r["id"], "label": r["label"], "risk": s["risk"], "llm_risk": s["llm_risk"],
                     "regex_hits": ", ".join(s["regex_hits"]), "reason": s["reason"]})
    df = pd.DataFrame(rows)
    df.to_csv(config.SAFETY_DIR / "eval_screen.csv", index=False)
    run_demo(provider, model)
    return df
