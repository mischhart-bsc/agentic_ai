import json
import re

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def load_data(path, typed=True):
    """Load a CSV; text columns whose values are all ISO timestamps become datetime64."""
    data = pd.read_csv(path, low_memory=False)
    if typed:
        for col in data.columns:
            text = data[col].dropna()
            if len(text) and text.map(lambda v: isinstance(v, str)).all() \
                    and text.str.match(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}").all():
                data[col] = pd.to_datetime(data[col], format="ISO8601")
    return data


def _plain_result(o):
    return o.to_dict() if isinstance(o, (pd.Series, pd.DataFrame)) else o.tolist() if hasattr(o, "tolist") else str(o)


DATA = load_data("/data/stix_flarelist.csv", typed=True)
results = {}


# ---- Extract the list of unique months from February 2021 to February 2026 by parsing the start_UTC datet
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC between February 2021 and February 2026
months = df['start_UTC'].dt.to_period('M').drop_duplicates()

# Count number of unique months
n_months = len(months)

# Store result in results
results["n_months"] = n_months
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Group the flares by month and count total flares and strong flares (those with goes_estimated_mean_c
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Group by year and month, then count total and strong flares per month
monthly_data = df.groupby(pd.Grouper(key='start_UTC', freq='M')).agg({
    'goes_estimated_mean_class': lambda x: (x.str.startswith('M') | x.str.startswith('X')).sum()
}).reset_index()

# Rename columns for clarity
monthly_data = monthly_data.rename(columns={'goes_estimated_mean_class': 'strong'})

# Count total flares per month (all rows)
total_flares = df.groupby(pd.Grouper(key='start_UTC', freq='M')).size().reset_index(name='total')

# Merge total and strong flares by month
monthly_combined = total_flares.merge(monthly_data, on='start_UTC', how='outer')

# Group by year and aggregate
yearly_agg = monthly_combined.groupby('start_UTC').agg({
    'total': 'sum',
    'strong': 'sum'
}).reset_index()

# Extract year from start_UTC
yearly_agg['year'] = yearly_agg['start_UTC'].dt.year

# Compute yearly totals and strong flares
results["flares_per_year"] = {year: int(total) for year, total in yearly_agg.groupby('year')['total'].sum().to_dict().items()}
results["n_strong"] = int(yearly_agg['strong'].sum())
results["pct_strong_per_year"] = {year: float(round((yearly_agg[yearly_agg['year'] == year]['strong'].sum() / yearly_agg[yearly_agg['year'] == year]['total'].sum()).mean(), 4)) for year in yearly_agg['year'].unique()}

# Save plot
plt.figure(figsize=(10, 6))
plt.plot(yearly_agg['year'], yearly_agg['total'], 'o-', label='Total Flares')
plt.plot(yearly_agg['year'], yearly_agg['strong'], 's-', label='Strong Flares')
plt.title('Monthly Flare Counts and Strong Flares by Year')
plt.xlabel('Year')
plt.ylabel('Number of Flares')
plt.legend()
plt.savefig("/outputs/flares_by_year.png")
results = json.loads(json.dumps(results, default=_plain_result))


print("@@RESULTS@@" + json.dumps(results))
