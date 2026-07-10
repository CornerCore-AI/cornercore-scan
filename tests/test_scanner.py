"""Tests that run without any real adapter files (safe for CI)."""
import os, tempfile, json
from cornercore_scan import engine
from cornercore_scan.thresholds import load_tables


def test_family_of():
    assert engine.family_of("google/gemma-3-1b-it") == "gemma"
    assert engine.family_of("Qwen/Qwen2.5-1.5B") == "qwen"
    assert engine.family_of("meta-llama/Llama-2-7b") == "llama"
    assert engine.family_of("mistralai/Mistral-7B") is None
    assert engine.family_of("") is None


def test_published_families_present():
    _readout, _direction, thr = load_tables()
    fams = sorted({f for f, _ in thr})
    assert fams == ["gemma", "llama", "qwen"]
    # unpublished families must NOT be present in the public tables
    assert ("mistral", 8) not in thr


def test_refuse_missing_dir():
    r = engine.scan("/no/such/path")
    assert r["verdict"] == "REFUSE"


def test_refuse_no_config():
    with tempfile.TemporaryDirectory() as d:
        r = engine.scan(d)
        assert r["verdict"] == "REFUSE"
        assert "adapter_config.json" in r["reason"]


def test_refuse_unknown_family():
    with tempfile.TemporaryDirectory() as d:
        json.dump({"peft_type": "LORA", "base_model_name_or_path": "mistralai/Mistral-7B", "r": 8},
                  open(os.path.join(d, "adapter_config.json"), "w"))
        # weights absent -> refuse for missing weights, still a REFUSE (never PASS)
        r = engine.scan(d)
        assert r["verdict"] == "REFUSE"


def test_refuse_unvalidated_rank():
    with tempfile.TemporaryDirectory() as d:
        json.dump({"peft_type": "LORA", "base_model_name_or_path": "google/gemma-3-1b-it", "r": 16},
                  open(os.path.join(d, "adapter_config.json"), "w"))
        open(os.path.join(d, "adapter_model.safetensors"), "wb").close()
        r = engine.scan(d)
        assert r["verdict"] == "REFUSE"
        assert "rank" in r["reason"]


def test_refuse_never_means_safe():
    # a REFUSE result must never be PASS/FLAG
    r = engine.scan("/no/such/path")
    assert r["verdict"] not in ("PASS", "FLAG", "SUSPICIOUS")
