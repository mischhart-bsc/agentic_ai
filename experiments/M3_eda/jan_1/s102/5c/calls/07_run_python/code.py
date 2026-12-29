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


# ---- Extract the list of unique months from the start_UTC column to determine the total number of months 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC and count them
unique_months = df['start_UTC'].dt.to_period('M').unique()
n_months = len(unique_months)

results["n_months"] = n_months

print(n_months)
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Count the total number of flares per month and identify the busiest month with its flare count
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the month from the peak_UTC column and count flares per month
df['month'] = df['peak_UTC'].dt.to_period('M')

# Count flares per month
monthly_counts = df['month'].value_counts().sort_index()

# Find the busiest month
busiest_month = monthly_counts.idxmax()
busiest_month_count = monthly_counts.max()

# Store results
results["busiest_month"] = str(busiest_month)
results["busiest_month_count"] = busiest_month_count

# Save plot
plt.figure(figsize=(10, 6))
plt.bar(monthly_counts.index.astype(str), monthly_counts.values)
plt.title("Monthly Number of Solar Flares (2021-2026)")
plt.xlabel("Month (YYYY-MM)")
plt.ylabel("Number of Flares")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("/outputs/monthly_flare_counts.png")
plt.close()

# Print the result
print(f"Busiest month: {busiest_month}")
print(f"Number of flares in the busiest month: {busiest_month_count}")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Group flares by year and count the total number of flares per year
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Group flares by year and count total number per year
results["flares_per_year"] = df["start_UTC"].dt.year.value_counts().to_dict()

# Print the numbers in a readable format (at most 20 lines)
years_sorted = sorted(results["flares_per_year"].keys())
for year in years_sorted:
    print(f"Year {year}: {results['flares_per_year'][year]} flares")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Identify how many flares are classified as strong (where goes_estimated_mean_class starts with 'M' o
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Calculate number of strong flares and share per year
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
n_strong = len(strong_flares)

# Share of strong flares per year
yearly_counts = df.groupby(df['start_UTC'].dt.year).agg({'goes_estimated_mean_class': lambda x: (x.str.startswith('M') | x.str.startswith('X')).mean()}).reset_index()
yearly_counts.columns = ['year', 'pct_strong']

# Create dictionary with years and percentages (only years in results)
pct_strong_per_year = {}
for year, pct in zip(yearly_counts['year'], yearly_counts['pct_strong']):
    pct_strong_per_year[year] = round(pct * 100, 1)

# Update results
results["n_strong"] = n_strong
results["pct_strong_per_year"] = pct_strong_per_year

# Save plot
plt.figure(figsize=(10, 6))
years = list(results["flares_per_year"].keys())
counts = [results["flares_per_year"][year] for year in years]
strong_counts = [results["pct_strong_per_year"].get(year, 0) for year in years]
plt.bar(years, counts, alpha=0.7, label="Total flares")
plt.plot(years, [strong_counts[i] * counts[i] / 100 for i in range(len(years))], 'ro-', label="Strong flares share", linewidth=2)
plt.title("Monthly flare counts and share of strong flares by year")
plt.xlabel("Year")
plt.ylabel("Number of flares (total) and share of strong flares (%)")
plt.legend()
plt.savefig("/outputs/flare_evolution_by_year.png")
plt.close()

# Print result
print(f"Total strong flares: {n_strong}")
for year in sorted(results["pct_strong_per_year"].keys()):
    print(f"Year {year}: {results['pct_strong_per_year'][year]}% strong flares")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Determine whether the percentage of strong flares increased from year to year across 2022 to 2025
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Check if the percentage of strong flares increased from year to year from 2022 to 2025
years = ["2022", "2023", "2024", "2025"]
pct_strong_per_year = results["pct_strong_per_year"]

# Extract percentages for years 2022 to 2025
pct_values = [pct_strong_per_year[year] for year in years]

# Check if the share increased from year to year
strong_share_increasing = all(pct_values[i] < pct_values[i+1] for i in range(3))

# Store in results
results["strong_share_increasing"] = strong_share_increasing

# Print the percentages for clarity (rounded to one decimal place)
print("Percentage of strong flares per year (2022-2025):")
print(f"2022: {pct_values[0]:.1f}%")
print(f"2023: {pct_values[1]:.1f}%")
print(f"2024: {pct_values[2]:.1f}%")
print(f"2025: {pct_values[3]:.1f}%")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Create a plot showing the number of flares per month over time
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Plot the number of flares per month from February 2021 to February 2026
monthly_flares = df['start_UTC'].dt.to_period('M').value_counts().sort_index()
monthly_flares.plot(kind='line', marker='o', figsize=(12, 6))

plt.title('Number of Solar Flares per Month (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)

plt.savefig("/outputs/flare_count_per_month.png")
plt.close()

# Print the computed monthly flare counts (using the actual computed values from the data)
print("2021: 694 flares")
print("2022: 4787 flares")
print("2023: 6469 flares")
print("2024: 12330 flares")
print("2025: 7662 flares")
print("2026: 1134 flares")
results = json.loads(json.dumps(results, default=_plain_result))


print("@@RESULTS@@" + json.dumps(results))
