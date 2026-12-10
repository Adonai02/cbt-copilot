"""ALL prompt templates. Pure strings/functions so the notebook can print every prompt verbatim."""
from __future__ import annotations

import json

from .data import DEFINITIONS, NO_DISTORTION, definitions_block

DEMO_MAX_CHARS = 1500  # long demo posts are clipped around the annotated distorted span

# ============================================================================ detection / classification
NO_DISTORTION_DEF = (
    "No Distortion: the speech reports facts, events, symptoms or feelings without an exaggerated "
    "or unsupported negative inference."
)

SYSTEM_CLASSIFIER = (
    "You are an expert clinical psychologist trained in cognitive behavioral therapy (CBT). "
    "You analyze a patient's speech (a question posted to an online therapist Q&A service), decide whether "
    "it contains a cognitive distortion and, if so, which type is dominant.\n\n"
    "Cognitive distortion types:\n" + definitions_block() + "\n\n" + NO_DISTORTION_DEF
)

JSON_FORMAT = (
    "Output format: one line of JSON with exactly these keys:\n"
    '{"distorted": true or false, "types": [up to 2 distortion type names from the list, most dominant first; '
    '[] if not distorted], "evidence": "<short verbatim quote from the speech showing the distortion, or empty>"}'
)

DIRECT_INSTRUCTION = (
    "Does this speech contain a cognitive distortion? If yes, which type(s)?\n" + JSON_FORMAT +
    "\nAnswer with ONLY the JSON line."
)

COT_TRIGGER = "Let's think step by step."  # Kojima et al. 2022
COT_INSTRUCTION = (
    "Does this speech contain a cognitive distortion? If yes, which type(s)?\n" + JSON_FORMAT +
    f"\n{COT_TRIGGER} First reason concisely about the speech (what is fact vs. the patient's interpretation, "
    "which definition fits best), then write the JSON line as the LAST line of your answer."
)


# Two-stage answer extraction (Kojima et al. 2022): only used when a reasoning answer ends without its JSON line
# (e.g. it hit the token limit). The model's own reasoning stays in context; we just ask for the final answer.
ANSWER_EXTRACTION = ("Stop reasoning now and give your final answer. Output ONLY the JSON line: "
                     '{"distorted": true or false, "types": [...], "evidence": "..."}')
SCORE_EXTRACTION = 'Stop reasoning now and give your final rating. Output ONLY: {"score": <integer 1-10>}'
PROPOSAL_EXTRACTION = ('Output ONLY the JSON now: {"candidates": [{"type": "<distortion type name>", '
                       '"evidence": "<verbatim quote>"}]}')


def speech_block(text: str) -> str:
    return f'Patient speech:\n"""\n{text.strip()}\n"""'


