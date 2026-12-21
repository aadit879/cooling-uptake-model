"""Horizontal bar chart: cooling adoption by building category, 2030/2050/2080.

Data: 2026-09-18 production run (RCP4.5), adoption_summary.csv.
Residential bars in blue, non-residential in grey, sorted by 2050 value.

Usage:  python plots/plot_adoption_by_category_bars.py  (from optimization/)
"""
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

NAMES = {
 'SFHdh': 'Single family, detached', 'SFHsdh': 'Single family, semi detached',
 'MFH_1_Mehrfamilienwohngebaeude_klein': 'Multi family, small',
 'MFH_2_Mehrfamilienwohngebaeude_grosz': 'Multi family, large',
 'Industry_1': 'Industry halls, heated, large', 'Industry_2': 'Industry halls, heated, small',
 'SE_Educ_1': 'Schools', 'SE_Health_1': 'Hospitals',
 'SE_HotRest_1': 'Hotels and restaurants, large', 'SE_HotRest_2': 'Hotels and restaurants, small',
 'SE_Others_1': 'Sport and leisure', 'SE_Others_2': 'Commercial halls, large',
 'SE_Others_3': 'Commercial halls, small',
 'SE_PriOffi_1': 'Offices, large', 'SE_PriOffi_2': 'Offices, small',
 'SE_PriOffi_3': 'Offices in residential buildings',
 'SE_PubOff_1': 'Public offices, large', 'SE_PubOff_2': 'Public offices, small',
 'SE_WholRet_1': 'Retail, large', 'SE_WholRet_2': 'Retail, small',
}
def short(cat):
    for k, v in NAMES.items():
        if cat.startswith(k):
            return v
    return cat[:30]

df = pd.read_csv('output/2026-09-18_production/ICHEC_RCP45_none/adoption_summary.csv')
df['name'] = df.building_category.map(short)
df['res'] = df.building_category.str.startswith(('SFH', 'MFH'))
df = df.sort_values('2050')

y = np.arange(len(df))
fig, ax = plt.subplots(figsize=(10, 9))
colors = ['#4a7fb5' if r else '#9aa3ab' for r in df.res]
ax.barh(y + 0.22, df['2030'], height=0.2, color=colors, alpha=0.35)
ax.barh(y,        df['2050'], height=0.2, color=colors)
ax.barh(y - 0.22, df['2080'], height=0.2, color=colors, alpha=0.7, hatch='//', edgecolor='white')
ax.set_yticks(y, df['name'], fontsize=10)
ax.set_xlabel('Buildings with cooling (%)', fontsize=12)
ax.set_xlim(0, 102)
ax.grid(axis='x', alpha=0.25)
for sp in ('top', 'right'): ax.spines[sp].set_visible(False)
from matplotlib.patches import Patch
ax.legend(handles=[
    Patch(color='#4a7fb5', label='Residential'),
    Patch(color='#9aa3ab', label='Non-residential'),
    Patch(facecolor='#777', alpha=0.35, label='2030'),
    Patch(facecolor='#777', label='2050'),
    Patch(facecolor='#777', alpha=0.7, hatch='//', label='2080')],
    loc='lower right', frameon=False, fontsize=10)
ax.set_title('Cost optimal cooling adoption by building category', fontsize=13, fontweight='bold', loc='left')
plt.tight_layout()
plt.savefig('output/adoption_by_category_bars.png', dpi=150)
print('saved: output/adoption_by_category_bars.png')
