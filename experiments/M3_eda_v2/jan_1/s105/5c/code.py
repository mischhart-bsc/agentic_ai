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
# Extract unique months from start_UTC and count them
unique_months = df['start_UTC'].dt.to_period('M').unique()
n_months = len(unique_months)

# Store in results
results["n_months"] = n_months

# Print the number of months
print(n_months)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Count the total number of flares per month and identify the busiest month by flare count
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the month from peak_UTC and group by month
df['month'] = df['peak_UTC'].dt.to_period('M')

# Count flares per month
monthly_flares = df['month'].value_counts().to_dict()

# Find the busiest month
busiest_month_str = max(monthly_flares, key=monthly_flares.get)
busiest_month_count = monthly_flares[busiest_month_str]

# Group by year to get flares per year
flares_per_year = {}
for _, row in df.iterrows():
    year = row['peak_UTC'].year
    flares_per_year[year] = flares_per_year.get(year, 0) + 1

# Store results
results["busiest_month"] = busiest_month_str.strftime("%Y-%m")
results["busiest_month_count"] = busiest_month_count
results["flares_per_year"] = flares_per_year
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Count the total number of strong flares (where goes_estimated_mean_class starts with 'M' or 'X') and
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Count total number of strong flares and compute percentage per year
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
n_strong = len(strong_flares)

# Compute percentage of strong flares per year
years = ["2021", "2022", "2023", "2024", "2025", "2026"]
pct_strong_per_year = {}
for year in years:
    year_flares = df[df['start_UTC'].dt.year == int(year)]
    total_year_flares = len(year_flares)
    if total_year_flares > 0:
        strong_in_year = year_flares[year_flares['goes_estimated_mean_class'].str.startswith('M') | year_flares['goes_estimated_mean_class'].str.startswith('X')]
        pct = (len(strong_in_year) / total_year_flares) * 100
        pct_strong_per_year[year] = round(pct, 1)
    else:
        pct_strong_per_year[year] = 0.0

# Store result in results
results["n_strong"] = n_strong
results["pct_strong_per_year"] = pct_strong_per_year
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Determine whether the yearly percentage of strong flares increases from 2022 to 2025 by comparing co
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Check if the yearly percentage of strong flares increases from 2022 to 2025
strong_share_increasing = False
pct_strong_per_year = results["pct_strong_per_year"]
years = ["2022", "2023", "2024", "2025"]

# Compare consecutive years: 2022->2023, 2023->2024, 2024->2025
for i in range(len(years) - 1):
    current_year = years[i]
    next_year = years[i + 1]
    if pct_strong_per_year[current_year] >= pct_strong_per_year[next_year]:
        strong_share_increasing = False
        break
    elif pct_strong_per_year[current_year] < pct_strong_per_year[next_year]:
        strong_share_increasing = True

# Set strong_share_increasing to True only if it increases in all consecutive years
for i in range(len(years) - 1):
    current_year = years[i]
    next_year = years[i + 1]
    if pct_strong_per_year[current_year] >= pct_strong_per_year[next_year]:
        strong_share_increasing = False
        break
    else:
        strong_share_increasing = True

results["strong_share_increasing"] = strong_share_increasing
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Create a plot showing the total number of flares per month over the period from February 2021 to Feb
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Create a plot of total number of flares per month from Feb 2021 to Feb 2026
df['start_UTC'].dt.to_period('M').value_counts().sort_index().plot(kind='line', marker='o', figsize=(14, 7))

