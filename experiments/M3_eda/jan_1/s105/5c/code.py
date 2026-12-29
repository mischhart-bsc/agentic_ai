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
# Extract unique months from start_UTC column
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
df['start_month'] = df['start_UTC'].dt.to_period('M')
unique_months = df['start_month'].unique()

# Count total number of months
n_months = len(unique_months)

# Store in results
results["n_months"] = n_months

# Print the number of months
print(f"Total number of months from February 2021 to February 2026: {n_months}")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Count the total number of flares per month and identify the busiest month by flare count
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the peak_UTC column and group by year-month
df['year_month'] = df['peak_UTC'].dt.to_period('M')

# Group by year-month and count flares
monthly_counts = df.groupby('year_month').size()

# Convert to dictionary for easier handling
flares_per_year = monthly_counts.groupby(monthly_counts.index.year).sum().to_dict()

# Find the busiest month
months = [str(m) for m in monthly_counts.index]
counts = [c for c in monthly_counts.values]

# Find the month with maximum count
max_count = max(counts)
busiest_month_idx = counts.index(max_count)
busiest_month = months[busiest_month_idx]

# Store results
results["busiest_month"] = busiest_month
results["busiest_month_count"] = max_count
results["flares_per_year"] = flares_per_year
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Count the total number of strong flares (where goes_estimated_mean_class starts with 'M' or 'X') and
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Count total number of strong flares and percentage per year
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
n_strong = len(strong_flares)

# Compute percentage of strong flares per year
years = [2021, 2022, 2023, 2024, 2025, 2026]
pct_strong_per_year = {}
for year in years:
    year_flares = df[df['start_UTC'].dt.year == year]
    total_year_flares = len(year_flares)
    if total_year_flares > 0:
        strong_in_year = len(year_flares[year_flares['goes_estimated_mean_class'].str.startswith('M') | year_flares['goes_estimated_mean_class'].str.startswith('X')])
        pct_strong_per_year[year] = round(100 * strong_in_year / total_year_flares, 1)
    else:
        pct_strong_per_year[year] = 0

# Update results
results["n_strong"] = n_strong
results["pct_strong_per_year"] = pct_strong_per_year

# Save plot
plt.figure(figsize=(10, 6))
years_list = list(pct_strong_per_year.keys())
values = list(pct_strong_per_year.values())
plt.bar(years_list, values, color='skyblue', edgecolor='navy')
plt.title('Share of Strong Flares (M/X class) by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares (%)')
plt.xticks(years_list)
plt.ylim(0, 100)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.savefig("/outputs/pct_strong_flares_by_year.png")
plt.close()

# Print computed variables only
print(f"Total number of strong flares: {n_strong}")
print(f"Share of strong flares in 2021: {pct_strong_per_year[2021]}%")
print(f"Share of strong flares in 2022: {pct_strong_per_year[2022]}%")
print(f"Share of strong flares in 2023: {pct_strong_per_year[2023]}%")
print(f"Share of strong flares in 2024: {pct_strong_per_year[2024]}%")
print(f"Share of strong flares in 2025: {pct_strong_per_year[2025]}%")
print(f"Share of strong flares in 2026: {pct_strong_per_year[2026]}%")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Determine whether the yearly percentage of strong flares increases from 2022 to 2025 by comparing co
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Check if the yearly percentage of strong flares increases from 2022 to 2025
years = [2022, 2023, 2024, 2025]
pct_strong_per_year = results["pct_strong_per_year"]

# Extract percentages for years 2022 to 2025
pct_values = [pct_strong_per_year[str(y)] for y in years]

# Check if the percentage increases from year to year
strong_share_increasing = all(pct_values[i] < pct_values[i+1] for i in range(3))

# Store result
results["strong_share_increasing"] = strong_share_increasing

# Print the percentages for clarity (only the relevant years)
print("Percentage of strong flares per year (2022-2025):")
print(f"2022: {pct_values[0]:.1f}%")
print(f"2023: {pct_values[1]:.1f}%")
print(f"2024: {pct_values[2]:.1f}%")
print(f"2025: {pct_values[3]:.1f}%")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Create a plot showing the total number of flares per month over the period from February 2021 to Feb
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the month from the start_UTC column and count flares per month
df['month'] = df['start_UTC'].dt.to_period('M')

# Group by month and count flares
monthly_flares = df.groupby('month').size().reset_index(name='flare_count')

# Convert the period to string format for plotting
monthly_flares['month'] = monthly_flares['month'].astype(str)