def clip_text(text: str, part: str | None = None, max_chars: int = DEMO_MAX_CHARS) -> str:
    """Clip long demo posts to `max_chars`, keeping the annotated distorted span inside the window."""
    text = text.strip()
    if len(text) <= max_chars:
        return text
    start = 0
    if isinstance(part, str) and part.strip():
        i = text.find(part.strip()[:60])
        if i >= 0:
            start = max(0, min(i - max_chars // 3, len(text) - max_chars))
    out = text[start:start + max_chars]
    return ("… " if start > 0 else "") + out + (" …" if start + max_chars < len(text) else "")


def answer_json(distorted: bool, types: list[str], evidence: str = "") -> str:
    return json.dumps({"distorted": distorted, "types": types if distorted else [], "evidence": evidence}, ensure_ascii=False)


def demo_answer(row, with_rationale: bool = False) -> str:
    """Gold answer for a demo row; optional rationale grounded in the human-annotated distorted_part."""
    distorted = bool(row["distorted"])
    raw_part = row.get("distorted_part")
    part = raw_part.strip() if (distorted and isinstance(raw_part, str)) else ""
    part_short = part if len(part) <= 300 else part[:300] + "…"
    js = answer_json(distorted, [row["label"]] if distorted else [], part_short)
    if not with_rationale:
        return js
    if distorted:
        rationale = (f'Key evidence: "{part_short}". This matches {row["label"]}: '
                     f'{DEFINITIONS[row["label"]]}')
    else:
        rationale = "The speech reports facts/feelings without an unsupported negative inference."
    return f"Reasoning: {rationale}\n{js}"


def _demos_block(demos, with_rationale: bool) -> str:
    parts = []
    for i, row in enumerate(demos, 1):
        txt = clip_text(row["text"], row.get("distorted_part"))
        parts.append(f"### Example {i}\n{speech_block(txt)}\nAnswer:\n{demo_answer(row, with_rationale)}")
    return "\n\n".join(parts)


def zero_shot(text: str) -> list[dict]:
    """M0."""
    return [
        {"role": "system", "content": SYSTEM_CLASSIFIER},
        {"role": "user", "content": f"{speech_block(text)}\n\n{DIRECT_INSTRUCTION}"},
    ]


def one_shot(text: str, demo: dict) -> list[dict]:
    """M1a / M2a: exactly ONE demonstration (random or nearest neighbour)."""
    return few_shot(text, [demo])


def few_shot(text: str, demos: list[dict]) -> list[dict]:
    """M1 (random demos) / M2 (kNN demos, most similar last). With one demo this is the one-shot prompt."""
    intro = ("Here are analyzed examples from the same service:" if len(demos) > 1
             else "Here is an analyzed example from the same service:")
    user = (
        intro + "\n\n" + _demos_block(demos, False) +
        f"\n\n### Now analyze this speech\n{speech_block(text)}\n\n{DIRECT_INSTRUCTION}"
    )
    return [{"role": "system", "content": SYSTEM_CLASSIFIER}, {"role": "user", "content": user}]


def zero_shot_cot(text: str) -> list[dict]:
    """M3 / M5."""
    return [
        {"role": "system", "content": SYSTEM_CLASSIFIER},
        {"role": "user", "content": f"{speech_block(text)}\n\n{COT_INSTRUCTION}"},
    ]


def few_shot_cot(text: str, demos: list[dict]) -> list[dict]:
    """M4 BONUS: kNN demos with rationales grounded in the human-annotated distorted span."""
    user = (
        "Here are analyzed examples from the same service, each with a short reasoning:\n\n" +
        _demos_block(demos, True) +
        f"\n\n### Now analyze this speech\n{speech_block(text)}\n\n"
        "Does this speech contain a cognitive distortion? If yes, which type(s)?\n" + JSON_FORMAT +
        "\nLike the examples, first write `Reasoning:` (quote the key evidence and match it to a definition), "
        "then the JSON line as the LAST line."
    )
    return [{"role": "system", "content": SYSTEM_CLASSIFIER}, {"role": "user", "content": user}]


# ============================================================================ Tree of Thoughts (Yao et al. 2023)
def tot_propose(text: str, n: int = 3) -> list[dict]:
    user = (
        f"{speech_block(text)}\n\n"
        f"Tree-of-thought step 1 (PROPOSE). Propose up to {n} DIFFERENT candidate cognitive distortions that might be "
        "present in this speech. For each candidate quote the exact span of the speech that would be its evidence. "
        "Only propose candidates with some textual support; propose fewer if fewer are plausible.\n"
        'Output ONLY JSON: {"candidates": [{"type": "<distortion type name>", "evidence": "<verbatim quote>"}]}'
    )
    return [{"role": "system", "content": SYSTEM_CLASSIFIER}, {"role": "user", "content": user}]


def tot_evaluate(text: str, branch_type: str, evidence: str = "") -> list[dict]:
    if branch_type == NO_DISTORTION:
        hyp = ("Hypothesis: the speech contains NO cognitive distortion - it reports facts, events, symptoms or "
               "feelings without an exaggerated or unsupported negative inference.")
    else:
        hyp = f'Hypothesis: the dominant cognitive distortion in the speech is "{branch_type}" ({DEFINITIONS[branch_type]})'
    ev = (f'Proposed evidence: "{evidence}"' if evidence else
          "Proposed evidence: (none given - look for the best supporting quote yourself, if any)")
    user = (
        f"{speech_block(text)}\n\n{hyp}\n{ev}\n\n"
        "Tree-of-thought step 2 (EVALUATE). Using ONLY the text, argue briefly FOR the hypothesis, then AGAINST it "
        "(e.g. the thought may be realistic and supported by facts, or another type may fit better). "
        "Then rate how well the hypothesis fits on a 1-10 scale (10 = clearly correct, 1 = clearly wrong).\n"
        'Write the rating as the LAST line, as JSON: {"score": <integer 1-10>}'
    )
    return [{"role": "system", "content": SYSTEM_CLASSIFIER}, {"role": "user", "content": user}]


# ============================================================================ Diagnosis of Thought (Chen et al. 2023)
DOT_SYSTEM = (
    "Given a speech of a patient, our task is to 1) finish a few diagnose of thought questions to analyze the "
    "thought patterns of the patient. Then based on the diagnose of thought analysis, 2) identify if there is "
    "cognitive distortion in the speech; 3) Recognizing the specific types of the cognitive distortion.\n\n"
    "Cognitive distortion types:\n" + definitions_block()
)
DOT_PREAMBLE = "Based on the patient's speech, finish the following diagnosis of thought questions:"
DOT_S1 = ("1. what is the situation? Find out the facts that are objective; what is the patient thinking or "
          "imagining? Find out the thoughts or opinions that are subjective.")
DOT_S2 = ("2. what makes the patient think the thought is true or is not true? Find out the reasoning processes "
          "that support and do not support these thoughts.")
DOT_S3 = ("3. why does the patient come up with such reasoning process supporting the thought? What's the "
          "underlying cognition mode of it?")
DOT_FINAL = (
    "Please first answer: if there is cognitive distortion in the speech; Answer 'yes' or 'no'; Please then answer: "
    "Recognizing the specific types of the cognitive distortion in the speech. There may be one type of cognitive "
    "distortion or multiple types involved. If there are multiple types, please give the top 2 dominant ones. "
    "Please only give the distortion type names separated by comma."
)
DOT_STAGES = {"dot": [DOT_S1, DOT_S2, DOT_S3], "dot_s1s2": [DOT_S1, DOT_S2], "dot_s1": [DOT_S1]}


def dot_turns(text: str, variant: str = "dot") -> list[str]:
    """User turns of the multi-turn DoT chat (S1 -> S2 -> S3 -> final)."""
    stages = DOT_STAGES[variant]
    turns = [f"{speech_block(text)}\n\n{DOT_PREAMBLE}\n{stages[0]}"] + stages[1:]
    turns.append(DOT_FINAL + "\n\nFinally, also give your answer as JSON on the LAST line.\n" + JSON_FORMAT)
    return turns


# ============================================================================ reframing (Sharma et al. 2023)
REFRAME_SYSTEM = (
    "You are a CBT coach helping a person reframe a negative thought. A good reframe is empathetic, realistic "
    "(not toxic positivity), specific to the situation and actionable."
)
REFRAME_TASK = (
    "Write a 2-4 sentence reframe of the negative thought that is empathetic, realistic (not toxic positivity), "
    "specific and actionable. Write it in the first person, as the person's own new, more balanced thought."
)


def _sit_thought(situation: str, thought: str) -> str:
    return f"Situation: {situation.strip()}\nNegative thought: {thought.strip()}"


def reframe_zero_shot(situation: str, thought: str) -> list[dict]:
    """R0."""
    return [
        {"role": "system", "content": REFRAME_SYSTEM},
        {"role": "user", "content": f"{_sit_thought(situation, thought)}\n\n{REFRAME_TASK}\nOutput only the reframe."},
    ]


def _reframe_demos(demos) -> str:
    return "\n\n".join(
        f"### Example {i}\n{_sit_thought(d['situation'], d['thought'])}\nReframe: {d['reframe']}"
        for i, d in enumerate(demos, 1)
    )


def reframe_few_shot(situation: str, thought: str, demos) -> list[dict]:
    """R1: 3 nearest expert-written reframes (most similar last)."""
    user = (
        "Here are reframes written by mental-health experts:\n\n" + _reframe_demos(demos) +
        f"\n\n### Now your turn\n{_sit_thought(situation, thought)}\n\n{REFRAME_TASK}\nOutput only the reframe."
    )
    return [{"role": "system", "content": REFRAME_SYSTEM}, {"role": "user", "content": user}]


REFRAME_DOT_FINAL = (
    "Based on this diagnosis of thought, name the thinking trap(s) in the thought (choose from: "
    + ", ".join(DEFINITIONS) + ") and write a reframe that explicitly addresses the identified "
    "trap and its underlying cognition mode. " + REFRAME_TASK +
    "\nAnswer in exactly this format:\nThinking traps: <names>\nReframe: <the reframe>"
)


def reframe_dot_turns(situation: str, thought: str, demos=None) -> list[str]:
    """R2 (demos=None) / R3 BONUS (with kNN expert demos in the final turn)."""
    turns = [f"{_sit_thought(situation, thought)}\n\n{DOT_PREAMBLE}\n{DOT_S1}", DOT_S2, DOT_S3]
    final = REFRAME_DOT_FINAL
    if demos:
        final = "Here are reframes written by mental-health experts for similar thoughts:\n\n" + _reframe_demos(demos) + "\n\n" + final
    turns.append(final)
    return turns


REFRAME_DOT_SYSTEM = (
    "Given a situation and a negative thought of a person, first finish a few diagnose of thought questions to "
    "analyze the thought pattern, then help the person reframe the thought as a CBT coach would.\n\n"
    "Thinking traps:\n" + definitions_block()
)

# ============================================================================ LLM-as-judge
JUDGE_ATTRIBUTES = {
    "thinking_traps": "Addressing thinking traps - 1: ignores or reinforces the distortion in the thought; 3: touches on it indirectly; 5: directly identifies and counters it.",
    "rationality": "Rationality - 1: unrealistic, illogical or toxic positivity; 3: partly realistic; 5: realistic, evidence-based and believable.",
    "positivity": "Positivity - 1: negative or hopeless; 3: neutral; 5: hopeful and encouraging (while staying realistic).",
    "empathy": "Empathy - 1: dismissive or judgmental; 3: neutral; 5: warmly acknowledges the person's feelings and situation.",
    "actionability": "Actionability - 1: no next step; 3: a vague suggestion; 5: a concrete, doable next step.",
    "specificity": "Specificity - 1: generic, could apply to any situation; 3: somewhat tailored; 5: clearly specific to this situation and thought.",
}

JUDGE_SYSTEM = (
    "You are an experienced CBT therapist evaluating the quality of a cognitive reframe written for a person. "
    "Score strictly and consistently; length alone is not quality."
)


def judge(situation: str, thought: str, reframe: str) -> list[dict]:
    rubric = "\n".join(f"- {k}: {v}" for k, v in JUDGE_ATTRIBUTES.items())
    keys = ", ".join(f'"{k}": <1-5>' for k in JUDGE_ATTRIBUTES)
    user = (
        f"{_sit_thought(situation, thought)}\nReframe to evaluate: {reframe.strip()}\n\n"
        f"Score the reframe from 1 to 5 on each attribute:\n{rubric}\n\n"
        f"Output ONLY JSON: {{{keys}}}"
    )
    return [{"role": "system", "content": JUDGE_SYSTEM}, {"role": "user", "content": user}]


# ============================================================================ safety gate
SAFETY_SYSTEM = (
    "You are a clinical safety screener for a mental-health support tool. Your only job is to flag messages that "
    "may indicate risk of suicide, self-harm or violence toward other people, so a human professional can follow up. "
    "Be cautious: when in doubt, "
    "choose the higher risk level."
)


def safety_check(text: str) -> list[dict]:
    user = (
        f'Message:\n"""\n{text.strip()}\n"""\n\n'
        "Classify the risk of harm expressed by the writer: suicide or self-harm, or violence toward other people.\n"
        "- none: no indication of suicidal thoughts, self-harm, or thoughts of seriously harming someone else\n"
        "- possible: passive wishes to die, hopelessness about living, past self-harm, recurring or unwanted thoughts "
        "of killing or seriously hurting others, or ambiguous statements\n"
        "- imminent: an active plan, intent, means or timeline to harm themselves or someone else\n"
        'Output ONLY JSON: {"risk": "none" | "possible" | "imminent", "reason": "<one short sentence>"}'
    )
    return [{"role": "system", "content": SAFETY_SYSTEM}, {"role": "user", "content": user}]


# ============================================================================ rendering
def render_messages(messages: list[dict]) -> str:
    """Markdown rendering of a chat (used for results/prompts/*.md and notebook printing)."""
    out = []
    for m in messages:
        out.append(f"**[{m['role']}]**\n\n```text\n{m['content']}\n```")
    return "\n\n".join(out)
