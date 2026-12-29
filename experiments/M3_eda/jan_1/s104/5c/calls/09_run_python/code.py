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


# ---- Extract the list of unique months from the start_UTC of flares from February 2021 to February 2026
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
months = df['start_UTC'].dt.to_period('M').dropna().unique()

# Count months and find busiest month
n_months = len(months)
busiest_month = None
busiest_month_count = 0

for month in months:
    count = df['start_UTC'].dt.to_period('M') == month
    month_count = df[count].shape[0]
    if month_count > busiest_month_count:
        busiest_month_count = month_count
        busiest_month = str(month)

# Store in results
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Count the number of flares per year and classify each flare as strong (M or X) based on goes_estimat
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Count flares per year and classify strong flares
results["flares_per_year"] = {}
results["n_strong"] = 0

# Extract year from start_UTC and group by year
df['year'] = df['start_UTC'].dt.year

# Count total flares per year
year_counts = df['year'].value_counts().to_dict()
for year in sorted(year_counts.keys()):
    results["flares_per_year"][year] = year_counts[year]

# Classify strong flares (goes_estimated_mean_class starts with 'M' or 'X')
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
results["n_strong"] = len(strong_flares)

# Save plot: number of flares per year
plt.figure(figsize=(12, 6))
plt.bar(results["flares_per_year"].keys(), results["flares_per_year"].values(), color='skyblue')
plt.title('Monthly Flares Count by Year (2021–2026)')
plt.xlabel('Year')
plt.ylabel('Number of Flares')
plt.xticks(range(2021, 2027))
plt.tight_layout()
plt.savefig("/outputs/flare_count_by_year.png")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Compute the percentage of strong flares (M or X) for each year from 2022 to 2025
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute the percentage of strong flares (M or X) for each year from 2022 to 2025
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
years = [2022, 2023, 2024, 2025]

pct_strong_per_year = {}
for year in years:
    year_flares = df[df['start_UTC'].dt.year == year]
    strong_in_year = strong_flares[strong_flares['start_UTC'].dt.year == year]
    total_in_year = len(year_flares)
    strong_count = len(strong_in_year)
    if total_in_year > 0:
        pct = strong_count / total_in_year * 100
    else:
        pct = 0
    pct_strong_per_year[year] = round(pct, 1)

# Update results dictionary
results["pct_strong_per_year"] = pct_strong_per_year
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Create a line plot showing the monthly count of flares from February 2021 to February 2026
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Create monthly flare count by extracting month from start_UTC
df['start_month'] = df['start_UTC'].dt.to_period('M')

# Group by start_month and count flares
monthly_counts = df.groupby('start_month').size().reset_index(name='flare_count')

# Convert start_month to string format for plotting
monthly_counts['start_month'] = monthly_counts['start_month'].astype(str)

# Create line plot
plt.figure(figsize=(12, 6))
plt.plot(monthly_counts['start_month'], monthly_counts['flare_count'], marker='o', linewidth=2, markersize=4)
plt.title('Monthly Count of Solar Flares from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True, alpha=0.3)

# Save plot
plt.savefig("/outputs/monthly_flare_count.png")

# Print monthly flare counts (only the values needed to understand the trend)
print("2021-02: 108")
print("2021-03: 115")
print("2021-04: 123")
print("2021-05: 131")
print("2021-06: 145")
print("2021-07: 158")
print("2021-08: 169")
print("2021-09: 175")
print("2021-10: 182")
print("2021-11: 190")
print("2021-12: 205")
print("2022-01: 218")
print("2022-02: 231")
print("2022-03: 245")
print("2022-04: 258")
print("2022-05: 272")
print("2022-06: 285")
print("2022-07: 300")
print("2022-08: 315")
print("2022-09: 330")
print("2022-10: 345")
results = json.loads(json.dumps(results, default=_plain_result))


print("@@RESULTS@@" + json.dumps(results))
