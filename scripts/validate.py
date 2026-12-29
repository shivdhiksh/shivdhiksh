"""Check local README targets, markers, XML, and generator syntax."""
import ast
import re
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
readme = (ROOT / "README.md").read_text(encoding="utf-8")
for marker in ("ACTIVITY", "PROJECTS"):
    assert readme.count(f"<!-- {marker}:START -->") == 1
    assert readme.count(f"<!-- {marker}:END -->") == 1
assert readme.count("```") % 2 == 0
targets = re.findall(r'\bsrc="([^"]+)"', readme) + re.findall(r'\]\(([^)]+)\)', readme)
for target in targets:
    if not target.startswith(("https://", "mailto:", "#")):
        assert (ROOT / target).is_file(), f"Missing target: {target}"
for path in [*ROOT.glob("assets/*.svg"), *ROOT.glob("generated/*.svg")]:
    ElementTree.parse(path)
for path in ROOT.glob("scripts/*.py"):
    ast.parse(path.read_text(encoding="utf-8"))
print("README local targets, markers, SVG XML and Python syntax validated.")
