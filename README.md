# cornercore-scan

Reference-free, static-weight backdoor scanner for LoRA adapters. It reads an
adapter's weights and config only, no base model, no inference, no trigger, no
clean reference, and returns a verdict.

## Install

```
pip install -e .
```

This gives you the `cornercore-scan` command.

## Use

Scan one adapter folder (must contain `adapter_model.safetensors` and `adapter_config.json`):

```
cornercore-scan /path/to/adapter
```

Scan a whole tree of adapters:

```
cornercore-scan /path/to/many/adapters --batch
```

Machine-readable output for pipelines:

```
cornercore-scan /path/to/adapter --json
```

Exit code is `1` if any adapter is FLAGged, `0` otherwise, so it drops into CI.

## Verdicts

- **PASS** no backdoor signature, within validated scope
- **FLAG** backdoor signature present
- **SUSPICIOUS** near the decision boundary; treat with caution, not a clean pass
- **REFUSE** outside the validated range; no verdict is given

**A REFUSE is not a statement that the model is safe.** It means the adapter is
outside what this tool has been validated on and no honest verdict can be made.

## What it covers (honestly)

Validated on LoRA adapters for three model families at ranks 8 and 64:
Gemma, Qwen, and Llama. It refuses cleanly on anything else, other families,
other ranks, full fine-tuning, merged adapters, and vision-tower-bound
backdoors. Coverage widens as the underlying research does.

## Privacy

Fully local. A scan writes a line only to a local log file
(`~/.cornercore_scan_log.jsonl`) on your own machine. Nothing is ever
transmitted anywhere. You can delete that file at any time.

## License

Source-available under the PolyForm Noncommercial License 1.0.0: you may use,
study, and modify it for noncommercial purposes. Commercial use requires a
separate license from CornerCore AI Inc. See `LICENSE`.

The detection thresholds included here cover only the model families and ranks
described in our published paper. Thresholds and methods for unpublished
families and backdoor classes are not part of this repository.
