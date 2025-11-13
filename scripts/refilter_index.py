"""Re-filter match_index.json in place: keep only the tightened pro-tier set."""
import json
import re
import shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "data" / "raw" / "match_index.json"
BACKUP = ROOT / "data" / "raw" / "match_index.full.json"

PRO = re.compile(
    r"(VCT\b|Champions Tour\b|Masters\b|Valorant Champions \d|"
    r"LCQ|Last Chance Qualifier|Game Changers|First Strike)",
    re.IGNORECASE,
)


def main() -> None:
    d = json.loads(INDEX.read_text(encoding="utf-8"))
    keep = [x for x in d if PRO.search(x.get("event") or "")]
    drop_n = len(d) - len(keep)
    print(f"old: {len(d)}, keep: {len(keep)}, drop: {drop_n}")
    by_month = Counter(x["date"][:7] for x in keep)
    print("kept by month:", dict(sorted(by_month.items())))
    pre = sum(1 for x in keep if x["date"] < "2022-12-06")
    post = sum(1 for x in keep if x["date"] >= "2022-12-06")
    print(f"pre: {pre}  post: {post}")
    if not BACKUP.exists():
        shutil.copy(INDEX, BACKUP)
    INDEX.write_text(json.dumps(keep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"index rewritten; backup at {BACKUP.name}")


if __name__ == "__main__":
    main()
