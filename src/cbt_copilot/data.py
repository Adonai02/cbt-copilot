"""Datasets: Shreevastava & Foltz 2021 (detection/classification) and Sharma et al. 2023 (reframing)."""
from __future__ import annotations

import urllib.request

import pandas as pd
from sklearn.model_selection import train_test_split

from . import config

# ClassLabel order of `danthareja/cognitive-distortion` (verified against ds.features).
LABELS = [
    "All-or-nothing thinking",
    "Emotional Reasoning",
    "No Distortion",
    "Magnification",
    "Fortune-telling",
    "Personalization",
    "Should statements",
    "Overgeneralization",
    "Mind Reading",
    "Mental filter",
    "Labeling",
]
NO_DISTORTION = "No Distortion"
DISTORTION_LABELS = [l for l in LABELS if l != NO_DISTORTION]

# Paper §1.1 definitions (Shreevastava & Foltz 2021), typo "un negative" fixed.
DEFINITIONS = {
    "Emotional Reasoning": 'Believing "I feel that way, so it must be true".',
    "Overgeneralization": "Drawing conclusions with limited and often negative experience.",
    "Mental filter": "Focusing only on limited negative aspects and not the excessive positive ones.",
    "Should statements": "Expecting things or personal behavior should be a certain way.",
    "All-or-nothing thinking": "Binary thought pattern. Considering anything short of perfection as a failure.",
    "Mind Reading": "Concluding that others are reacting negatively to you, without any basis in fact.",
    "Fortune-telling": "Predicting that an event will always result in the worst possible outcome.",
    "Magnification": "Exaggerating or catastrophizing the outcome of certain events or behavior.",
    "Personalization": "Holding oneself personally responsible for events beyond one's control.",
    "Labeling": 'Attaching labels to oneself or others (ex: "loser", "perfect").',
}
assert set(DEFINITIONS) == set(DISTORTION_LABELS)


# ----------------------------------------------------------------------------- distortion dataset
def load_distortions() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (train, test) with columns id, text, distorted_part, label, label_id, distorted."""
    from datasets import load_dataset

    ds = load_dataset(config.DATASET_REPO, cache_dir=str(config.DATA_RAW / "hf"))
    names = ds["train"].features["dominant_distortion"].names
    assert names == LABELS, f"Label order changed upstream: {names}"
    out = []
    for split in ("train", "test"):
        df = ds[split].to_pandas()
        df.columns = df.columns.str.strip()  # card spells ' patient_question' with a leading space
        df = df.rename(columns={"patient_question": "text", "dominant_distortion": "label_id"})
        df["text"] = df["text"].astype(str).str.strip()
        # NaN -> None (object dtype), so `part or ""` works downstream
        df["distorted_part"] = df["distorted_part"].astype(object).where(df["distorted_part"].notna(), None)
        df["label"] = df["label_id"].map(lambda i: names[i])
        df["distorted"] = df["label"] != NO_DISTORTION
        df["id"] = df["id"].astype(int)
        df["split"] = split
        out.append(df[["id", "text", "distorted_part", "label", "label_id", "distorted", "split"]].reset_index(drop=True))
    return out[0], out[1]


def stratified_eval_sample(test: pd.DataFrame, n: int = config.EVAL_N, seed: int = config.SEED) -> pd.DataFrame:
    """Stratified (by label) sample of the test split; identical ids for every method/provider."""
    if n >= len(test):
        return test.copy().reset_index(drop=True)
    sample, _ = train_test_split(test, train_size=n, stratify=test["label"], random_state=seed)
    return sample.sort_values("id").reset_index(drop=True)


def definitions_block() -> str:
    return "\n".join(f"- {k}: {v}" for k, v in DEFINITIONS.items())


# ----------------------------------------------------------------------------- reframing dataset
def load_reframing() -> pd.DataFrame:
    """Sharma et al. 2023 expert reframes (CC BY-NC-ND 4.0) - downloaded at runtime, never committed.

    Deduplicated on (situation, thought); the first reframe is kept as the reference.
    """
    path = config.DATA_RAW / "reframing_dataset.csv"
    if not path.exists():
        urllib.request.urlretrieve(config.REFRAME_URL, path)
    df = pd.read_csv(path)
    df.columns = df.columns.str.strip()
    df = df.dropna(subset=["situation", "thought", "reframe"])
    for c in ("situation", "thought", "reframe"):
        df[c] = df[c].astype(str).str.strip()
    n_raw = len(df)
    df = df.drop_duplicates(subset=["situation", "thought"], keep="first").reset_index(drop=True)
    df["rid"] = range(len(df))
    df.attrs["n_raw_rows"] = n_raw
    return df


def reframe_split(df: pd.DataFrame, n: int = config.REFRAME_N, seed: int = config.SEED):
    """(eval, pool): `n` evaluation pairs, the rest is the demo pool for kNN few-shot."""
    ev = df.sample(n=n, random_state=seed)
    pool = df.drop(ev.index)
    return ev.reset_index(drop=True), pool.reset_index(drop=True)


def eval_subset(ev: pd.DataFrame, n: int | None, seed: int = config.SEED) -> pd.DataFrame:
    """Nested stratified subset of the shared eval sample (every subset run uses the same ids)."""
    if not n or n >= len(ev):
        return ev
    try:
        sub, _ = train_test_split(ev, train_size=n, stratify=ev["label"], random_state=seed)
    except ValueError:  # n smaller than the number of classes
        sub = ev.head(n)
    return sub.sort_values("id").reset_index(drop=True)
