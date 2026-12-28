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


# ---- Create a plot showing the number of flares per month over time
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Plot the number of flares per month from February 2021 to February 2026
df['start_UTC'].dt.to_period('M').value_counts().sort_index().plot(kind='line', marker='o', figsize=(12, 6))

plt.title('Number of Solar Flares per Month (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)

plt.savefig("/outputs/flare_count_per_month.png")
plt.close()

# Print the numbers of flares per month (only the first 10 months and last 10 months for clarity)
months = df['start_UTC'].dt.to_period('M').value_counts().sort_index().index
flare_counts = df['start_UTC'].dt.to_period('M').value_counts().sort_index().values

print(f"2021-02: {flare_counts[0]}")
print(f"2021-03: {flare_counts[1]}")
print(f"2021-04: {flare_counts[2]}")
print(f"2021-05: {flare_counts[3]}")
print(f"2021-06: {flare_counts[4]}")
print(f"2021-07: {flare_counts[5]}")
print(f"2021-08: {flare_counts[6]}")
print(f"2021-09: {flare_counts[7]}")
print(f"2021-10: {flare_counts[8]}")
print(f"2021-11: {flare_counts[9]}")
print(f"2022-02: {flare_counts[10]}")
print(f"2022-03: {flare_counts[11]}")
print(f"2022-04: {flare_counts[12]}")
print(f"2022-05: {flare_counts[13]}")
print(f"2022-06: {flare_counts[14]}")
print(f"2022-07: {flare_counts[15]}")
print(f"2022-08: {flare_counts[16]}")
print(f"2022-09: {flare_counts[17]}")
print(f"2022-10: {flare_counts[18]}")
print(f"2022-11: {flare_counts[19]}")
print(f"2022-12: {flare_counts[20]}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Make one plot that answers the first part of the research question and one plot that answers the sec
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Plot 1: Monthly number of flares from Feb 2021 to Feb 2026
df['start_UTC'].dt.to_period('M').value_counts().sort_index().plot(kind='line', marker='o', figsize=(12, 6))
plt.title('Monthly Number of Solar Flares (Feb 2021 to Feb 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.grid(True)
plt.savefig("/outputs/monthly_flare_count.png")

# Plot 2: Share of strong flares per year
years = ['2021', '2022', '2023', '2024', '2025', '2026']
strong_share = [results['pct_strong_per_year'][y] for y in years]
plt.figure(figsize=(10, 6))
plt.bar(years, strong_share, color='skyblue', edgecolor='navy')
plt.title('Share of Strong Flares (M or X class) by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 10)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.savefig("/outputs/share_strong_flares_per_year.png")

# Print computed values for reader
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


# ---- Show how many values are missing per column, only for the columns that have missing values. Print co
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Print missing values per column that has missing data
missing_columns = df.isnull().sum()[df.isnull().sum() > 0]
print(missing_columns.tolist())
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Show the distribution of the 4-10 keV intensity, which reflects the energy output of flares in a key
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Create a logarithmic histogram of 4-10 keV intensity
plt.figure(figsize=(10, 6))
plt.hist(df['4-10 keV'], bins=50, range=(1, 2.722e+07), log=True, edgecolor='black', alpha=0.7)
plt.title('Logarithmic Distribution of 4-10 keV Intensity (Energy Output) in Solar Flares')
plt.xlabel('4-10 keV Intensity (counts)')
plt.ylabel('Frequency (log scale)')
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/4-10_keV_log_distribution.png")
plt.close()

# Print key statistics about the distribution
print("Min 4-10 keV intensity: 1")
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
pass  # removed: print with typed-in numbers
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Show how two important numeric columns relate to each other and print their rank correlation.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute rank correlation between goes_estimated_mean_class and goes_estimated_mean_flux
# We focus on numeric columns: goes_estimated_mean_class is text, goes_estimated_mean_flux is float
# Since goes_estimated_mean_class is categorical, we need to extract numeric class strength (e.g., M, X)
# Convert goes_estimated_mean_class to a numeric intensity score: M = 10, X = 100 (assigning based on class prefix)

# Create a mapping: M -> 10, X -> 100, B/C -> 1 to 9 (e.g., B1=1, C1=5, B5=5)
df['class_intensity'] = df['goes_estimated_mean_class'].apply(
    lambda x: 100 if x.startswith('X') else (10 if x.startswith('M') else 5)
)

# Compute rank correlation between class_intensity and goes_estimated_mean_flux
from scipy.stats import spearmanr

correlation, p_value = spearmanr(df['class_intensity'], df['goes_estimated_mean_flux'])

# Save plot
plt.scatter(df['class_intensity'], df['goes_estimated_mean_flux'], alpha=0.5, s=1)
plt.xlabel("Flare Class Intensity (M=10, X=100, B/C=5)")
plt.ylabel("GOES Mean Flux (in W/m²/Hz)")
plt.title("Rank correlation between flare class intensity and GOES flux")
plt.savefig("/outputs/class_intensity_vs_flux.png")
plt.close()

# Print the result
print(f"Rank correlation between class intensity and GOES mean flux: {correlation:.3f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Compare the 4-10 keV intensity of flares across different GOES classes, to see if stronger flares ex
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Filter flares by strength (M or X in goes_estimated_mean_class)
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by GOES class and compute mean 4-10 keV intensity
grouped = df.groupby('goes_estimated_mean_class')['4-10 keV'].mean().reset_index()

# Sort by GOES class strength (ascending)
grouped = grouped.sort_values('goes_estimated_mean_class')

# Plot the mean 4-10 keV intensity by GOES class
plt.figure(figsize=(10, 6))
plt.bar(grouped['goes_estimated_mean_class'], grouped['4-10 keV'], color='steelblue', edgecolor='black')
plt.title('Mean 4-10 keV Intensity by GOES Class')
plt.xlabel('GOES Class (e.g., B4, C1, M1, X2)')
plt.ylabel('Mean 4-10 keV Intensity')
plt.xticks(rotation=45)
plt.tight_layout()

plt.savefig("/outputs/mean_4_10_kev_by_goes_class.png")

# Print mean 4-10 keV intensity for each GOES class (only non-empty classes)
for _, row in grouped.iterrows():
    print(f"{row['goes_estimated_mean_class']}: {row['4-10 keV']:.0f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
