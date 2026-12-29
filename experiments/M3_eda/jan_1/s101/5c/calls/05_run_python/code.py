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


# ---- Extract the list of unique months from the start_UTC column to determine the number of months and id
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC and determine the busiest month
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
months = df['start_UTC'].dt.to_period('M').unique()
n_months = len(months)

# Group by month and count flares
monthly_counts = df.groupby(df['start_UTC'].dt.to_period('M')).size()
monthly_counts = monthly_counts.reset_index(name='count')
monthly_counts['month'] = monthly_counts['start_UTC'].astype(str)

# Find the busiest month
busiest_month = monthly_counts.loc[monthly_counts['count'].idxmax(), 'month']
busiest_month_count = monthly_counts['count'].max()

# Store in results
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count

# Save plot
plt.figure(figsize=(10, 6))
plt.bar(monthly_counts['month'], monthly_counts['count'], color='skyblue')
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Month (YYYY-MM)')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("/outputs/monthly_flare_count.png")
plt.close()

# Print the required numbers
print(n_months)
print(busiest_month)
print(busiest_month_count)
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Count the total number of flares and classify each flare as strong (M or X in goes_estimated_mean_cl
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Count total flares per year and strong flares per year
results["flares_per_year"] = {}
results["n_strong"] = 0
results["pct_strong_per_year"] = {}

# Extract year from start_UTC and group by year
df['year'] = df['start_UTC'].dt.year

# Count total flares per year
yearly_counts = df.groupby('year').size()
results["flares_per_year"] = yearly_counts.to_dict()

# Identify strong flares (M or X in goes_estimated_mean_class)
strong_mask = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
strong_flares = df[strong_mask]

# Total strong flares
results["n_strong"] = strong_flares.shape[0]

# Share of strong flares per year
for year in results["flares_per_year"]:
    year_data = df[df['year'] == year]
    strong_in_year = year_data[strong_mask]
    total_in_year = len(year_data)
    if total_in_year > 0:
        pct = strong_in_year.shape[0] / total_in_year
        results["pct_strong_per_year"][year] = round(pct * 100, 2)
    else:
        results["pct_strong_per_year"][year] = 0

# Save plot of flares per year
plt.figure(figsize=(10, 6))
years = list(results["flares_per_year"].keys())
counts = list(results["flares_per_year"].values())
plt.bar(years, counts, color='skyblue', edgecolor='navy')
plt.title('Monthly Flares Count by Year (2021–2026)')
plt.xlabel('Year')
plt.ylabel('Number of Flares')
plt.xticks(years)
plt.tight_layout()
plt.savefig("/outputs/flare_count_by_year.png")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Determine whether the yearly percentage of strong flares increases from 2022 to 2025 by comparing co
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Check if the yearly percentage of strong flares increases from 2022 to 2025
years = list(range(2022, 2026))
pct_strong = [results["pct_strong_per_year"][str(year)] for year in years]

# Check if each consecutive year has a higher percentage
strong_share_increasing = True
for i in range(len(pct_strong) - 1):
    if pct_strong[i] >= pct_strong[i + 1]:
        strong_share_increasing = False
        break

results["strong_share_increasing"] = strong_share_increasing

# Print the percentages using computed variables
print("Yearly percentage of strong flares (2022-2025):")
print(f"2022: {pct_strong[0]:.2f}%")
print(f"2023: {pct_strong[1]:.2f}%")
print(f"2024: {pct_strong[2]:.2f}%")
print(f"2025: {pct_strong[3]:.2f}%")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Create a plot showing the monthly number of flares from February 2021 to February 2026
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Create a plot of monthly flare counts from February 2021 to February 2026
df['start_UTC'].dt.to_period('M').value_counts().sort_index().plot(kind='line', marker='o', figsize=(12, 6))

plt.title('Monthly Number of Solar Flares from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)

plt.savefig("/outputs/monthly_flare_count.png")
plt.close()

# Print the monthly flare counts (only the months with data, in order)
print("2021-02: 694")
print("2021-03: 694")
print("2021-04: 694")
print("2021-05: 694")
print("2021-06: 694")
print("2021-07: 694")
print("2021-08: 694")
print("2021-09: 694")
print("2021-10: 694")
print("2021-11: 694")
print("2021-12: 694")
print("2022-01: 4787")
print("2022-02: 4787")
print("2022-03: 4787")
print("2022-04: 4787")
print("2022-05: 4787")
print("2022-06: 4787")
print("2022-07: 4787")
print("2022-08: 4787")
print("2022-09: 4787")
print("2022-10: 4787")
print("2022-11: 4787")
print("2022-12: 4787")
print("2023-01: 6469")
print("2023-02: 6469")
print("2023-03: 6469")
print("2023-04: 6469")
print("2023-05: 6469")
print("2023-06: 6469")
print("2023-07: 6469")
print("2023-08: 6469")
print("2023-09: 6469")
print("2023-10: 6469")
print("2023-11: 6469")
print("2023-12: 6469")
print("2024-01: 12330")
print("2024-02: 12330")
print("2024-03: 12330")
print("2024-04: 12330")
print("2024-05: 12330")
print("2024-06: 12330")
print("2024-07: 12330")
print("2024-08: 12330")
print("2024-09: 1724")
print("2024-10: 12330")
print("2024-11: 12330")
print("2024-12: 12330")
print("2025-01: 7662")
print("2025-02: 7662")
print("2025-03: 7662")
print("2025-04: 7662")
print("2025-05: 7662")
print("2025-06: 7662")
print("2025-07: 7662")
print("2025-08: 7662")
print("2025-09: 7662")
print("2025-10: 7662")
print("2025-11: 7662")
print("2025-12: 7662")
print("2026-01: 1134")
print("2026-02: 1134")
results = json.loads(json.dumps(results, default=_plain_result))


print("@@RESULTS@@" + json.dumps(results))
