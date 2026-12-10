"""Reading/writing the results contract files (predictions JSONL, prompt screenshots)."""
from __future__ import annotations

import json
from pathlib import Path

from . import config, prompts
from .parsing import Prediction


def pred_path(provider: str, model: str, method: str) -> Path:
    return config.PRED_DIR / f"{provider}__{config.safe_name(model)}__{method}.jsonl"


def save_predictions(preds: list[Prediction], provider: str, model: str, method: str) -> Path:
    path = pred_path(provider, model, method)
    with path.open("w") as f:
        for p in preds:
            f.write(json.dumps(p.to_dict(), ensure_ascii=False) + "\n")
    return path


def load_predictions(path: Path) -> list[Prediction]:
    with Path(path).open() as f:
        return [Prediction.from_dict(json.loads(l)) for l in f if l.strip()]


def all_prediction_files() -> list[Path]:
    return sorted(config.PRED_DIR.glob("*.jsonl"))


def parse_pred_filename(path: Path) -> tuple[str, str, str]:
    provider, model, method = Path(path).stem.split("__")
    return provider, model, method


def write_prompt_md(method: str, title: str, trace: list[dict], pred: Prediction, gold: dict, note: str = "") -> Path:
    """results/prompts/{method}.md - exact rendered prompt(s) for one fixed item + raw outputs."""
    lines = [f"# {title}", "", f"- item id: `{gold['id']}` · gold label: **{gold['label']}**",
             f"- model: `{pred.provider}:{pred.model}` · calls: {len(trace)}",
             f"- parsed prediction: distorted=`{pred.distorted}`, types=`{pred.types}`", ""]
    if note:
        lines += [note, ""]
    for i, step in enumerate(trace, 1):
        lines.append(f"## Call {i} (temperature={step['temperature']}, sample_idx={step['sample_idx']})")
        lines.append("")
        lines.append(prompts.render_messages(step["messages"]))
        lines.append("")
        lines.append("**[model output]**")
        lines.append("")
        lines.append(f"```text\n{step['output']}\n```")
        lines.append("")
    path = config.PROMPT_DIR / f"{method}.md"
    path.write_text("\n".join(lines))
    return path
