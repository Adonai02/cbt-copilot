"""Robust extraction of the JSON answer + normalization of free-text labels to the 11 classes."""
from __future__ import annotations

import difflib
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from .data import DISTORTION_LABELS, LABELS, NO_DISTORTION

UNPARSED = "UNPARSED"


@dataclass
class Prediction:
    id: int
    distorted: bool | None
    types: list[str]
    primary: str
    evidence: str = ""
    rationale: str = ""
    raw: str = ""
    parse_ok: bool = True
    method: str = ""
    provider: str = ""
    model: str = ""
    usage: dict = field(default_factory=dict)

    @property
    def top2(self) -> list[str]:
        """Label set used for top-2 accuracy."""
        return self.types[:2] if self.types else [NO_DISTORTION]

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Prediction":
        return cls(**{k: d.get(k) for k in cls.__dataclass_fields__ if k in d})


# ----------------------------------------------------------------------------- JSON extraction
_DECODER = json.JSONDecoder()


def _repair(s: str) -> str:
    s = s.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    s = re.sub(r"\bTrue\b", "true", s)
    s = re.sub(r"\bFalse\b", "false", s)
    s = re.sub(r"\bNone\b", "null", s)
    s = re.sub(r",\s*([}\]])", r"\1", s)  # trailing commas
    return s


def extract_json(text: str) -> dict | None:
    """Return the last top-level JSON object in `text` (handles code fences, prose around it)."""
    if not text:
        return None
    for candidate in (text, _repair(text)):
        best = None  # (end, -start, obj)
        for m in re.finditer(r"\{", candidate):
            i = m.start()
            try:
                obj, end = _DECODER.raw_decode(candidate, i)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                key = (end, -i)  # raw_decode returns the absolute end index; prefer latest end, then outermost
                if best is None or key > best[0]:
                    best = (key, obj)
        if best is not None:
            return best[1]
    return None


# ----------------------------------------------------------------------------- label normalization
_SYNONYMS: list[tuple[str, str]] = [
    (r"catastroph", "Magnification"),
    (r"magnif|minimi[sz]", "Magnification"),
    (r"black[\s-]*(and|&|or)[\s-]*white|all[\s-]*or[\s-]*nothing|polari[sz]ed|dichotom", "All-or-nothing thinking"),
    (r"fortune[\s-]*tell|jumping to conclusions.*future", "Fortune-telling"),
    (r"mind[\s-]*read", "Mind Reading"),
    (r"should|must statement", "Should statements"),
    (r"mental[\s-]*filter|^filtering|disqualif\w* the positive", "Mental filter"),  # note: disqualifying the positive -> Mental filter
    (r"mis-?label|label", "Labeling"),
    (r"personali[sz]", "Personalization"),
    (r"over[\s-]*generali[sz]", "Overgeneralization"),
    (r"emotional[\s-]*reason", "Emotional Reasoning"),
    (r"^no(ne)?$|no[\s-]*distortion|not distorted|^n/?a$", NO_DISTORTION),
]
_LOWER = {l.lower(): l for l in LABELS}


def normalize_label(s: Any) -> str:
    if s is None:
        return UNPARSED
    t = str(s).strip().strip("\"'.*`").strip().lower()
    t = re.sub(r"\s+", " ", t)
    if not t:
        return UNPARSED
    if t in _LOWER:
        return _LOWER[t]
    for pat, lab in _SYNONYMS:
        if re.search(pat, t):
            return lab
    m = difflib.get_close_matches(t, list(_LOWER), n=1, cutoff=0.8)
    return _LOWER[m[0]] if m else UNPARSED


def _as_bool(v: Any) -> bool | None:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return bool(v)
    if isinstance(v, str):
        t = v.strip().lower()
        if t in ("yes", "true", "y", "1", "distorted"):
            return True
        if t in ("no", "false", "n", "0", "not distorted"):
            return False
    return None


def labels_in_text(text: str) -> list[str]:
    """Fallback: distortion names mentioned in free text, in order of first appearance."""
    found: list[tuple[int, str]] = []
    low = text.lower()
    for lab in DISTORTION_LABELS:
        i = low.find(lab.lower())
        if i >= 0:
            found.append((i, lab))
    for pat, lab in _SYNONYMS:
        if lab in (NO_DISTORTION, "Should statements", "Labeling"):  # too generic in free prose
            continue
        m = re.search(pat.replace("^", "").replace("$", ""), low)
        if m and lab not in [f[1] for f in found]:
            found.append((m.start(), lab))
    return [lab for _, lab in sorted(found)]


def parse_detection(raw: str) -> dict:
    """Parse a detection/classification answer -> {distorted, types, primary, evidence, parse_ok}."""
    obj = extract_json(raw)
    parse_ok = obj is not None
    distorted: bool | None = None
    types: list[str] = []
    evidence = ""
    if obj is not None:
        distorted = _as_bool(obj.get("distorted", obj.get("distortion")))
        raw_types = obj.get("types", obj.get("type", []))
        if isinstance(raw_types, str):
            raw_types = [t for t in re.split(r"[,;/]| and ", raw_types) if t.strip()]
        types = [normalize_label(t) for t in (raw_types or [])]
        evidence = str(obj.get("evidence") or "")
        if distorted is None:
            parse_ok = False
    else:  # regex fallback
        m = re.search(r"\b(yes|no)\b", raw or "", re.I)
        if m:
            distorted = m.group(1).lower() == "yes"
        types = labels_in_text(raw or "")
        if distorted is None and types:
            distorted = True

    # dedupe, drop "No Distortion" from the type list of a distorted answer
    seen: list[str] = []
    for t in types:
        if t not in seen and t != NO_DISTORTION:
            seen.append(t)
    types = seen[:2]
    if distorted is None:
        distorted = bool(types)
        parse_ok = False
    if not distorted:
        types = []
    if UNPARSED in types:
        parse_ok = False
    primary = types[0] if (distorted and types) else NO_DISTORTION
    return {"distorted": distorted, "types": types, "primary": primary, "evidence": evidence, "parse_ok": parse_ok}


def parse_score(raw: str, lo: int = 1, hi: int = 10) -> float | None:
    obj = extract_json(raw)
    val = None
    if obj is not None:
        for k in ("score", "rating", "value"):
            if k in obj:
                val = obj[k]
                break
    if val is None:
        m = re.findall(r"score\W{0,5}(\d+(?:\.\d+)?)", raw or "", re.I)
        val = m[-1] if m else None
    try:
        v = float(val)
    except (TypeError, ValueError):
        return None
    return min(max(v, lo), hi)
