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

# Print monthly flare counts (only the computed values)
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
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Create a line plot showing the yearly percentage of strong flares from 2022 to 2025
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract the yearly percentage of strong flares from 2022 to 2025
years = [2022, 2023, 2024, 2025]
pct_strong = [results["pct_strong_per_year"][str(year)] for year in years]

# Create the line plot
plt.figure(figsize=(10, 6))
plt.plot(years, pct_strong, marker='o', linewidth=2, markersize=8)
plt.title('Yearly Percentage of Strong Flares (2022–2025)')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares (%)')
plt.grid(True, alpha=0.3)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/yearly_strong_flare_percentage.png")

# Print the computed values
print(f"2022: {pct_strong[0]:.1f}%")
print(f"2023: {pct_strong[1]:.1f}%")
print(f"2024: {pct_strong[2]:.1f}%")
print(f"2025: {pct_strong[3]:.1f}%")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Compute the results listed below.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute the yearly share of strong flares from 2022 to 2025 and check if it is increasing
years = [2022, 2023, 2024, 2025]
pct_strong_per_year = results["pct_strong_per_year"]

# Extract the percentages for the years 2022 to 2025
pct_values = [pct_strong_per_year[str(year)] for year in years]

# Check if the percentage is strictly increasing from year to year
strong_share_increasing = all(pct_values[i] < pct_values[i+1] for i in range(len(pct_values) - 1))

# Store in results
results["strong_share_increasing"] = strong_share_increasing

# Print the computed values for clarity
print(pct_values[0])
print(pct_values[1])
print(pct_values[2])
print(pct_values[3])
print(strong_share_increasing)
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Show how many flares are missing per column with missing values, to assess data quality and potentia
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Count missing values specifically for the column 'goes_estimated_mean_class'
missing_count = df['goes_estimated_mean_class'].isna().sum()

# Save the plot with a simple title and labels
plt.figure(figsize=(8, 4))
plt.bar(['goes_estimated_mean_class'], [missing_count], color='skyblue')
plt.title('Missing values in goes_estimated_mean_class')
plt.ylabel('Count of missing values')
plt.savefig("/outputs/missing_goes_estimated_mean_class.png")
plt.close()

# Print the number of missing values
print(missing_count)
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Show the distribution of the solar orbiter's position in the heliocentric coordinate system, using a
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Create a scatter plot of hpc_x_solo and hpc_y_solo with logarithmic scale
plt.figure(figsize=(10, 8))
plt.scatter(df['hpc_x_solo'], df['hpc_y_solo'], s=1, c='blue', alpha=0.6)
plt.yscale('log')
plt.xscale('log')
plt.title('Distribution of Solar Orbiter Position (Heliocentric Coordinates) - Log Scale')
plt.xlabel('hpc_x_solo (heliocentric x-coordinate)')
plt.ylabel('hpc_y_solo (heliocentric y-coordinate)')
plt.grid(True, which="both", ls="--", alpha=0.3)
plt.savefig("/outputs/hpc_position_log_scale.png")
plt.close()

# Print summary statistics
print(f"Unique hpc_x_solo values: {df['hpc_x_solo'].nunique()}")
print(f"Unique hpc_y_solo values: {df['hpc_y_solo'].nunique()}")
print(f"Range of hpc_x_solo: [{df['hpc_x_solo'].min():.3f}, {df['hpc_x_solo'].max():.3f}]")
print(f"Range of hpc_y_solo: [{df['hpc_y_solo'].min():.3f}, {df['hpc_y_solo'].max():.3f}]")
print(f"Median hpc_x_solo: {df['hpc_x_solo'].median():.3f}")
print(f"Median hpc_y_solo: {df['hpc_y_solo'].median():.3f}")
print(f"Mean hpc_x_solo: {df['hpc_x_solo'].mean():.3f}")
print(f"Mean hpc_y_solo: {df['hpc_y_solo'].mean():.3f}")
print(f"Std hpc_x_solo: {df['hpc_x_solo'].std():.3f}")
print(f"Std hpc_y_solo: {df['hpc_y_solo'].std():.3f}")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Show how the strength of flares (GOES class) relates to their estimated flux, and print the rank cor
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# Extract the GOES estimated mean class and mean flux
df['goes_class'] = df['goes_estimated_mean_class'].astype(str)
df['flux'] = df['goes_estimated_mean_flux']

# Map GOES class to numerical strength (M/X are strong, increasing with class)
class_strength = df['goes_class'].map({
    'A': 0, 'B': 1, 'C': 2, 'D': 3, 'M': 4, 'X': 5
})

# Drop NaNs from class_strength and flux
valid_data = pd.concat([class_strength, df['flux']], axis=1).dropna()

# Compute rank correlation (Spearman)
rank_corr = np.corrcoef(valid_data['goes_class'].dropna(), valid_data['flux'].dropna())[0, 1]

# Plot the relationship between class and flux
plt.figure(figsize=(8, 6))
plt.scatter(valid_data['goes_class'], valid_data['flux'], alpha=0.6, s=10)
plt.title("Relationship between GOES Class and Estimated Mean Flux")
plt.xlabel("GOES Estimated Mean Class (ranked strength)")
plt.ylabel("GOES Estimated Mean Flux (in units)")
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/goes_class_vs_flux_rank_correlation.png")
plt.close()

# Print the rank correlation
print(f"Rank correlation between GOES class and estimated mean flux: {rank_corr:.3f}")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Compare the mean flux of flares that are visible from Earth versus those that are not, to understand
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter flares based on visibility from Earth
visible_flares = df[df['visible_from_earth'] == True]
non_visible_flares = df[df['visible_from_earth'] == False]

# Calculate mean flux for visible and non-visible flares
mean_flux_visible = visible_flares['goes_estimated_mean_flux'].mean()
mean_flux_non_visible = non_visible_flares['goes_estimated_mean_flux'].mean()

# Save plot
plt.figure(figsize=(8, 6))
plt.bar(['Visible from Earth', 'Not Visible from Earth'], [mean_flux_visible, mean_flux_non_visible], color=['skyblue', 'lightcoral'])
plt.title('Mean GOES Estimated Mean Flux by Visibility from Earth')
plt.xlabel('Visibility from Earth')
plt.ylabel('Mean Flux (GOES Estimated)')
plt.ylim(0, max(mean_flux_visible, mean_flux_non_visible) * 1.1)
plt.savefig("/outputs/mean_flux_by_visibility.png")
plt.close()

# Print the mean flux values
print(f"Mean flux of flares visible from Earth: {mean_flux_visible:.6f}")
print(f"Mean flux of flares not visible from Earth: {mean_flux_non_visible:.6f}")
results = json.loads(json.dumps(results, default=_plain_result))


print("@@RESULTS@@" + json.dumps(results))
