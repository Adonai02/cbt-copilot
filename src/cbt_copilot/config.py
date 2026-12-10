"""Central configuration: paths, experiment constants, provider registry, prices.

Model IDs are never hard-coded in the code paths: they come from `.env`
(see `.env.example`). The defaults below only apply when `.env` is missing.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# ----------------------------------------------------------------------------- paths
ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

DATA_RAW = ROOT / "data" / "raw"
CACHE_DIR = ROOT / ".cache"
FEATURE_DIR = CACHE_DIR / "features"
LLM_CACHE_PATH = CACHE_DIR / "llm_cache.sqlite"

RESULTS = Path(os.getenv("CBT_RESULTS_DIR", ROOT / "results"))  # override only for test executions
PRED_DIR = RESULTS / "predictions"
PROMPT_DIR = RESULTS / "prompts"
PROBE_DIR = RESULTS / "probe"
REFRAME_DIR = RESULTS / "reframe"
SAFETY_DIR = RESULTS / "safety"
FIG_DIR = RESULTS / "figures"

for _p in (DATA_RAW, FEATURE_DIR, PRED_DIR, PROMPT_DIR, PROBE_DIR, REFRAME_DIR, SAFETY_DIR, FIG_DIR):
    _p.mkdir(parents=True, exist_ok=True)

# ----------------------------------------------------------------------------- experiment constants
SEED = 42
EVAL_N = int(os.getenv("EVAL_N", 200))          # stratified sample of the test split
K_SHOT = 8                                      # demos for few-shot methods
SC_N = 5                                        # self-consistency samples
SC_TEMPERATURE = 0.7
TOT_PROPOSE_TEMPERATURE = 0.7
TOT_MAX_PROPOSALS = 3
TOT_THRESHOLD = 6                               # keep branches with score >= threshold
TOT_SECOND_TYPE_MARGIN = 1                      # add 2nd type if within this many points
REFRAME_N = 40
REFRAME_K = 3
BOOTSTRAP_N = 1000
MAX_TOKENS = int(os.getenv("MAX_TOKENS", 1024))

SBERT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
PROBE_MODEL = os.getenv("PROBE_MODEL", "Qwen/Qwen2.5-1.5B-Instruct")
PROBE_LAYER_STEP = 4

DATASET_REPO = "danthareja/cognitive-distortion"
REFRAME_URL = (
    "https://raw.githubusercontent.com/behavioral-data/Cognitive-Reframing/"
    "main/data/reframing_dataset.csv"
)

# ----------------------------------------------------------------------------- providers
PROVIDERS: dict[str, dict] = {
    "openai": {
        "base_url": None,
        "api_key_env": "OPENAI_API_KEY",
        "model_env": "OPENAI_MODEL",
        "workers": int(os.getenv("OPENAI_WORKERS", 8)),
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "api_key_env": "GEMINI_API_KEY",
        "model_env": "GEMINI_MODEL",
        "workers": int(os.getenv("GEMINI_WORKERS", 4)),
    },
    "ollama": {
        "base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
        "api_key_env": None,               # Ollama ignores the key; the SDK needs a string
        "model_env": "OLLAMA_MODEL",
        "workers": int(os.getenv("OLLAMA_WORKERS", 1)),
    },
}

DEFAULT_MODELS = {"openai": "", "gemini": "", "ollama": "qwen3.6:35b-mlx"}

PRIMARY_PROVIDER = os.getenv("PRIMARY_PROVIDER", "ollama")


def model_for(provider: str) -> str:
    """Model ID for a provider, read from `.env` (never hard-coded in call sites)."""
    env = PROVIDERS[provider]["model_env"]
    return os.getenv(env) or DEFAULT_MODELS.get(provider, "")


def primary() -> tuple[str, str]:
    return PRIMARY_PROVIDER, model_for(PRIMARY_PROVIDER)


def _parse_model_list(spec: str) -> list[tuple[str, str]]:
    out = []
    for tok in [t.strip() for t in spec.split(",") if t.strip()]:
        prov, _, mdl = tok.partition(":")
        out.append((prov, mdl or model_for(prov)))
    return out


def compare_models() -> list[tuple[str, str]]:
    """Extra (provider, model) pairs for the cross-provider comparison (M0/M4/M7)."""
    return _parse_model_list(os.getenv("COMPARE_MODELS", "ollama:gemma3:4b"))


def judge_models() -> list[tuple[str, str]]:
    """LLM-as-judge models. First = primary judge (ideally a different family than the generator)."""
    spec = os.getenv("JUDGE_MODELS")
    if spec:
        return _parse_model_list(spec)
    prov = os.getenv("JUDGE_PROVIDER", "ollama")
    return [(prov, os.getenv("JUDGE_MODEL") or model_for(prov))]


# USD per 1M tokens (input, output). Fill in current prices for cloud models; Ollama = $0.
PRICES: dict[str, tuple[float, float]] = {
    # "openai:gpt-x-mini": (0.25, 2.00),
    # "gemini:gemini-x-flash": (0.30, 2.50),
}


def price_for(provider: str, model: str) -> tuple[float, float]:
    if provider in ("ollama", "local"):
        return (0.0, 0.0)
    return PRICES.get(f"{provider}:{model}", (float("nan"), float("nan")))


def safe_name(s: str) -> str:
    """Filesystem-safe version of a model id (qwen3.6:35b -> qwen3.6-35b)."""
    return "".join(c if (c.isalnum() or c in "._-") else "-" for c in s)
