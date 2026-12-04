"""Print kernel latency. The graded entry point is `make run`."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from basis.benchmark import run_benchmark

if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2))
