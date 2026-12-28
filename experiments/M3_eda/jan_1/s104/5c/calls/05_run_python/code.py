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
strong_mask = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
years = df['start_UTC'].dt.year.dropna()
yearly_strong = df[strong_mask].groupby(years).size()
yearly_total = df.groupby(years).size()

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year in range(2022, 2026):
    total_count = yearly_total.get(year, 0)
    strong_count = yearly_strong.get(year, 0)
    if total_count > 0:
        pct = (strong_count / total_count) * 100
        pct_strong_per_year[year] = round(pct, 2)

results["pct_strong_per_year"] = pct_strong_per_year

# Save plot
plt.figure(figsize=(10, 6))
years_list = [2022, 2023, 2024, 2025]
pct_values = [results["pct_strong_per_year"].get(year, 0) for year in years_list]
plt.bar(years_list, pct_values, tick_label=years_list)
plt.title("Percentage of Strong Flares (M or X) by Year (2022–2025)")
plt.xlabel("Year")
plt.ylabel("Percentage of Strong Flares (%)")
plt.ylim(0, 100)
plt.savefig("/outputs/pct_strong_per_year.png")
plt.close()

# Print computed percentages
print("2022: ", results["pct_strong_per_year"].get(2022, 0))
print("2023: ", results["pct_strong_per_year"].get(2023, 0))
print("2024: ", results["pct_strong_per_year"].get(2024, 0))
print("2025: ", results["pct_strong_per_year"].get(2025, 0))
results = json.loads(json.dumps(results, default=_plain_result))


print("@@RESULTS@@" + json.dumps(results))
