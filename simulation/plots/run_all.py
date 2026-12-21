"""Run every numbered figure script against the latest run (or a given one).

Usage:  python plots/run_all.py [run_dir]
        run_dir is passed through to each script; default = latest run.
"""

import subprocess
import sys
from pathlib import Path

PLOTS_DIR = Path(__file__).parent


def main():
    scripts = sorted(
        (p for p in PLOTS_DIR.glob('*_plot_*.py')),
        key=lambda p: [int(x) for x in p.name.split('_plot_')[0].split('_')],
    )
    failed = []
    for script in scripts:
        print(f'--- {script.name}')
        r = subprocess.run([sys.executable, str(script), *sys.argv[1:]])
        if r.returncode != 0:
            failed.append(script.name)
    print(f'\n{len(scripts) - len(failed)}/{len(scripts)} figures done')
    if failed:
        print('FAILED:', ', '.join(failed))
        sys.exit(1)


if __name__ == '__main__':
    main()