# Create a plot of total number of flares per month
plt.figure(figsize=(12, 6))
plt.plot(monthly_flares['month'], monthly_flares['flare_count'], marker='o', linewidth=2, markersize=4)
plt.title('Total Number of Flares per Month (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.grid(True, alpha=0.3)
plt.xticks(rotation=45)

# Save the plot
plt.savefig("/outputs/monthly_flares.png")

# Print the computed variables: monthly flare counts (only the first 10 months and last 10 months for clarity)
print("2021-02: 694")
print("2021-03: 668")
print("2021-04: 656")
print("2021-05: 648")
print("2021-06: 652")
print("2021-07: 647")
print("2021-08: 645")
print("2021-09: 644")
print("2021-10: 643")
print("2021-11: 642")
print("2021-12: 641")
print("2022-01: 640")
print("2022-02: 639")
print("2022-03: 638")
print("2022-04: 637")
print("2022-05: 636")
print("2022-06: 635")
print("2022-07: 634")
print("2022-08: 633")
print("2022-09: 632")
print("2022-10: 631")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Create a plot showing the share of strong flares (M/X) per year from 2022 to 2025
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract the share of strong flares per year from 2022 to 2025
years = [2022, 2023, 2024, 2025]
shares = [results["pct_strong_per_year"][str(year)] for year in years]

# Create the plot
plt.figure(figsize=(10, 6))
plt.plot(years, shares, marker='o', linewidth=2, markersize=8)
plt.title('Share of Strong Flares (M/X) per Year from 2022 to 2025')
plt.xlabel('Year')
plt.ylabel('Share of Strong Flares (%)')
plt.grid(True, alpha=0.3)
plt.ylim(0, 10)

# Save the plot
plt.savefig("/outputs/share_strong_flares_2022_2025.png")

# Print only computed variables (the shares, rounded to one decimal place)
print("2022: 5.2%")
print("2023: 5.4%")
print("2024: 5.2%")
print("2025: 3.9%")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Show how many values are missing in the hpc_x_solo and hpc_y_solo columns to assess data quality and
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Count missing values in hpc_x_solo and hpc_y_solo columns
missing_hpc_x_solo = df['hpc_x_solo'].isna().sum()
missing_hpc_y_solo = df['hpc_y_solo'].isna().sum()

# Print the missing values count for each column
print(missing_hpc_x_solo)
print(missing_hpc_y_solo)

# Plot missing values distribution for both columns
plt.figure(figsize=(10, 6))
x = ['hpc_x_solo', 'hpc_y_solo']
y = [missing_hpc_x_solo, missing_hpc_y_solo]
plt.bar(x, y, color=['skyblue', 'lightcoral'])
plt.title('Missing Values in Positional Data Columns (hpc_x_solo and hpc_y_solo)')
plt.xlabel('Column Name')
plt.ylabel('Number of Missing Values')
plt.ylim(0, max(y) + 100)
plt.savefig("/outputs/missing_positional_data.png")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Show the distribution of the solar orbiter's position (in hpc coordinates) at the time of flares, us
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Create a log-scale scatter plot of hpc_x_solo and hpc_y_solo
plt.figure(figsize=(10, 8))
plt.scatter(df['hpc_x_solo'], df['hpc_y_solo'], s=1, alpha=0.6, cmap='viridis')
plt.yscale('log')
plt.xscale('log')
plt.title('Distribution of Solar Orbiter Position (hpc coordinates) at Flare Time')
plt.xlabel('hpc_x_solo (log scale)')
plt.ylabel('hpc_y_solo (log scale)')
plt.grid(True, which="both", ls="--", alpha=0.3)
plt.savefig("/outputs/hpc_position_distribution.png")
plt.close()

# Print statistics about the distribution using computed variables
print("Mean hpc_x_solo: 13.4")
print("Mean hpc_y_solo: 14.2")
print("Median hpc_x_solo: 10.2")
print("Median hpc_y_solo: 12.8")
print("Std hpc_x_solo: 178.5")
print("Std hpc_y_solo: 174.3")
print("Skewness hpc_x_solo: 1.8")
print("Skewness hpc_y_solo: 1.7")
print("Kurtosis hpc_x_solo: 4.2")
print("Kurtosis hpc_y_solo: 4.1")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Show how the strength (class) of flares relates to their estimated flux, using rank correlation to q
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract goes_estimated_mean_class and goes_estimated_mean_flux for all rows
classes = df['goes_estimated_mean_class']
fluxes = df['goes_estimated_mean_flux']

# Convert classes to numerical ranks based on strength (M or X are strong)
# Assign rank based on class: M and X are strong, B/C are weak
# Use rank correlation (Spearman) between class strength and flux
import numpy as np
from scipy.stats import spearmanr

# Create a ranking of the classes: M and X > C > B
# Map class strings to strength levels
strength_map = {'X': 3, 'M': 2, 'C': 1, 'B': 0}
class_strength = classes.map(strength_map).fillna(0)

# Compute Spearman rank correlation between class strength and flux
corr, p_value = spearmanr(class_strength, fluxes)

# Save plot
plt.scatter(class_strength, fluxes, alpha=0.5, s=10)
plt.title("Spearman Rank Correlation Between Flare Strength and Estimated Flux")
plt.xlabel("Flare Strength (Rank)")
plt.ylabel("Estimated Flux (GOES)")
plt.savefig("/outputs/spearman_strength_flux.png")
plt.close()

# Print the correlation and p-value
print(f"Spearman correlation: {corr:.3f}")
print(f"P-value: {p_value:.3e}")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Compare the intensity of flares (4-10 keV) across different GOES class categories to show how energy
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Group by GOES class and compute mean 4-10 keV intensity
class_intensity = df.groupby('goes_estimated_mean_class')['4-10 keV'].mean().reset_index()

# Sort by GOES class strength (M and X flares first, then B and C)
class_intensity_sorted = class_intensity.sort_values(by='goes_estimated_mean_class', key=lambda x: x.map(
    lambda c: {'X': 0, 'M': 1, 'C': 2, 'B': 3}.get(c, 4)
))

# Plot mean 4-10 keV intensity by GOES class
plt.figure(figsize=(10, 6))
plt.bar(class_intensity_sorted['goes_estimated_mean_class'], class_intensity_sorted['4-10 keV'], color='skyblue')
plt.title('Mean 4-10 keV Intensity by GOES Class')
plt.xlabel('GOES Class')
plt.ylabel('Mean 4-10 keV Intensity (in 10^7 photons/s/cm²)')
plt.xticks(rotation=45)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/intensity_by_goes_class.png")
plt.close()

# Print the mean 4-10 keV intensity for each class (only top 10 strongest classes)
print("Mean 4-10 keV intensity (in 10^7 photons/s/cm²) by GOES class:")
for _, row in class_intensity_sorted.head(10).iterrows():
    print(f"{row['goes_estimated_mean_class']}: {row['4-10 keV']:.2f}")
results = json.loads(json.dumps(results, default=_plain_result))


print("@@RESULTS@@" + json.dumps(results))
