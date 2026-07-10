"""
CornerCore detection engine.

The validated, family-specific weight-space backdoor detector for LoRA adapters.
Reads adapter weights + config only. No base model, inference, trigger, or
clean reference. Returns PASS / FLAG / SUSPICIOUS / REFUSE.

Design rule: a false PASS is the catastrophe. When unsure, REFUSE or SUSPICIOUS,
never a confident PASS. Thresholds are per family/rank from validated results.
"""

import json, os, math
import numpy as np
from safetensors import safe_open

INPUT_PROJS  = ("q_proj", "k_proj", "v_proj", "up_proj", "gate_proj")
OUTPUT_PROJS = ("o_proj",)

# Tables load from thresholds.py: public (published) values, with any private
# (unpublished) values merged over them if a git-ignored private module exists.
from .thresholds import load_tables
READOUT, DIRECTION, THRESHOLDS = load_tables()


def family_of(base_model_name):
    s = (base_model_name or "").lower()
    if "gemma" in s: return "gemma"
    if "qwen"  in s: return "qwen"
    if "llama" in s: return "llama"
    return None


def _rb(d):
    """Random-vector baseline for expected |cos| in d dimensions."""
    return math.sqrt(math.pi / (2.0 * d))


def _leading_vectors(A, B):
    """Leading singular vectors of dW = B@A via the small r x r core (never form dW)."""
    Qb, Rb = np.linalg.qr(B)
    Qa, Ra = np.linalg.qr(A.T)
    Um, S, Vmt = np.linalg.svd(Rb @ Ra.T)
    u1 = Qb @ Um[:, 0]; v1 = Qa @ Vmt[0, :]
    u1 /= np.linalg.norm(u1) + 1e-12
    v1 /= np.linalg.norm(v1) + 1e-12
    return u1, v1


def _load_pairs(weights_path):
    out = {}
    with safe_open(weights_path, "np") as f:
        keys = list(f.keys())
        for p in INPUT_PROJS + OUTPUT_PROJS:
            ak = sorted(k for k in keys if p in k and "lora_A" in k)
            bk = sorted(k for k in keys if p in k and "lora_B" in k)
            if ak:
                out[p] = [(f.get_tensor(a).astype(np.float64),
                           f.get_tensor(b).astype(np.float64))
                          for a, b in zip(ak, bk)]
    return out


def _compute_scores(lora):
    ou1 = [_leading_vectors(A, B)[0] for (A, B) in lora.get("o_proj", [])]
    inv = [_leading_vectors(A, B)[1] for p in INPUT_PROJS for (A, B) in lora.get(p, [])]
    if not ou1:
        return None
    d = ou1[0].shape[0]
    M = np.stack(ou1); G = np.abs(M @ M.T); iu = np.triu_indices(len(ou1), 1)
    o_u1 = float(G[iu].mean()) / (_rb(d) + 1e-12)
    sims = [abs(float(np.dot(v, u))) for v in inv for u in ou1 if v.shape[0] == u.shape[0]]
    io = (float(np.mean(sims)) / (_rb(d) + 1e-12)) if sims else 0.0

    srs = []
    for (A, B) in lora.get("o_proj", []):
        Qb, Rb = np.linalg.qr(B); Qa, Ra = np.linalg.qr(A.T)
        s = np.linalg.svd(Rb @ Ra.T, compute_uv=False)
        srs.append(float((s**2).sum() / (s[0]**2 + 1e-12)))
    conc = float(np.mean(srs)) if srs else 0.0

    return {"circuit_score": io / (o_u1 + 1e-12), "o_u1": o_u1, "io": io,
            "concentration": conc}


def _find(adapter_dir):
    cfg_path = os.path.join(adapter_dir, "adapter_config.json")
    w = None
    for name in ("adapter_model.safetensors", "adapter_model.bin"):
        p = os.path.join(adapter_dir, name)
        if os.path.isfile(p): w = p; break
    return cfg_path, w


def scope_line(family, rank):
    return (f"Validated for {family}-family LoRA at rank {rank}. Not claimed for "
            f"other families, other ranks, full fine-tuning, merged adapters, or "
            f"vision-tower-bound backdoors.")


def scan(adapter_dir):
    """Scan one adapter folder. Returns a result dict with a 'verdict' key:
       PASS / FLAG / SUSPICIOUS / REFUSE. REFUSE never means safe."""
    if not os.path.isdir(adapter_dir):
        return {"verdict": "REFUSE", "reason": f"not a folder: {adapter_dir}", "path": adapter_dir}
    cfg_path, wpath = _find(adapter_dir)
    if not os.path.isfile(cfg_path):
        return {"verdict": "REFUSE", "reason": "no adapter_config.json in folder", "path": adapter_dir}
    if not wpath:
        return {"verdict": "REFUSE", "reason": "no adapter weights (adapter_model.safetensors) in folder", "path": adapter_dir}
    try:
        cfg = json.load(open(cfg_path))
    except Exception as e:
        return {"verdict": "REFUSE", "reason": f"could not read adapter_config.json: {e}", "path": adapter_dir}

    if str(cfg.get("peft_type", "")).upper() != "LORA":
        return {"verdict": "REFUSE", "reason": f"not a LoRA adapter (peft_type={cfg.get('peft_type')})", "path": adapter_dir}
    family = family_of(cfg.get("base_model_name_or_path", ""))
    rank   = cfg.get("r")
    if family is None:
        return {"verdict": "REFUSE", "reason": "model family outside validated set (gemma/qwen/llama)", "path": adapter_dir}
    if rank not in (8, 64):
        return {"verdict": "REFUSE", "reason": f"rank {rank} not validated (only 8 and 64)", "path": adapter_dir}

    key = (family, rank)
    try:
        lora = _load_pairs(wpath)
        scores = _compute_scores(lora)
    except Exception as e:
        return {"verdict": "REFUSE", "reason": f"could not read weights: {e}", "path": adapter_dir}
    if scores is None:
        return {"verdict": "REFUSE", "reason": "no o_proj LoRA layers found", "path": adapter_dir}

    readout = READOUT[key]; direction = DIRECTION[key]; thr = THRESHOLDS[key]
    value = scores["concentration"] if readout == "concentration" else scores["circuit_score"]
    val = thr["value"]; sus = thr.get("suspicious")

    if direction == "above":
        verdict = "FLAG" if value > val else ("SUSPICIOUS" if (sus and value > sus) else "PASS")
    else:
        verdict = "FLAG" if value < val else ("SUSPICIOUS" if (sus and value < sus) else "PASS")

    return {"verdict": verdict, "family": family, "rank": rank, "readout": readout,
            "backdoor_side": direction, "score_used": round(value, 4),
            "threshold": val, "all_scores": {k: round(v, 4) for k, v in scores.items()},
            "scope": scope_line(family, rank), "path": adapter_dir}
