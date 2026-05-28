from __future__ import annotations

import subprocess
from pathlib import Path
import sys

PYTHON = sys.executable

SCRIPTS_PATH = Path(Path(__file__).resolve().parent)

def run(cmd: list[str]) -> None:
    print("\n>>", " ".join(cmd))
    subprocess.run(cmd, check=True)

def main() -> None:

    run([PYTHON, str(SCRIPTS_PATH / '1-files.py')])
    run([PYTHON, str(SCRIPTS_PATH / '2-islands_filter.py')])
    run([PYTHON, str(SCRIPTS_PATH / 'descriptive_stats.py')])
    run([PYTHON, str(SCRIPTS_PATH / '3-buffer.py')])
    run([PYTHON, str(SCRIPTS_PATH / '4-nations.py')])

if __name__ == "__main__":
    main()