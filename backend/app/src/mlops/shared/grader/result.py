"""File-based result handoff. The sandbox writes; the trusted worker reads.

Mirrors the DS scorer convention: an obfuscated filename, fully file-based, the
sandbox never talks to the backend.
"""

import json
import os
from pathlib import Path

# obfuscated
RESULT_FILENAME = "k9Pw3_Vt7sQbn.json"


def write_result(result: dict, out_dir: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    tmp = out / (RESULT_FILENAME + ".part")
    tmp.write_text(json.dumps(result))
    os.replace(tmp, out / RESULT_FILENAME)  # atomic — reader never sees a partial file
