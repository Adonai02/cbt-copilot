import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

from cbt_copilot import evaluate
from cbt_copilot.data import DISTORTION_LABELS, LABELS
from cbt_copilot.parsing import Prediction


def _gold():
    labels = ["No Distortion", "Labeling", "Mind Reading", "Labeling", "No Distortion", "Magnification"]
    return pd.DataFrame({"id": range(len(labels)), "label": labels, "text": ["t"] * len(labels)})


def _preds():
    prim = ["No Distortion", "Labeling", "Labeling", "Mind Reading", "Magnification", "Magnification"]
    out = []
    for i, p in enumerate(prim):
        d = p != "No Distortion"
        out.append(Prediction(id=i, distorted=d, types=[p] + (["Mind Reading"] if i == 2 else []) if d else [], primary=p))
    return out


def test_detection_metrics():
    df = evaluate.to_frame(_preds(), _gold())
    m = evaluate._det(df)
    # gold distorted: F T T T F T ; pred distorted: F T T T T T -> tp=4 fp=1 fn=0
    assert np.isclose(m["precision"], 0.8) and np.isclose(m["recall"], 1.0)
    assert np.isclose(m["f1"], 2 * 0.8 / 1.8) and np.isclose(m["accuracy"], 5 / 6)


def test_classification_matches_sklearn():
    df = evaluate.to_frame(_preds(), _gold())
    m = evaluate._cls(df)
    y, p = df.gold_label.to_numpy(dtype=object), df.pred_primary.to_numpy(dtype=object)
    assert np.isclose(m["weighted_f1"], f1_score(y, p, labels=LABELS, average="weighted", zero_division=0))
    assert np.isclose(m["macro_f1"], f1_score(y, p, labels=LABELS, average="macro", zero_division=0))
    d = df.gold_distorted.values
    assert np.isclose(m["weighted_f1_distorted_only"],
                      f1_score(y[d], p[d], labels=DISTORTION_LABELS, average="weighted", zero_division=0))
    assert np.isclose(m["accuracy"], 3 / 6)
    assert np.isclose(m["top2_accuracy"], 4 / 6)  # item 2 is rescued by its 2nd type (Mind Reading)


def test_bootstrap_ci_brackets_point():
    df = evaluate.to_frame(_preds(), _gold())
    for task in ("detection", "classification"):
        for k, (v, lo, hi) in evaluate.bootstrap(df, task, n=200).items():
            assert lo <= v + 1e-9 and v <= hi + 1e-9, (task, k, v, lo, hi)
