"""Non-LLM / representation baselines.

B1 `sbert_svm`        - reproduces Shreevastava & Foltz 2021 (S-BERT embeddings + SVM).
B2 `last_layer_probe` - ★ BONUS: logistic-regression probe on the LAST hidden layer of an LLM
                        (Qwen2.5-1.5B-Instruct), plus a layer-wise sweep.
B3 `clinicalbert_probe` - ★ BONUS: the course lecture's recipe ("BERT and ClinicalBERT", slides 13, 17-19):
                        Bio_ClinicalBERT hidden states mean-pooled into a 768-d sentence embedding, then the same
                        logistic-regression probe as B2 (the lecture stops at the embedding; the probe builds on it).
"""
from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from . import config
from .data import LABELS, NO_DISTORTION
from .embeddings import CLINICALBERT_MODEL, LECTURE_LAYERS, clinicalbert_sentence_embeddings, hidden_state_features, sbert_encode
from .parsing import Prediction

PROBE_C_GRID = [0.0005, 0.002, 0.01, 0.05]


def _predictions(ids, distorted, top2, method, model) -> list[Prediction]:
    out = []
    for i, d, t in zip(ids, distorted, top2):
        primary = t[0]
        out.append(Prediction(id=int(i), distorted=bool(d), types=list(t), primary=primary, method=method,
                              provider="local", model=model, usage={"calls": 0, "in_tokens": 0, "out_tokens": 0,
                                                                     "latency_s": 0.0, "cached_calls": 0}))
    return out


def _top_k(scores: np.ndarray, classes, k: int) -> list[list[str]]:
    order = np.argsort(-scores, axis=1)[:, :k]
    return [[classes[j] for j in row] for row in order]


# ----------------------------------------------------------------------------- B1
def sbert_svm(train: pd.DataFrame, test: pd.DataFrame) -> list[Prediction]:
    """S-BERT (all-MiniLM-L6-v2) + sklearn SVC (defaults); predictions for the whole test split."""
    Xtr = sbert_encode(train["text"].tolist(), tag="train")
    Xte = sbert_encode(test["text"].tolist(), tag="test")
    det = SVC().fit(Xtr, train["distorted"].astype(int))
    clf = SVC().fit(Xtr, train["label"])
    d_pred = det.predict(Xte).astype(bool)
    top2 = _top_k(clf.decision_function(Xte), list(clf.classes_), 2)
    return _predictions(test["id"], d_pred, top2, "sbert_svm", "all-MiniLM-L6-v2+SVC")


# ----------------------------------------------------------------------------- B2 (★ bonus)
def _probe(task: str) -> GridSearchCV:
    lr = LogisticRegression(class_weight="balanced", max_iter=3000)
    pipe = make_pipeline(StandardScaler(), lr)
    scoring = "f1" if task == "detection" else "f1_weighted"
    cv = StratifiedKFold(5, shuffle=True, random_state=config.SEED)
    return GridSearchCV(pipe, {"logisticregression__C": PROBE_C_GRID}, scoring=scoring, cv=cv, n_jobs=-1)


def fit_probe(X: np.ndarray, y, task: str) -> GridSearchCV:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return _probe(task).fit(X, y)


def probe_features(train: pd.DataFrame, test: pd.DataFrame) -> tuple[dict, dict]:
    ftr = hidden_state_features(train["text"].tolist(), tag="train")
    fte = hidden_state_features(test["text"].tolist(), tag="test")
    return ftr, fte


def last_layer_probe(train, test, ftr, fte) -> tuple[list[Prediction], dict[int, list[str]], dict]:
    """Probe on the final hidden layer. Returns (test predictions, top-3 classes per test id, info)."""
    last = max(ftr)
    det = fit_probe(ftr[last], train["distorted"].astype(int).values, "detection")
    clf = fit_probe(ftr[last], train["label"].to_numpy(dtype=object), "classification")
    d_pred = det.predict(fte[last]).astype(bool)
    proba = clf.predict_proba(fte[last])
    classes = list(clf.classes_)
    top3 = _top_k(proba, classes, 3)
    preds = _predictions(test["id"], d_pred, [t[:2] for t in top3], "last_layer_probe",
                         config.PROBE_MODEL.split("/")[-1] + "+LR")
    probe_top = {int(i): t for i, t in zip(test["id"], top3)}
    info = {"layer": last, "C_detection": det.best_params_["logisticregression__C"],
            "C_classification": clf.best_params_["logisticregression__C"],
            "cv_f1_detection": det.best_score_, "cv_wf1_classification": clf.best_score_}
    return preds, probe_top, info


