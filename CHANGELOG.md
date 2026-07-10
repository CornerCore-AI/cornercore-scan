# Changelog

## 0.1.0
- First public release.
- Reference-free static-weight backdoor scanner for LoRA adapters.
- Validated coverage: Gemma, Qwen, Llama at ranks 8 and 64.
- Verdicts: PASS / FLAG / SUSPICIOUS / REFUSE. REFUSE never means safe.
- Single, `--batch`, and `--json` modes; CI-friendly exit codes.
- Fully local; no telemetry.
