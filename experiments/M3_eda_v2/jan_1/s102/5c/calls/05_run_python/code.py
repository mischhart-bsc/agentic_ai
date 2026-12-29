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


# ---- Extract the list of unique months from the start_UTC column to determine the total number of months 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC column
df['start_UTC'].dt.to_period('M').unique()

# Count the number of unique months in the period
n_months = len(df['start_UTC'].dt.to_period('M').unique())

# Store result in results dictionary
results["n_months"] = n_months

# Print the number of months
print(n_months)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Count the total number of flares per month and identify the busiest month with its flare count
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the month from the peak_UTC column and count flares per month
df['month'] = df['peak_UTC'].dt.to_period('M')

# Count total flares per month
monthly_counts = df['month'].value_counts().sort_index()

# Find the busiest month
busiest_month = monthly_counts.idxmax()
busiest_month_count = monthly_counts.max()

# Store in results
results["busiest_month"] = str(busiest_month)
results["busiest_month_count"] = busiest_month_count
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Group flares by year and count the total number of flares per year
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["flares_per_year"] = df["start_UTC"].dt.year.value_counts().to_dict()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Identify how many flares are classified as strong (where goes_estimated_mean_class starts with 'M' o
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Calculate the number of strong flares and the share of strong flares per year
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
n_strong = len(strong_flares)

# Compute share of strong flares per year
yearly_counts = df.groupby(df['start_UTC'].dt.year).agg({'goes_estimated_mean_class': lambda x: (x.str.startswith('M') | x.str.startswith('X')).mean()}).reset_index()
yearly_counts.columns = ['year', 'pct_strong']

# Extract the percentage for each year from results
years = list(results['flares_per_year'].keys())
pct_strong_per_year = {}
for year in years:
    # Look for the percentage in yearly_counts, or use 0 if not found
    pct = yearly_counts[yearly_counts['year'] == int(year)]['pct_strong'].values[0] if int(year) in yearly_counts['year'].values else 0
    pct_strong_per_year[year] = round(pct * 100, 1)

# Store result in results
results["n_strong"] = n_strong
results["pct_strong_per_year"] = pct_strong_per_year
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Determine whether the percentage of strong flares increased from year to year across 2022 to 2025
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Check if the percentage of strong flares increased from year to year from 2022 to 2025
years = ["2022", "2023", "2024", "2025"]
pct_strong_per_year = results["pct_strong_per_year"]

# Extract percentages for years 2022 to 2025
pct_2022 = pct_strong_per_year["2022"]
pct_2023 = pct_strong_per_year["2023"]
pct_2024 = pct_strong_per_year["2024"]
pct_2025 = pct_strong_per_year["2025"]

# Check if the percentage increased from year to year
strong_share_increasing = (pct_2023 > pct_2022) and (pct_2024 > pct_2023) and (pct_2025 > pct_2024)

# Update results with the boolean result
results["strong_share_increasing"] = strong_share_increasing
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
