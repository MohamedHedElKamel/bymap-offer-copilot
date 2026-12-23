"""Create evaluation/photo_cases.json from the files in evaluation/photos/ (never overwrites)."""
import json
from pathlib import Path

HERE = Path(__file__).parent
out = HERE / "photo_cases.json"
if out.exists():
    raise SystemExit("photo_cases.json already exists, edit it by hand.")
files = sorted(p.name for p in (HERE / "photos").iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
cases = [{"file": f, "shop": {"name": "Test Shop", "category": "shop", "city": "Sidi Bouzid"},
          "price": None, "discount": None, "start": None, "end": None, "conditions": 0,
          "misleading": False, "note": "describe what the image shows"} for f in files]
out.write_text(json.dumps({"cases": cases}, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"Wrote {len(cases)} cases. Now fill in the expected values.")
