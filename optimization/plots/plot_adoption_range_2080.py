"""Residential vs non-residential adoption bands to 2080.

Same style as archive/plot_adoption_simplified.py, data from the
2026-09-18 production run (RCP4.5). Band = min/max across building
categories in each group.

Usage:  python plots/plot_adoption_range_2080.py   (from optimization/)
"""
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

df = pd.read_csv('output/2026-09-18_production/ICHEC_RCP45_none/adoption_summary.csv')
year_cols = [c for c in df.columns if c.isdigit()]
years = [int(c) for c in year_cols]

res = df[df['building_category'].str.startswith(('SFH', 'MFH'))]
nonres = df[~df['building_category'].str.startswith(('SFH', 'MFH'))]

plt.figure(figsize=(12, 7))
for grp, color, label in ((res, 'steelblue', 'Residential (SFH/MFH)'),
                          (nonres, 'coral', 'Non-residential')):
    v = grp[year_cols].values
    plt.fill_between(years, v.min(axis=0), v.max(axis=0), alpha=0.4,
                     color=color, label=label)
    plt.plot(years, v.min(axis=0), color=color, lw=1.5)
    plt.plot(years, v.max(axis=0), color=color, lw=1.5)

plt.xlabel('Year', fontsize=16)
plt.ylabel('Buildings with cooling (%)', fontsize=16)
plt.title('Cooling Adoption Range by Building Type', fontsize=14, fontweight='bold')
plt.legend(loc='upper left', fontsize=12)
plt.grid(True, alpha=0.3)
plt.ylim(0, 100)
plt.xticks(fontsize=14); plt.yticks(fontsize=14)
plt.tight_layout()
plt.savefig('output/adoption_range_by_type_2080.png', dpi=150)
print('saved: output/adoption_range_by_type_2080.png')
