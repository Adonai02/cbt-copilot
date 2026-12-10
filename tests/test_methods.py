from cbt_copilot import prompts
from cbt_copilot.methods import ask_json


class FakeRun:
    def __init__(self, outputs):
        self.outputs, self.calls = list(outputs), []

    def __call__(self, messages, temperature=0.0, sample_idx=0, max_tokens=1024):
        self.calls.append(messages)
        return self.outputs.pop(0)


def test_ask_json_no_extraction_when_json_present():
    run = FakeRun(['reasoning...\n{"distorted": true, "types": ["Labeling"], "evidence": "x"}'])
    raw, ans = ask_json(run, [{"role": "user", "content": "q"}])
    assert len(run.calls) == 1 and raw == ans


def test_ask_json_extracts_after_truncated_reasoning():
    run = FakeRun(["long reasoning cut off at the token lim", '{"distorted": false, "types": [], "evidence": ""}'])
    raw, ans = ask_json(run, [{"role": "user", "content": "q"}])
    assert len(run.calls) == 2
    follow = run.calls[1]
    assert follow[-2]["role"] == "assistant" and follow[-1]["content"] == prompts.ANSWER_EXTRACTION
    assert ans.startswith('{"distorted": false') and "[answer extraction]" in raw
