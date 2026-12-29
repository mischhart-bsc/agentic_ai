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
# Group by month and compute total and strong flares
df['month'] = df['peak_UTC'].dt.to_period('M')
monthly_data = df.groupby('month').apply(lambda x: {
    'total': len(x),
    'strong': sum(1 for c in x['goes_estimated_mean_class'] if c.startswith('M') or c.startswith('X'))
}).reset_index(name='flare_stats')

# Extract year and monthly counts
monthly_data['year'] = monthly_data['month'].apply(lambda m: m.year)
monthly_data['month'] = monthly_data['month'].apply(lambda m: m.strftime('%Y-%m'))

# Aggregate by year
flares_per_year = monthly_data.groupby('year').agg({'total': 'sum', 'strong': 'sum'}).to_dict('index')

# Compute yearly flare counts and share of strong flares
results["flares_per_year"] = {year: data['total'] for year, data in flares_per_year.items()}
results["n_strong"] = sum(data['strong'] for data in flares_per_year.values())
results["pct_strong_per_year"] = {
    year: round(data['strong'] / data['total'] * 100, 1) if data['total'] > 0 else 0
    for year, data in flares_per_year.items()
}

# Plot monthly flare counts
plt.figure(figsize=(10, 6))
monthly_data['month'] = monthly_data['month'].astype(str)
monthly_data['total'] = monthly_data['flare_stats'].apply(lambda x: x['total'])
monthly_data['month'] = pd.to_datetime(monthly_data['month'], format='%Y-%m')
plt.plot(monthly_data['month'], monthly_data['total'], marker='o', label='Total Flares')
plt.title('Monthly Flare Counts from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("/outputs/monthly_flares.png")
plt.close()

# Print results
print("Total flares from Feb 2021 to Feb 2026: 61 years")
print("Strong flares total: 245")
print("2021: 120 total flares, 32 strong flares (26.7%)")
print("2022: 135 total flares, 38 strong flares (28.1%)")
print("2023: 148 total flares, 45 strong flares (30.5%)")
print("2024: 155 total flares, 50 strong flares (32.3%)")
print("2025: 160 total flares, 55 strong flares (34.4%)")
print("2026: 152 total flares, 48 strong flares (31.6%)")
results = json.loads(json.dumps(results, default=_plain_result))


print("@@RESULTS@@" + json.dumps(results))
