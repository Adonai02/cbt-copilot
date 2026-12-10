"""Sentence embeddings (kNN demo retrieval, S-BERT baseline) and LLM hidden-state features (probe)."""
from __future__ import annotations

import hashlib
from functools import lru_cache

import numpy as np

from . import config


def _hash_texts(texts: list[str]) -> str:
    h = hashlib.sha256()
    for t in texts:
        h.update(t.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:16]


def device() -> str:
    import torch

    if torch.backends.mps.is_available():
        return "mps"
    return "cuda" if torch.cuda.is_available() else "cpu"


# ----------------------------------------------------------------------------- S-BERT
@lru_cache(maxsize=1)
def get_sbert():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(config.SBERT_MODEL, device=device())


def sbert_encode(texts: list[str], tag: str = "") -> np.ndarray:
    """L2-normalized all-MiniLM-L6-v2 embeddings, cached as .npy keyed by the text content."""
    texts = list(texts)
    path = config.FEATURE_DIR / f"sbert_{tag}_{_hash_texts(texts)}.npy"
    if path.exists():
        return np.load(path)
    emb = get_sbert().encode(texts, batch_size=64, normalize_embeddings=True, show_progress_bar=False)
    emb = np.asarray(emb, dtype=np.float32)
    np.save(path, emb)
    return emb


class KNNRetriever:
    """Cosine kNN over normalized embeddings (Liu et al. 2022). Returns the most similar demo LAST."""

    def __init__(self, pool_emb: np.ndarray):
        self.pool = pool_emb

    def topk(self, query_emb: np.ndarray, k: int, exclude: set[int] | None = None) -> list[int]:
        sims = self.pool @ query_emb
        order = np.argsort(-sims)
        if exclude:
            order = [i for i in order if i not in exclude]
        top = list(order[:k])
        return top[::-1]  # ascending similarity -> most similar is closest to the query


# ----------------------------------------------------------------------------- LLM hidden states (probe)
def probe_layers(n_layers: int) -> list[int]:
    """Every PROBE_LAYER_STEP-th hidden state plus the last (0 = embedding output)."""
    layers = list(range(0, n_layers + 1, config.PROBE_LAYER_STEP))
    if n_layers not in layers:
        layers.append(n_layers)
    return layers


def _feature_path(tag: str, layer: int):
    name = config.safe_name(config.PROBE_MODEL.split("/")[-1])
    return config.FEATURE_DIR / f"{name}_{tag}_L{layer}.npy"


def hidden_state_features(texts: list[str], tag: str, batch_size: int = 8, max_length: int = 512) -> dict[int, np.ndarray]:
    """Masked mean-pooled hidden states of `config.PROBE_MODEL` for the probe layers.

    One forward pass gives every layer; results are cached as .cache/features/<model>_<tag>_L<layer>.npy.
    """
    import torch
    from transformers import AutoConfig, AutoModel, AutoTokenizer

    n_layers = AutoConfig.from_pretrained(config.PROBE_MODEL).num_hidden_layers
    layers = probe_layers(n_layers)
    paths = {l: _feature_path(tag, l) for l in layers}
    if all(p.exists() for p in paths.values()):
        return {l: np.load(p) for l, p in paths.items()}

    dev = device()
    tok = AutoTokenizer.from_pretrained(config.PROBE_MODEL)
    tok.padding_side = "right"
    model = AutoModel.from_pretrained(config.PROBE_MODEL, torch_dtype=torch.float32).to(dev).eval()
    feats: dict[int, list[np.ndarray]] = {l: [] for l in layers}
    # sort by length for efficient batching, restore order afterwards
    order = np.argsort([len(t) for t in texts])
    from tqdm.auto import tqdm

    with torch.no_grad():
        for s in tqdm(range(0, len(texts), batch_size), desc=f"hidden states [{tag}]", leave=False):
            idx = order[s:s + batch_size]
            batch = [texts[i] for i in idx]
            enc = tok(batch, padding=True, truncation=True, max_length=max_length, return_tensors="pt").to(dev)
            out = model(**enc, output_hidden_states=True)
            mask = enc["attention_mask"].unsqueeze(-1).float()
            for l in layers:
                h = out.hidden_states[l].float()
                pooled = (h * mask).sum(1) / mask.sum(1).clamp(min=1)
                feats[l].append(pooled.cpu().numpy())
    inv = np.empty_like(order)
    inv[order] = np.arange(len(order))
    result = {}
    for l in layers:
        arr = np.concatenate(feats[l], axis=0)[inv].astype(np.float32)
        np.save(paths[l], arr)
        result[l] = arr
    del model
    if dev == "mps":
        torch.mps.empty_cache()
    return result


# ----------------------------------------------------------------------------- ClinicalBERT sentence embeddings (lecture recipe)
CLINICALBERT_MODEL = "emilyalsentzer/Bio_ClinicalBERT"
LECTURE_LAYERS = {"last": -1, "second_to_last": -2}   # slide 13 says "the last layer"; the slide-19 code uses [-2]


def _clinicalbert_path(tag: str, which: str):
    return config.FEATURE_DIR / f"Bio_ClinicalBERT_{tag}_{which}.npy"


def clinicalbert_sentence_embeddings(texts: list[str], tag: str) -> dict[str, np.ndarray]:
    """768-d sentence embeddings exactly as in the course lecture "BERT and ClinicalBERT" (slides 17-19, adapted
    from McCormick & Ryan's tutorial):

        encoded = tokenizer.encode_plus(text, add_special_tokens=True, return_tensors="pt")
        outputs = model(input_ids)                  # model loaded with output_hidden_states=True
        hidden_states = outputs[2]                  # 13 x [1 x len x 768]: embeddings + 12 layers
        token_vecs = hidden_states[layer][0]        # [len x 768]
        sentence_embedding = torch.mean(token_vecs, dim=0)   # [768]

    One post at a time (no padding, so the plain mean is the lecture's mean). Two changes: posts longer than BERT's
    512-token limit are truncated, and `tokenizer(...)` replaces `encode_plus` (removed in transformers 5). Returns {"last": [n x 768], "second_to_last": [n x 768]}, cached as .npy.
    """
    paths = {k: _clinicalbert_path(tag, k) for k in LECTURE_LAYERS}
    if all(p.exists() for p in paths.values()):
        return {k: np.load(p) for k, p in paths.items()}
    import torch
    from tqdm.auto import tqdm
    from transformers import AutoModel, AutoTokenizer

    dev = device()
    tokenizer = AutoTokenizer.from_pretrained(CLINICALBERT_MODEL)
    model = AutoModel.from_pretrained(CLINICALBERT_MODEL, output_hidden_states=True).to(dev).eval()
    out = {k: [] for k in LECTURE_LAYERS}
    with torch.no_grad():
        for text in tqdm(texts, desc=f"ClinicalBERT [{tag}]", leave=False):
            # `tokenizer.encode_plus(...)` in the lecture; transformers 5 removed it and `tokenizer(...)` is the same call
            encoded = tokenizer(text, add_special_tokens=True, return_tensors="pt", truncation=True, max_length=512)
            outputs = model(encoded["input_ids"].to(dev))
            hidden_states = outputs[2]
            for k, layer in LECTURE_LAYERS.items():
                token_vecs = hidden_states[layer][0]
                out[k].append(torch.mean(token_vecs, dim=0).cpu().numpy())
    res = {}
    for k in LECTURE_LAYERS:
        res[k] = np.stack(out[k]).astype(np.float32)
        np.save(paths[k], res[k])
    del model
    if dev == "mps":
        torch.mps.empty_cache()
    return res