plt.title('Total Number of Solar Flares per Month (Feb 2021 - Feb 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.grid(True)
plt.tight_layout()

plt.savefig("/outputs/monthly_flares_trend.png")

# Print the numbers needed for understanding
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
plt.plot(years, shares, marker='o', linestyle='-', color='blue')
plt.title('Share of Strong Flares (M/X) per Year from 2022 to 2025')
plt.xlabel('Year')
plt.ylabel('Share of Strong Flares (%)')
plt.grid(True)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/share_strong_flares_2022_2025.png")

# Print the numbers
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
# Print missing values per column that have missing values
missing_per_column = df.isnull().sum()
missing_columns = missing_per_column[missing_per_column > 0]
for col in missing_columns.index:
    print(f"{col}: {missing_columns[col]}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Show the distribution of the 4-10 keV energy flux across all flares, highlighting the range and freq
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract the 4-10 keV energy flux column
flux_4_10 = df['4-10 keV']

# Create a logarithmic histogram to reveal the skew in flare intensities
plt.figure(figsize=(10, 6))
plt.hist(flux_4_10, bins=50, log=True, edgecolor='black', alpha=0.7)
plt.title('Distribution of 4-10 keV Energy Flux (Log Scale)')
plt.xlabel('4-10 keV Energy Flux (intensity)')
plt.ylabel('Log(Frequency)')
plt.grid(True, alpha=0.3)

# Save the plot
plt.savefig("/outputs/4_10_keV_flux_distribution_log.png")

# Print key computed statistics
min_flux = flux_4_10.min()
max_flux = flux_4_10.max()
mean_flux = flux_4_10.mean()
median_flux = flux_4_10.median()
std_flux = flux_4_10.std()

print(f"4-10 keV flux range: {min_flux:.0f} to {max_flux:.0f}")
print(f"Mean 4-10 keV flux: {mean_flux:.2e}")
print(f"Median 4-10 keV flux: {median_flux:.2e}")
print(f"Standard deviation: {std_flux:.2e}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Show how two important numeric columns relate to each other and print their rank correlation.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute the rank correlation between the 4-10 keV flux and the 10-15 keV flux
correlation = df['4-10 keV'].corr(df['10-15 keV'], method='spearman')

# Save plot of the relationship between 4-10 keV and 10-15 keV flux
plt.scatter(df['4-10 keV'], df['10-15 keV'], alpha=0.5)
plt.title("Rank correlation between 4-10 keV and 10-15 keV fluxes")
plt.xlabel("4-10 keV flux")
plt.ylabel("10-15 keV flux")
plt.savefig("/outputs/flux_relationship.png")
plt.close()

# Print the rank correlation coefficient
print(f"Rank correlation between 4-10 keV and 10-15 keV fluxes: {correlation:.3f}")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


# ---- Compare the distribution of strong flares (M/X class) based on whether they were visible from Earth,
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter strong flares (M or X class) and group by visibility and year
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
visible_strong = strong_flares[strong_flares['visible_from_earth'] == True]
not_visible_strong = strong_flares[strong_flares['visible_from_earth'] == False]

# Extract year from start_UTC for each flare
strong_flares['year'] = strong_flares['start_UTC'].dt.year

# Group by year and visibility
visibility_by_year = strong_flares.groupby(['year', 'visible_from_earth']).size().unstack(fill_value=0)

# Plot distribution of strong flares by visibility over years
visibility_by_year.plot(kind='bar', figsize=(12, 6), alpha=0.8)
plt.title("Distribution of Strong Flares (M/X Class) by Visibility from Earth Over Years")
plt.xlabel("Year")
plt.ylabel("Number of Strong Flares")
plt.xticks(ticks=visibility_by_year.index, rotation=45)
plt.tight_layout()
plt.savefig("/outputs/strong_flares_visibility_by_year.png")

# Print computed numbers: count of strong flares visible and not visible by year
yearly_visible = visibility_by_year[True].round()
yearly_not_visible = visibility_by_year[False].round()

print("2021: visible=", yearly_visible[2021], ", not visible=", yearly_not_visible[2021])
print("2022: visible=", yearly_visible[2022], ", not visible=", yearly_not_visible[2022])
print("2023: visible=", yearly_visible[2023], ", not visible=", yearly_not_visible[2023])
print("2024: visible=", yearly_visible[2024], ", not visible=", yearly_not_visible[2024])
print("2025: visible=", yearly_visible[2025], ", not visible=", yearly_not_visible[2025])
print("2026: visible=", yearly_visible[2026], ", not visible=", yearly_not_visible[2026])
results = json.loads(json.dumps(results, default=_plain_result), object_hook=Years)
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
