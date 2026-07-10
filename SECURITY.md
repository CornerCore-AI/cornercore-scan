# Security

This tool screens LoRA adapters for backdoor signatures. It is validated on a
specific set of model families and ranks and refuses (gives no verdict) outside
that set. A REFUSE result is not a statement that a model is safe.

To report a vulnerability in the tool itself, or a case where it gives a wrong
verdict inside its validated scope, please open a private security advisory or
contact CornerCore AI Inc. Do not post proof-of-concept backdoored weights in
public issues.
