from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "addon"))

from grace_agent_retopo.uv_guides import build_seam_plan  # noqa: E402


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else None
    parser = argparse.ArgumentParser()
    parser.add_argument("--uv-inventory", required=True)
    parser.add_argument("--output", required=True)
    return parser.parse_args(argv)


def main():
    args = parse_args()
    inventory_path = Path(args.uv_inventory)
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    plan = build_seam_plan(inventory)
    plan["created_at"] = datetime.now().isoformat(timespec="seconds")
    plan["source_inventory"] = str(inventory_path)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, "output": str(output), "object_count": len(plan["objects"])}))


if __name__ == "__main__":
    main()
