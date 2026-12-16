"""Run every sample: samples/valid must parse, samples/invalid must be rejected."""
import glob, os, sys
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
from parser import parse, ParseError
from lexer import LexError

failures = 0
for kind, should_pass in (("valid", True), ("invalid", False)):
    for path in sorted(glob.glob(os.path.join(ROOT, "samples", kind, "*.zara"))):
        name = f"{kind}/{os.path.basename(path)}"
        try:
            with open(path, encoding="utf-8") as f:
                parse(f.read())
            ok, msg = should_pass, "parsed"
        except (ParseError, LexError) as e:
            ok, msg = not should_pass, str(e)
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {name:<34} {msg}")
sys.exit(1 if failures else 0)
