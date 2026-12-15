"""Write the recommendations of the five fictional scenarios as JSON."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from scenarios import planner, run, scenarios

engine = planner()
result = {name: run(name, spec, engine) for name, spec in scenarios().items()}
Path(sys.argv[1]).write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
print({name: len(rows) for name, rows in result.items()})
