from cbt_copilot.parsing import UNPARSED, extract_json, normalize_label, parse_detection, parse_score


def test_plain_json():
    p = parse_detection('{"distorted": true, "types": ["Mind Reading"], "evidence": "they hate me"}')
    assert p["distorted"] is True and p["types"] == ["Mind Reading"] and p["primary"] == "Mind Reading" and p["parse_ok"]


def test_trailing_prose_and_last_block_wins():
    raw = 'Step 1 {"draft": 1}\nreasoning...\n```json\n{"distorted": false, "types": [], "evidence": ""}\n```\nHope this helps!'
    p = parse_detection(raw)
    assert p["distorted"] is False and p["primary"] == "No Distortion" and p["types"] == [] and p["parse_ok"]


def test_nested_object_prefers_outermost_latest():
    obj = extract_json('x {"a": {"b": 1}, "c": 2} y')
    assert obj == {"a": {"b": 1}, "c": 2}


def test_repairs_python_literals_and_smart_quotes():
    p = parse_detection("{“distorted”: True, “types”: [“Labelling”],}")
    assert p["distorted"] is True and p["types"] == ["Labeling"]


def test_synonyms():
    assert normalize_label("catastrophizing") == "Magnification"
    assert normalize_label("Black-and-white thinking") == "All-or-nothing thinking"
    assert normalize_label("fortune telling") == "Fortune-telling"
    assert normalize_label("should statement") == "Should statements"
    assert normalize_label("Mental filtering") == "Mental filter"
    assert normalize_label("filtering") == "Mental filter"
    assert normalize_label("Disqualifying the positive") == "Mental filter"
    assert normalize_label("mislabeling") == "Labeling"
    assert normalize_label("Personalisation") == "Personalization"
    assert normalize_label("overgeneralisation") == "Overgeneralization"
    assert normalize_label("Emotional reasoning.") == "Emotional Reasoning"
    assert normalize_label("Mind-reading") == "Mind Reading"
    assert normalize_label("none") == "No Distortion"


def test_unparsed_label_counts_as_failure():
    assert normalize_label("cognitive banana") == UNPARSED
    p = parse_detection('{"distorted": true, "types": ["cognitive banana"], "evidence": ""}')
    assert p["parse_ok"] is False and p["primary"] == UNPARSED


def test_no_json_fallback():
    p = parse_detection("Yes. This is mainly Fortune-telling and some catastrophizing.")
    assert p["distorted"] is True and p["types"] == ["Fortune-telling", "Magnification"] and p["parse_ok"] is False
    p = parse_detection("")
    assert p["distorted"] is False and p["parse_ok"] is False


def test_types_as_string_and_max_two():
    p = parse_detection('{"distorted": "yes", "types": "Labeling, Mind Reading, Magnification"}')
    assert p["types"] == ["Labeling", "Mind Reading"]


def test_not_distorted_drops_types():
    p = parse_detection('{"distorted": false, "types": ["Labeling"]}')
    assert p["types"] == [] and p["primary"] == "No Distortion"


def test_score():
    assert parse_score('For... Against...\n{"score": 7}') == 7
    assert parse_score("Score: 12") == 10
    assert parse_score("no idea") is None


def test_demo_prompts_handle_missing_span():
    """Regression: 'No Distortion' rows have no annotated span (NaN/None); long ones crashed clip_text."""
    import math

    from cbt_copilot import prompts

    long_text = "word " * 600
    for missing in (None, math.nan):
        assert len(prompts.clip_text(long_text, missing)) <= prompts.DEMO_MAX_CHARS + 4
        row = {"text": long_text, "distorted_part": missing, "distorted": False, "label": "No Distortion"}
        assert '"distorted": false' in prompts.demo_answer(row, with_rationale=True)
