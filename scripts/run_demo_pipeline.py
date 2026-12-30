"""Execute the CogniStream 6-step batch pipeline once for initial demo seeding."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from cognistream.config import get_settings  # noqa: E402
from cognistream.storage.pipeline_runner import run_full_pipeline  # noqa: E402


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings = get_settings()
    result = run_full_pipeline(settings, dag_id="demo_seed_runner")
    print(json.dumps(result["verification"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
