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


class Years(dict):
    """{year: value}; results["x"][2024] and results["x"]["2024"] both work."""

    def __missing__(self, key):
        if isinstance(key, str):
            raise KeyError(key)
        return self[str(key)]

    def get(self, key, default=None):
        return dict.get(self, str(key), default)

    def __contains__(self, key):
        return dict.__contains__(self, str(key))


def _plain_result(o):
    return o.to_dict() if isinstance(o, (pd.Series, pd.DataFrame)) else o.tolist() if hasattr(o, "tolist") else str(o)


DATA = load_data("/data/stix_flarelist.csv", typed=True)
results = {}


# ---- Extract the list of unique months from February 2021 to February 2026 by parsing the start_UTC datet
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC between February 2021 and February 2026
unique_months = df['start_UTC'].dt.to_period('M').unique()

# Count number of unique months
n_months = len(unique_months)

# Store result in results dictionary
results["n_months"] = n_months
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Group the flares by month and count total flares and strong flares (those with goes_estimated_mean_c
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Group by month and compute total and strong flares
df['year_month'] = df['start_UTC'].dt.to_period('M')
monthly_data = df.groupby('year_month').agg(
    total_flares=('goes_estimated_mean_class', 'count'),
    strong_flares=('goes_estimated_mean_class', lambda x: (x.str.startswith('M') | x.str.startswith('X')).sum())
).reset_index()

# Extract year and month for analysis
monthly_data['year'] = monthly_data['year_month'].dt.year
monthly_data['month'] = monthly_data['year_month'].dt.month

# Aggregate by year
flares_per_year = monthly_data.groupby('year').agg(total_flares=('total_flares', 'sum'), strong_flares=('strong_flares', 'sum')).to_dict('dict')

# Compute strong flare percentage per year
pct_strong_per_year = {}
for year in flares_per_year:
    total = flares_per_year[year]['total_flares']
    strong = flares_per_year[year]['strong_flares']
    pct_strong_per_year[year] = round(strong / total * 100, 1) if total > 0 else 0

# Total strong flares across all years
n_strong = sum(flares_per_year[year]['strong_flares'] for year in flares_per_year)

# Store results
results.update({
    "flares_per_year": flares_per_year,
    "n_strong": n_strong,
    "pct_strong_per_year": pct_strong_per_year
})
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
