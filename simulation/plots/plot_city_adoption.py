"""
Citywide average adoption of active cooling over time.

Reads the newest run in output/run_in/ (or a folder given as argument) and
writes plots/city_adoption.png inside that run folder.

    python plots/plot_city_adoption.py [run_folder]
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

RUN_DIR = Path(__file__).parent.parent / 'output' / 'run_in'


def newest_run():
    runs = [d for d in RUN_DIR.iterdir() if d.is_dir()]
    return max(runs, key=lambda d: d.stat().st_mtime)


def main():
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else newest_run()
    y = pd.read_csv(run / 'sim_yearly_results.csv')

    out_dir = run / 'plots'
    out_dir.mkdir(exist_ok=True)

    fig, ax = plt.subplots(figsize=(9, 5.5), dpi=150)

    years = y['year']
    rate = 100 * y['adoption_rate']

    ax.plot(years, rate, color='#4269D0', linewidth=2, zorder=3)
    ax.scatter(years[years % 5 == 0], rate[years % 5 == 0],
               color='#4269D0', s=28, zorder=4)

    # selective direct labels: first and last point
    ax.annotate(f'{rate.iloc[0]:.1f}%', (years.iloc[0], rate.iloc[0]),
                textcoords='offset points', xytext=(0, 10),
                ha='center', fontsize=10, color='#333333')
    ax.annotate(f'{rate.iloc[-1]:.1f}%', (years.iloc[-1], rate.iloc[-1]),
                textcoords='offset points', xytext=(0, 10),
                ha='center', fontsize=10, color='#333333')

    ax.set_title('Vienna: buildings with active cooling',
                 fontsize=13, color='#1a1a1a', loc='left', pad=12)
    ax.set_xlabel('Year', fontsize=10, color='#555555')
    ax.set_ylabel('Share of residential buildings (%)', fontsize=10, color='#555555')

    ax.set_ylim(0, 100)
    ax.set_xlim(years.min(), years.max())
    ax.grid(axis='y', color='#e0e0e0', linewidth=0.7, zorder=0)
    for spine in ['top', 'right']:
        ax.spines[spine].set_visible(False)
    for spine in ['left', 'bottom']:
        ax.spines[spine].set_color('#cccccc')
    ax.tick_params(colors='#555555', labelsize=9)

    fig.tight_layout()
    out = out_dir / 'city_adoption.png'
    fig.savefig(out)
    print(f'saved: {out}')


if __name__ == '__main__':
    main()