def layerwise_sweep(train, test, ftr, fte, eval_ids=None) -> pd.DataFrame:
    """F1 per layer for both tasks (on the full test split and on the shared eval sample)."""
    rows = []
    mask = test["id"].isin(eval_ids).values if eval_ids is not None else np.ones(len(test), bool)
    for layer in sorted(ftr):
        det = fit_probe(ftr[layer], train["distorted"].astype(int).values, "detection")
        clf = fit_probe(ftr[layer], train["label"].to_numpy(dtype=object), "classification")
        dp = det.predict(fte[layer])
        cp = clf.predict(fte[layer])
        yd = test["distorted"].astype(int).values
        yc = test["label"].to_numpy(dtype=object)
        rows.append({"layer": layer, "task": "detection", "f1": f1_score(yd[mask], dp[mask]),
                     "f1_full_test": f1_score(yd, dp), "metric": "F1 (distorted = positive)"})
        rows.append({"layer": layer, "task": "classification",
                     "f1": f1_score(yc[mask], cp[mask], average="weighted", labels=LABELS, zero_division=0),
                     "f1_full_test": f1_score(yc, cp, average="weighted", labels=LABELS, zero_division=0),
                     "metric": "weighted F1 (11 classes)"})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- B3 (★ bonus, course lecture recipe)
def clinicalbert_probe(train: pd.DataFrame, test: pd.DataFrame, eval_ids=None) -> tuple[list[Prediction], pd.DataFrame]:
    """Lecture-recipe sentence embeddings (Bio_ClinicalBERT, mean over tokens) + the B2 logistic-regression probe.

    Both lecture layers are probed: the LAST layer (slide 13: "we usually use this as embeddings for other tasks") and
    the SECOND-TO-LAST layer (what the slide-19 code selects). Returns the test predictions of the last-layer probe
    and a table with detection F1 / type weighted F1 for both layers (eval sample and full test split).
    """
    etr = clinicalbert_sentence_embeddings(train["text"].tolist(), tag="train")
    ete = clinicalbert_sentence_embeddings(test["text"].tolist(), tag="test")
    mask = test["id"].isin(eval_ids).values if eval_ids is not None else np.ones(len(test), bool)
    yd, yc = test["distorted"].astype(int).values, test["label"].to_numpy(dtype=object)
    rows, preds = [], None
    for which, layer in LECTURE_LAYERS.items():
        det = fit_probe(etr[which], train["distorted"].astype(int).values, "detection")
        clf = fit_probe(etr[which], train["label"].to_numpy(dtype=object), "classification")
        dp, cp = det.predict(ete[which]), clf.predict(ete[which])
        rows.append({"layer": f"{which.replace('_', '-')} (hidden_states[{layer}])",
                     "detection F1 (eval n=%d)" % mask.sum(): f1_score(yd[mask], dp[mask]),
                     "type weighted F1 (eval)": f1_score(yc[mask], cp[mask], average="weighted", labels=LABELS, zero_division=0),
                     "detection F1 (full test)": f1_score(yd, dp),
                     "type weighted F1 (full test)": f1_score(yc, cp, average="weighted", labels=LABELS, zero_division=0),
                     "C det / cls": f"{det.best_params_['logisticregression__C']} / {clf.best_params_['logisticregression__C']}"})
        if which == "last":
            top2 = _top_k(clf.predict_proba(ete[which]), list(clf.classes_), 2)
            preds = _predictions(test["id"], dp.astype(bool), top2, "clinicalbert_probe",
                                 CLINICALBERT_MODEL.split("/")[-1] + "+LR")
    return preds, pd.DataFrame(rows).set_index("layer")


def save_probe_top(probe_top: dict, path=None):
    path = path or (config.PROBE_DIR / "probe_top3.json")
    path.write_text(json.dumps({str(k): v for k, v in probe_top.items()}, indent=0))


def load_probe_top(path=None) -> dict[int, list[str]]:
    path = path or (config.PROBE_DIR / "probe_top3.json")
    return {int(k): v for k, v in json.loads(path.read_text()).items()}
