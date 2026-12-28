"""Fetch only licensed, attributed research PDFs. Uses Python standard library."""
from pathlib import Path
import hashlib
import json
import urllib.request
import time

ROOT = Path(__file__).resolve().parent
DEST = ROOT / "pdfs"
DEST.mkdir(exist_ok=True)
entries = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
failures = []
receipts = []
for item in entries:
    path = DEST / item["file"]
    if path.is_file() and path.read_bytes().startswith(b"%PDF-"):
        data = path.read_bytes()
    else:
        data = None
        for attempt in range(3):
            try:
                request = urllib.request.Request(item["url"], headers={"User-Agent": "WelfareResearch/1.0 (academic reading)"})
                with urllib.request.urlopen(request, timeout=60) as response:
                    candidate = response.read(35 * 1024 * 1024 + 1)
                if len(candidate) > 35 * 1024 * 1024 or not candidate.startswith(b"%PDF-") or b"%%EOF" not in candidate[-2048:]:
                    raise ValueError("Response is not a complete PDF within size limit")
                data = candidate
                tmp = path.with_suffix(".tmp")
                tmp.write_bytes(data)
                tmp.replace(path)
                break
            except Exception as exc:
                print(f"{item['file']}: attempt {attempt + 1}: {exc}")
                time.sleep(3)
        if data is None:
            failures.append(item["file"])
            continue
    receipts.append({"file": item["file"], "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "source": item["source"], "license": item["license"], "citation": item["citation"]})
    print(f"OK {item['file']} ({len(data)} bytes)")
(DEST / "receipts.json").write_text(json.dumps(receipts, indent=2) + "\n", encoding="utf-8")
if failures:
    print("Unavailable: " + ", ".join(failures))
    raise SystemExit(1)
