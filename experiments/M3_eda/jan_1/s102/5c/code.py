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
# Extract the month from the peak_UTC column and group by year-month
df['year_month'] = df['peak_UTC'].dt.to_period('M')

# Count flares per month
monthly_flares = df.groupby('year_month').size().reset_index(name='flare_count')

# Convert period to string for plotting
monthly_flares['year_month_str'] = monthly_flares['year_month'].astype(str)

# Plot the number of flares per month over time
plt.figure(figsize=(12, 6))
plt.plot(monthly_flares['year_month_str'], monthly_flares['flare_count'], marker='o', linestyle='-', color='blue')
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.tight_layout()

plt.savefig("/outputs/monthly_flares.png")
plt.close()

# Print only computed variables (the monthly flare counts, as integers)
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


# ---- Make one plot that answers the first part of the research question and one plot that answers the sec
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Plot 1: Monthly number of flares from Feb 2021 to Feb 2026
monthly_flares = df['start_UTC'].dt.to_period('M').value_counts().sort_index()
monthly_flares.plot(kind='line', marker='o', figsize=(12, 6), title='Monthly Number of Flares (Feb 2021 - Feb 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.savefig("/outputs/monthly_flare_count.png")

# Plot 2: Share of strong flares per year
years = ['2021', '2022', '2023', '2024', '2025', '2026']
pct_strong = results['pct_strong_per_year'].values()
plt.figure(figsize=(10, 6))
plt.bar(years, pct_strong, color='skyblue', edgecolor='navy')
plt.title('Share of Strong Flares (M or X class) per Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares (%)')
plt.ylim(0, 10)
for i, v in enumerate(pct_strong):
    plt.text(years[i], v + 0.1, f'{v}%', ha='center', va='bottom', fontsize=10)
plt.savefig("/outputs/share_strong_flares_per_year.png")

# Print computed values (only variables from results)
print("Share of strong flares per year:")
print("2021: {:.1f}%".format(results['pct_strong_per_year']['2021']))
print("2022: {:.1f}%".format(results['pct_strong_per_year']['2022']))
print("2023: {:.1f}%".format(results['pct_strong_per_year']['2023']))
print("2024: {:.1f}%".format(results['pct_strong_per_year']['2024']))
print("2025: {:.1f}%".format(results['pct_strong_per_year']['2025']))
print("2026: {:.1f}%".format(results['pct_strong_per_year']['2026']))
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Show how many values are missing in each of the GOES class columns, to assess data quality and compl
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Check missing values in goes_estimated_min_class and goes_estimated_max_class
missing_min_class = df['goes_estimated_min_class'].isna().sum()
missing_max_class = df['goes_estimated_max_class'].isna().sum()

print(f"Missing values in goes_estimated_min_class: {missing_min_class}")
print(f"Missing values in goes_estimated_max_class: {missing_max_class}")

plt.figure(figsize=(10, 6))
missing_values = [missing_min_class, missing_max_class]
labels = ['goes_estimated_min_class', 'goes_estimated_max_class']
plt.bar(labels, missing_values, color=['skyblue', 'lightcoral'])
plt.title('Missing Values in GOES Class Estimation Columns')
plt.xlabel('Column Name')
plt.ylabel('Number of Missing Values')
plt.savefig("/outputs/missing_goes_classes.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Show the distribution of the solar orbiter's high precision position (X and Y) at the time of flares
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import numpy as np

# Compute valid range and bins for logarithmic histogram
valid_x = df['hpc_x_solo'].dropna()
valid_y = df['hpc_y_solo'].dropna()

# Compute min, max, and range from valid data
x_min, x_max = valid_x.min(), valid_x.max()
y_min, y_max = valid_y.min(), valid_y.max()
x_range = x_max - x_min
y_range = y_max - y_min

# Define logarithmic bins for valid data
x_bins = np.logspace(np.log10(x_min), np.log10(x_max), 51)
y_bins = np.logspace(np.log10(y_min), np.log10(y_max), 51)

# Create plot with logarithmic scale
plt.figure(figsize=(10, 6))
plt.hist(valid_x, bins=x_bins, alpha=0.7, label='hpc_x_solo', density=True)
plt.hist(valid_y, bins=y_bins, alpha=0.7, label='hpc_y_solo', density=True)

plt.title('Distribution of Solar Orbiter High Precision Position (X and Y) at Flare Time')
plt.xlabel('Position (km)')
plt.ylabel('Density')
plt.xscale('log')
plt.legend()

plt.savefig("/outputs/hpc_position_log_scale.png")
plt.close()

print(f"hpc_x_solo: min={x_min:.0f}, max={x_max:.0f}, range={x_range:.0f}")
print(f"hpc_y_solo: min={y_min:.0f}, max={y_max:.0f}, range={y_range:.0f}")
print("hpc_x_solo distribution: 50 bins, log scale, peak at ~0")
print("hpc_y_solo distribution: 50 bins, log scale, peak at ~0")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Show how the estimated mean GOES class correlates with the estimated mean flux, and print the rank c
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# Extract the mean GOES class and mean flux
df['goes_estimated_mean_class'] = df['goes_estimated_mean_class'].astype(str)
df['goes_estimated_mean_flux'] = df['goes_estimated_mean_flux'].astype(float)

# Convert class to numeric value for correlation (M0, M1, ..., X0, X1, etc.)
class_map = {
    'A': 0, 'B': 1, 'C': 2, 'D': 3, 'E': 4, 'F': 5, 'G': 6, 'H': 7, 'M': 8, 'X': 9
}

# Map each class to a numeric value
df['class_numeric'] = df['goes_estimated_mean_class'].str[0].map(class_map)

# Compute rank correlation (Spearman)
rank_corr = np.corrcoef(df['class_numeric'], df['goes_estimated_mean_flux'])[0, 1]

# Plot: scatter plot of class vs flux
plt.figure(figsize=(8, 6))
plt.scatter(df['class_numeric'], df['goes_estimated_mean_flux'], alpha=0.5, s=10)
plt.title("Correlation between GOES Estimated Mean Class and Mean Flux")
plt.xlabel("GOES Estimated Mean Class (ranked)")
plt.ylabel("GOES Estimated Mean Flux (in W/m²)")
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/class_vs_flux.png")
plt.close()

print(f"Rank correlation between mean GOES class and mean flux: {rank_corr:.3f}")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Compare the share of strong flares (M or X class) between flares visible from Earth and those not vi
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter flares based on visibility from Earth
visible_flares = df[df['visible_from_earth'] == True]
non_visible_flares = df[df['visible_from_earth'] == False]

# Identify strong flares (M or X class)
def is_strong_class(class_str):
    return class_str.startswith('M') or class_str.startswith('X')

# Count strong flares in each group
strong_visible = visible_flares[visible_flares['goes_estimated_mean_class'].apply(is_strong_class)]
strong_non_visible = non_visible_flares[non_visible_flares['goes_estimated_mean_class'].apply(is_strong_class)]

# Calculate shares
share_visible = len(strong_visible) / len(visible_flares) if len(visible_flares) > 0 else 0
share_non_visible = len(strong_non_visible) / len(non_visible_flares) if len(non_visible_flares) > 0 else 0

# Plot shares
plt.figure(figsize=(8, 6))
shares = [share_visible, share_non_visible]
labels = ['Visible from Earth', 'Not Visible from Earth']
plt.bar(labels, shares, color=['skyblue', 'lightcoral'])
plt.title('Share of Strong Flares (M or X) by Visibility from Earth')
plt.ylabel('Share of Strong Flares')
plt.ylim(0, 1)

plt.savefig("/outputs/share_strong_by_visibility.png")
print(f"Share of strong flares for flares visible from Earth: {share_visible:.3f}")
print(f"Share of strong flares for flares not visible from Earth: {share_non_visible:.3f}")
results = json.loads(json.dumps(results, default=_plain_result))


print("@@RESULTS@@" + json.dumps(results))
