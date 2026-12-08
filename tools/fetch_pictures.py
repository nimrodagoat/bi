"""Fetch every real picture used in a drafts or queue file (Wikimedia Commons,
openly licensed only) and copy them, with an index of credits, into OUT_DIR so
they can be checked by eye before the videos post.

    python tools/fetch_pictures.py content/drafts/wizard-tales.yaml OUT_DIR"""

import json
import shutil
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shorts.stick import images  # noqa: E402

src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
items = yaml.safe_load(src.read_text())
items = items if isinstance(items, list) else [items]
index = []
for item in items:
    for n, spec in enumerate(images.specs_in(item)):
        path = images.ensure(spec)
        row = {"id": item.get("id"), "n": n, "spec": spec, "file": None,
               "credit": images.credit(spec)}
        if path:
            name = f"{item.get('id')}-{n}.jpg"
            shutil.copy(path, out / name)
            row["file"] = name
        index.append(row)
(out / "index.json").write_text(json.dumps(index, indent=1, ensure_ascii=False))
missing = [r for r in index if not r["file"]]
print(f"{len(index) - len(missing)} of {len(index)} pictures found")
for r in missing:
    print("  MISSING:", r["id"], r["spec"])
