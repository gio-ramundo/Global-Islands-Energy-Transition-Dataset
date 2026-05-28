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

    run([PYTHON, str(SCRIPTS_PATH / 'boxplots.py')])
    run([PYTHON, str(SCRIPTS_PATH / 'correlations.py')])
    run([PYTHON, str(SCRIPTS_PATH / 'descriptive_stats.py')])
    run([PYTHON, str(SCRIPTS_PATH / 'histograms_log.py')])
    run([PYTHON, str(SCRIPTS_PATH / 'histograms.py')])
    run([PYTHON, str(SCRIPTS_PATH / 'importance.py')])
    run([PYTHON, str(SCRIPTS_PATH / 'kdeplots_log.py')])
    run([PYTHON, str(SCRIPTS_PATH / 'kdeplots.py')])
    run([PYTHON, str(SCRIPTS_PATH / 'pca.py')])
    run([PYTHON, str(SCRIPTS_PATH / 'qqplot.py')])

if __name__ == "__main__":
    main()