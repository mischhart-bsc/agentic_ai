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


# ---- Extract the list of unique months from the start_UTC of flares from February 2021 to February 2026
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC
df['start_UTC_month'] = df['start_UTC'].dt.to_period('M')

# Get unique months and count flares per month
monthly_counts = df['start_UTC_month'].value_counts().sort_index()

# Calculate metrics
n_months = len(monthly_counts)
busiest_month = monthly_counts.idxmax()
busiest_month_str = busiest_month.start_time.strftime('%Y-%m')
busiest_month_count = monthly_counts.max()

# Store in results
results["n_months"] = n_months
results["busiest_month"] = busiest_month_str
results["busiest_month_count"] = busiest_month_count
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Count the number of flares per year and classify each flare as strong (M or X) based on goes_estimat
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Count flares per year and classify strong flares
results["flares_per_year"] = {}
results["n_strong"] = 0

# Extract year from start_UTC
df["year"] = df["start_UTC"].dt.year

# Count flares per year
for year in df["year"].unique():
    count = len(df[df["year"] == year])
    results["flares_per_year"][year] = count

# Classify strong flares based on goes_estimated_mean_class
strong_classes = ["M", "X"]
strong_mask = df["goes_estimated_mean_class"].str.startswith(tuple(strong_classes))
results["n_strong"] = strong_mask.sum()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Compute the percentage of strong flares (M or X) for each year from 2022 to 2025
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute the percentage of strong flares (M or X) for each year from 2022 to 2025
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
years = df['start_UTC'].dt.year

# Group by year and count strong flares and total flares for years 2022 to 2025
yearly_counts = df.groupby(df['start_UTC'].dt.year).agg(
    total_flares=('start_UTC', 'count'),
    strong_flares=('goes_estimated_mean_class', lambda x: (x.str.startswith('M') | x.str.startswith('X')).sum())
).reset_index()

# Filter only years 2022 to 2025
yearly_counts = yearly_counts[yearly_counts['start_UTC'].between(2022, 2025)]

# Compute percentage of strong flares per year
pct_strong_per_year = {}
for year, row in yearly_counts.iterrows():
    total = row['total_flares']
    strong = row['strong_flares']
    if total > 0:
        pct = (strong / total) * 100
        pct_strong_per_year[year] = round(pct, 2)

# Store in results
results["pct_strong_per_year"] = pct_strong_per_year
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Create a line plot showing the monthly count of flares from February 2021 to February 2026
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Create a line plot showing the monthly count of flares from February 2021 to February 2026
monthly_flares = df['start_UTC'].dt.to_period('M').value_counts().sort_index()
monthly_flares = monthly_flares.reindex(pd.date_range('2021-02', '2026-02', freq='M')).fillna(0)

months = monthly_flares.index.strftime('%Y-%m').tolist()
counts = monthly_flares.values.tolist()

plt.figure(figsize=(12, 6))
plt.plot(months, counts, marker='o', linestyle='-', color='blue')
plt.title('Monthly Count of Solar Flares from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.grid(True)
plt.tight_layout()

plt.savefig("/outputs/monthly_flares.png")
plt.close()

pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
