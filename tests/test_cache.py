from cbt_copilot import llm


def test_cache_hit_skips_network(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "_CACHE", llm.Cache(tmp_path / "c.sqlite"))
    calls = []

    def fake_call(provider, model, messages, temperature, max_tokens, sample_idx):
        calls.append(1)
        return llm.LLMResult(text="hi", in_tokens=3, out_tokens=1, latency_s=0.5, provider=provider, model=model)

    monkeypatch.setattr(llm, "_call", fake_call)
    msgs = [{"role": "user", "content": "x"}]
    r1 = llm.chat(msgs, provider="ollama", model="m")
    r2 = llm.chat(msgs, provider="ollama", model="m")
    assert len(calls) == 1 and r1.cached is False and r2.cached is True
    assert r2.text == "hi" and r2.in_tokens == 3 and r2.latency_s == 0.5


def test_sample_idx_and_temperature_change_key(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "_CACHE", llm.Cache(tmp_path / "c.sqlite"))
    calls = []
    monkeypatch.setattr(llm, "_call", lambda *a: calls.append(1) or llm.LLMResult(text=str(len(calls))))
    msgs = [{"role": "user", "content": "x"}]
    llm.chat(msgs, provider="ollama", model="m", temperature=0.7, sample_idx=0)
    llm.chat(msgs, provider="ollama", model="m", temperature=0.7, sample_idx=1)
    llm.chat(msgs, provider="ollama", model="m", temperature=0.0, sample_idx=0)
    assert len(calls) == 3
