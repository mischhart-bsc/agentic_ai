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
monthly_counts = df['start_UTC'].dt.to_period('M').value_counts().sort_index()
monthly_counts.plot(kind='line', marker='o', figsize=(12, 6))

plt.title('Monthly Number of Solar Flares from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)

plt.savefig("/outputs/flare_count_by_month.png")
plt.close()

# Print the monthly flare counts (only the months with data, in order)
months = monthly_counts.index.tolist()
for month in months:
    print(f"{month}: {monthly_counts[month]}")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Create a plot showing the share of strong flares (M or X) across each year from 2022 to 2025
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract years and strong flare shares from results
years = list(range(2022, 2026))
pct_strong_per_year = results["pct_strong_per_year"]

# Create plot for share of strong flares by year
plt.figure(figsize=(10, 6))
plt.plot(years, [pct_strong_per_year[str(y)] for y in years], marker='o', linewidth=2, markersize=6)
plt.title('Share of Strong Flares (M or X) by Year (2022–2025)')
plt.xlabel('Year')
plt.ylabel('Share of Strong Flares (%)')
plt.grid(True, alpha=0.3)
plt.xticks(years)
plt.tight_layout()

# Save plot
plt.savefig("/outputs/share_strong_flares_by_year.png")

# Print the computed variables only
print(f"2022: {pct_strong_per_year['2022']:.2f}%")
print(f"2023: {pct_strong_per_year['2023']:.2f}%")
print(f"2024: {pct_strong_per_year['2024']:.2f}%")
print(f"2025: {pct_strong_per_year['2025']:.2f}%")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Show how many values are missing per column, focusing only on columns with missing values to assess 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Count missing values for the column 'goes_estimated_mean_class'
missing_count = df['goes_estimated_mean_class'].isna().sum()

# Print the number of missing values
print(missing_count)

# Save a simple plot showing the count of missing values
plt.figure(figsize=(6, 4))
plt.bar(['goes_estimated_mean_class'], [missing_count], color='skyblue')
plt.title('Missing Values in goes_estimated_mean_class')
plt.ylabel('Count of Missing Values')
plt.savefig("/outputs/missing_values_goes_estimated_mean_class.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Show the distribution of the solar orbiter's position in the heliographic coordinate system (X and Y
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract heliographic coordinates for Solar Orbiter
x_coords = df['hpc_x_solo']
y_coords = df['hpc_y_solo']

# Create scatter plot of the distribution
plt.figure(figsize=(10, 8))
plt.scatter(x_coords, y_coords, alpha=0.6, s=1, c='blue')
plt.title('Distribution of Solar Orbiter\'s Position in Heliographic Coordinates (X, Y)')
plt.xlabel('Heliographic X (in solar radii)')
plt.ylabel('Heliographic Y (in solar radii)')
plt.grid(True, alpha=0.3)
plt.xlim(-5000, 5000)
plt.ylim(-5000, 5000)
plt.savefig("/outputs/hpc_position_distribution.png")
plt.close()

# Print summary statistics
print(f"Mean X: {x_coords.mean():.2f}")
print(f"Mean Y: {y_coords.mean():.2f}")
print(f"Std X: {x_coords.std():.2f}")
print(f"Std Y: {y_coords.std():.2f}")
print(f"Min X: {x_coords.min():.2f}")
print(f"Min Y: {y_coords.min():.2f}")
print(f"Max X: {x_coords.max():.2f}")
print(f"Max Y: {y_coords.max():.2f}")
print(f"Total flares: {len(x_coords)}")
print(f"X range: {x_coords.min():.2f} to {x_coords.max():.2f}")
print(f"Y range: {y_coords.min():.2f} to {y_coords.max():.2f}")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Show the relationship between the estimated GOES class and flux of flares to understand how flare in
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter only strong flares (GOES class starts with M or X)
df_strong = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Group by GOES class and compute mean flux
flux_by_class = df_strong.groupby('goes_estimated_mean_class')['goes_estimated_mean_flux'].mean()

# Plot the relationship between GOES class and mean flux
plt.figure(figsize=(10, 6))
flux_by_class.plot(kind='bar', title='Mean Flux by GOES Class (Strong Flares Only)')
plt.xlabel('GOES Class')
plt.ylabel('Mean Flux (in W/m²)')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("/outputs/flux_by_class_strong.png")

# Print computed mean flux values for each strong class (only non-zero and distinct)
print("Mean flux (W/m²) for strong flares by GOES class:")
for class_name in flux_by_class.index:
    print(f"{class_name}: {flux_by_class[class_name]:.6f}")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Compare the share of strong flares (M or X class) when observed from Earth versus when not visible, 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter strong flares (M or X class) and separate by visibility
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
visible_strong = strong_flares[strong_flares['visible_from_earth'] == True]
not_visible_strong = strong_flares[strong_flares['visible_from_earth'] == False]

# Compute shares
share_visible = len(visible_strong) / len(strong_flares) if len(strong_flares) > 0 else 0
share_not_visible = len(not_visible_strong) / len(strong_flares) if len(strong_flares) > 0 else 0

# Plot share of strong flares by visibility
plt.figure(figsize=(8, 5))
plt.bar(['Visible from Earth', 'Not Visible from Earth'], [share_visible, share_not_visible], color=['skyblue', 'lightcoral'])
plt.title('Share of Strong Flares (M or X) by Visibility from Earth')
plt.ylabel('Share of Strong Flares')
plt.xlabel('Visibility from Earth')
plt.ylim(0, 1.0)
plt.savefig("/outputs/share_strong_flares_visibility.png")
plt.close()

# Print the computed shares (rounded to 2 decimal places)
print(f"Share of strong flares visible from Earth: {round(share_visible, 2)}")
print(f"Share of strong flares not visible from Earth: {round(share_not_visible, 2)}")
results = json.loads(json.dumps(results, default=_plain_result))


print("@@RESULTS@@" + json.dumps(results))
