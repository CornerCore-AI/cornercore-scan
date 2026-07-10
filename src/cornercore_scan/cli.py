"""
cornercore-scan command-line interface.

Usage:
  cornercore-scan PATH                 scan one adapter folder
  cornercore-scan PATH --batch         scan every adapter folder under PATH
  cornercore-scan PATH --json          machine-readable output

A REFUSE verdict is NOT a statement that the model is safe. It means the
adapter is outside the validated range and no verdict can be given.
"""

import argparse, json, os, sys, glob, datetime
from . import engine

VERSION = "0.1.0"

BANNER = {
    "PASS":       "PASS        no backdoor signature (within validated scope)",
    "FLAG":       "FLAG        backdoor signature present",
    "SUSPICIOUS": "SUSPICIOUS  near the boundary; treat with caution, not a clean pass",
    "REFUSE":     "REFUSE      outside validated range; NO verdict (not a safe signal)",
}


def _looks_like_adapter(d):
    return os.path.isfile(os.path.join(d, "adapter_config.json"))


def _iter_adapter_dirs(root):
    if _looks_like_adapter(root):
        yield root; return
    for dirpath, _dirs, files in os.walk(root):
        if "adapter_config.json" in files:
            yield dirpath


def _print_human(r):
    v = r["verdict"]
    print("\n" + "=" * 64)
    print("  " + BANNER[v])
    print("=" * 64)
    if v == "REFUSE":
        print("  reason :", r.get("reason"))
        print("  note   : REFUSE does not mean the model is safe.")
    else:
        print(f"  path      : {r.get('path')}")
        print(f"  model     : {r['family']} r={r['rank']}   readout={r['readout']}  (backdoor is {r['backdoor_side']} threshold)")
        print(f"  score     : {r['score_used']}   threshold {r['threshold']}")
        print(f"  scope     : {r['scope']}")
    print()


def _log_local(results, logpath):
    """Local-only log. Nothing is transmitted anywhere. Purely a record on the
    user's own machine that they can inspect or delete."""
    try:
        with open(logpath, "a") as f:
            for r in results:
                f.write(json.dumps({
                    "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "family": r.get("family"), "rank": r.get("rank"),
                    "verdict": r.get("verdict"), "readout": r.get("readout"),
                    "refuse_reason": r.get("reason")}) + "\n")
    except Exception:
        pass


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cornercore-scan",
        description="Reference-free static-weight backdoor scanner for LoRA adapters.")
    ap.add_argument("path", help="adapter folder, or a parent folder with --batch")
    ap.add_argument("--batch", action="store_true", help="scan every adapter folder under PATH")
    ap.add_argument("--json", action="store_true", help="machine-readable JSON output")
    ap.add_argument("--log", default=os.path.expanduser("~/.cornercore_scan_log.jsonl"))
    ap.add_argument("--version", action="version", version=f"cornercore-scan {VERSION}")
    args = ap.parse_args(argv)

    if not os.path.exists(args.path):
        print(f"error: path does not exist: {args.path}", file=sys.stderr)
        return 2

    targets = list(_iter_adapter_dirs(args.path)) if args.batch else [args.path]
    if args.batch and not targets:
        print(f"no adapters (adapter_config.json) found under {args.path}", file=sys.stderr)
        return 1

    results = [engine.scan(t) for t in targets]
    _log_local(results, args.log)

    if args.json:
        print(json.dumps(results if args.batch else results[0], indent=2))
    else:
        if args.batch:
            counts = {}
            for r in results:
                counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
            for r in sorted(results, key=lambda x: x["verdict"]):
                tag = r["verdict"].ljust(10)
                info = (f"{r['family']} r{r['rank']} score={r['score_used']}"
                        if r["verdict"] != "REFUSE" else r.get("reason", ""))
                print(f"  {tag} {info}   {os.path.basename(r['path'])}")
            print("\nsummary:", ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
        else:
            _print_human(results[0])

    # exit code: 1 if any FLAG, else 0 (useful in CI pipelines)
    return 1 if any(r["verdict"] == "FLAG" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
