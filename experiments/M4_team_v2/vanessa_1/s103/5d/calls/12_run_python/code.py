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


def rank_correlation(x, y):
    """Spearman rank correlation of two numeric columns; rows with a missing value are left out."""
    both = pd.DataFrame({"x": np.asarray(x, dtype=float), "y": np.asarray(y, dtype=float)}).dropna()
    return float(both["x"].corr(both["y"], method="spearman"))


def report(name, value):
    """Reports a computed value: number, Series or DataFrame. Tables also get their largest and smallest entry."""
    def text(v):
        if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, float, np.number)):
            return str(v)
        return f"{v:,.0f}".replace(",", "") if abs(v) >= 1000 or float(v).is_integer() else f"{v:.4g}"

    if isinstance(value, dict):
        value = pd.Series(value)
    if isinstance(value, pd.DataFrame):
        labels = [c for c in value.columns if not pd.api.types.is_numeric_dtype(value[c]) or value[c].dtype == bool]
        if labels and isinstance(value.index, pd.RangeIndex) and value[labels[0]].is_unique:
            value = value.set_index(labels[0])  # the group names after reset_index()
        value = value.select_dtypes("number")
        if value.shape[1] > 6:
            print(f"{name}: table with {len(value)} rows and {value.shape[1]} columns, too large to report")
            return
        for col in value.columns:
            report(f"{name}, {col}" if value.shape[1] > 1 else name, value[col])
    elif isinstance(value, pd.Series):
        if not pd.api.types.is_numeric_dtype(value) or value.dropna().empty:
            return
        if value.name in DATA.columns and len(value) > 1 and value.index.isin(DATA.index).all() \
                and (DATA.loc[value.index, value.name].to_numpy() == value.to_numpy()).mean() > 0.9:
            return                              # rows of the data as they are, nothing computed
        shown = value if len(value) <= 15 else value.head(0)
        print(f"{name} ({len(value)} entries):" + "".join(f"\n  {text(i)}: {text(v)}" for i, v in shown.items()))
        if len({str(i).lower() for i in value.index} & {"count", "mean", "std", "min", "max", "median", "25%", "50%", "75%"}) >= 2:
            return                              # describe(): its entries are different measures, not groups to compare
        if len(value) > 2 and value.dtype != bool:
            print(f"  largest: {text(value.idxmax())} ({text(value.max())}), smallest: {text(value.idxmin())} ({text(value.min())})")
        if 2 <= len(value) <= 8 and value.min() > 0:
            ratio = value.max() / value.min()
            print(f"  the largest is {ratio:.3g} times the smallest: "
                  + ("hardly any difference" if ratio < 1.05 else "a small difference" if ratio < 1.5 else "a moderate difference" if ratio < 2 else "a large difference"))
    elif isinstance(value, (int, float, np.number, np.bool_)):
        size = abs(value)
        meaning = "" if "corr" not in name.lower() or not size <= 1 else (
            " (no relationship)" if size < 0.1 else " (weak relationship)" if size < 0.3 else
            " (moderate relationship)" if size < 0.6 else " (strong relationship)")
        print(f"{name}: {text(value)}{meaning}")


def _show_new(space, old):
    """Nothing was reported: shows the small tables and numbers this cell has computed."""
    new = [(k, v) for k, v in space.items() if not k.startswith("_") and k not in ("df", "results") and old.get(k) != id(v)]
    tables = [(k, v) for k, v in new if isinstance(v, (pd.Series, pd.DataFrame)) and 1 < len(v) <= 30]
    numbers = [(k, v) for k, v in new if isinstance(v, (int, float, np.number)) and not isinstance(v, bool)]
    for k, v in tables[-3:] + numbers[-6:]:
        report(k.replace("_", " "), v)


DATA = load_data("/data/stix_flarelist.csv", typed=True)
results = {}


# ---- Count the flares per calendar month (by `start_UTC`) and find the busiest month.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the start_UTC column and convert to calendar month
df['start_UTC'] = pd.to_datetime(df['start_UTC'])

# Create a series of months from start_UTC
df['month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flares_per_month = df['month'].value_counts().to_dict()

# Convert to dictionary with YYYY-MM format
flares_per_month_dict = {str(period): count for period, count in flares_per_month.items()}

# Number of unique months
n_months = len(flares_per_month)

# Find the busiest month
busiest_month = max(flares_per_month, key=lambda x: flares_per_month[x])
busiest_month_count = flares_per_month[busiest_month]

# Store results
results["flares_per_month"] = flares_per_month_dict
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Count all flares and the strong flares per calendar year, for every year in the data.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Count flares and strong flares per year
results["flares_per_year"] = {}
results["n_strong"] = 0
results["pct_strong_per_year"] = {}

# Extract year from start_UTC
df["year"] = df["start_UTC"].dt.year

# Count total flares per year
yearly_count = df.groupby("year").size()
results["flares_per_year"] = yearly_count.to_dict()

# Filter strong flares (goes_estimated_mean_class starts with 'M' or 'X')
strong_flares = df[df["goes_estimated_mean_class"].str.startswith("M") | df["goes_estimated_mean_class"].str.startswith("X")]

# Count strong flares overall
results["n_strong"] = len(strong_flares)

# Calculate percentage of strong flares per year
yearly_flares = df.groupby("year").size()
yearly_strong = strong_flares.groupby("year").size()

results["pct_strong_per_year"] = {}
for year in yearly_flares.index:
    total_count = yearly_flares.loc[year]
    strong_count = yearly_strong.loc[year] if year in yearly_strong.index else 0
    if total_count > 0:
        results["pct_strong_per_year"][year] = (strong_count / total_count) * 100
    else:
        results["pct_strong_per_year"][year] = 0.0

# Ensure all years in the data are in the result
years_in_data = sorted(df["year"].unique())
for year in years_in_data:
    if year not in results["pct_strong_per_year"]:
        results["pct_strong_per_year"][year] = 0.0
    if year not in results["flares_per_year"]:
        results["flares_per_year"][year] = 0

# Report the numbers
report("flares_per_year", results["flares_per_year"])
report("n_strong", results["n_strong"])
report("pct_strong_per_year", results["pct_strong_per_year"])
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Decide from results["pct_strong_per_year"] whether the share of strong flares rises from each year t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["strong_share_increasing"] = True
years = list(results["pct_strong_per_year"].keys())
pct_values = [results["pct_strong_per_year"][year] for year in years]

for i in range(1, len(pct_values)):
    if pct_values[i] <= pct_values[i-1]:
        results["strong_share_increasing"] = False
        break
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a line plot of the Series `monthly` (index: month as text, values: number of flares) with a tic
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
monthly = pd.Series(results['flares_per_month'])
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', linewidth=2, markersize=4)
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45, fontsize=10)
plt.grid(True, alpha=0.3)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/flares_per_month_lineplot.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a bar plot of the Series `share` (index: year as text, values: percent of strong flares) for al
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
share = pd.Series(results['pct_strong_per_year'])
plt.bar(share.index, share.values, color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title('Share of Strong Flares by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 10)
plt.grid(axis='y', alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the distribution of flare strength (by GOES class) relates to the 4-10 keV X-ray count rate
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: strong flares (starts with M or X) and all others
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Extract the 4-10 keV count rate for each group
strong_counts = strong_flares['4-10 keV']
other_counts = other_flares['4-10 keV']

# Compute median count rate for each group
medians = pd.Series({
    'strong': strong_counts.median(),
    'other': other_counts.median()
})

# Create a DataFrame with group names and median values
median_series = pd.Series(medians, name='median_4_10_keV')

# Create a box plot for the two groups
plt.figure(figsize=(10, 6))
plt.boxplot([strong_counts, other_counts], labels=['Strong Flares', 'Other Flares'], patch_artist=True)
plt.title('Distribution of 4-10 keV Count Rate by Flare Strength Group')
plt.xlabel('Flare Strength Group')
plt.ylabel('4-10 keV X-ray Count Rate')
plt.grid(True, axis='y', alpha=0.3)

# Save the plot
plt.savefig("/outputs/flare_strength_vs_4_10_keV.png")
plt.close()

# Report the median values
report("median_4_10_keV_by_group", median_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the distribution of flare positions in arcseconds (hpc_x_solo) at different distances of Solar 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Create scatter plot of hpc_x_solo vs solo_position_AU_distance
plt.figure(figsize=(10, 6))

# Use qcut to divide solo_position_AU_distance into 4 equal groups
groups = pd.qcut(df['solo_position_AU_distance'], q=4, labels=False)

# Compute median of hpc_x_solo in each group
median_x_by_group = df.groupby(groups)['hpc_x_solo'].median()

# Plot scatter with logarithmic y-axis (for hpc_x_solo)
plt.scatter(df['solo_position_AU_distance'], df['hpc_x_solo'], s=1, alpha=0.6, label='Flare positions')

# Logarithmic y-axis for hpc_x_solo (it spans several orders of magnitude)
plt.yscale('log')

# Title and labels
plt.title('Distribution of Flare Positions (hpc_x_solo) by Solar Orbiter Distance (AU)')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('Flare Position (arcseconds)')

# Add median values as labels for each quartile group
for i, (group, median_val) in enumerate(median_x_by_group.items()):
    plt.axhline(y=median_val, color='r', linestyle='--', alpha=0.5, linewidth=1)
    plt.text(0.05, 0.95 - 0.05 * i, f'Group {i+1} median: {median_val:.2f}', 
             transform=plt.gca().transAxes, fontsize=8, verticalalignment='center', 
             bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.7))

# Save the plot
plt.savefig("/outputs/flare_position_distribution_by_distance.png")

# Report the rank correlation between the two columns
rank_corr = rank_correlation(df['solo_position_AU_distance'], df['hpc_x_solo'])
report("rank_correlation_hpc_x_solo_distance", rank_corr)

# Report the median of hpc_x_solo in four groups
report("median_hpc_x_solo_by_distance_group", median_x_by_group)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of flare strength (GOES class) across different distances of the Solar Orbi
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the column for distance and flux
distance_col = 'solo_position_AU_distance'
flux_col = 'goes_estimated_mean_flux'

# Create a scatter plot with logarithmic y-axis (flux)
plt.figure(figsize=(10, 6))
scatter = plt.scatter(df[distance_col], df[flux_col], s=1, alpha=0.6)

# Set logarithmic y-axis to handle the wide range of flux values
plt.yscale('log')

# Labels and title
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES-Equivalent Mean Flux (log scale)')
plt.title('Distribution of Flare Flux by Solar Orbiter Distance from Sun')

# Add median flux values in four equally sized groups of distance
# Group distance into quartiles
distance_quartiles = pd.qcut(df[distance_col], q=4, duplicates='drop')
median_flux_by_quartile = df.groupby(distance_quartiles)[flux_col].median()

# Report the median flux values in each quartile group
report("median_flux_by_distance_quartile", median_flux_by_quartile)

# Compute rank correlation between distance and flux
rank_corr = rank_correlation(df[distance_col], df[flux_col])
report("rank_correlation_distance_flux", rank_corr)

# Save the plot
plt.savefig("/outputs/flare_flux_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median GOES estimated flux for 'strong' flares (M/X class) grouped by heliographic longi
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import matplotlib.pyplot as plt

# Filter strong flares: goes_estimated_mean_class starts with 'M' or 'X'
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Group by heliographic longitude (hgs_lon), only if not missing
strong_median_flux_by_lon = strong_flares.groupby('hgs_lon')['goes_estimated_mean_flux'].median()

# All other flares (not strong)
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Median flux for all other flares (grouped by hgs_lon)
other_median_flux_by_lon = other_flares.groupby('hgs_lon')['goes_estimated_mean_flux'].median()

# Combine both groups into a DataFrame with group names as index
median_flux_by_group = pd.DataFrame({
    'strong': strong_median_flux_by_lon,
    'other': other_median_flux_by_lon
})

# Count number of flares in each group
n_strong = strong_flares.shape[0]
n_other = other_flares.shape[0]

# Create a Series with group names as index and values as median flux
median_flux_series = pd.Series({
    'strong': strong_median_flux_by_lon.median() if not strong_median_flux_by_lon.empty else None,
    'other': other_median_flux_by_lon.median() if not other_median_flux_by_lon.empty else None
})

# Report the number of flares and median flux per group
report("median_flux_per_group", median_flux_series)

# Plot: boxplot of median flux by group (only two groups: strong and other)
plt.figure(figsize=(10, 6))
ax = plt.boxplot([
    strong_flares['goes_estimated_mean_flux'].dropna(),
    other_flares['goes_estimated_mean_flux'].dropna()
], labels=['Strong Flares (M/X)', 'Other Flares'], patch_artist=True)

plt.title('Distribution of Median GOES Estimated Flux by Flare Type')
plt.ylabel('GOES Estimated Flux (W/m²/ster)')
plt.xlabel('Flare Type')
plt.grid(True, axis='y', linestyle='--', alpha=0.7)

# Save plot
plt.savefig("/outputs/median_flux_by_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- For each solar orbital distance quartile, compute the median 4-10 keV intensity of strong flares (M/
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Define quartiles of solo_position_AU_distance
df['solo_position_AU_distance_quartile'] = pd.qcut(df['solo_position_AU_distance'], q=4, labels=False, duplicates='drop')

# Filter strong flares: goes_estimated_mean_class starts with 'M' or 'X'
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by quartile and is_strong
grouped = df.groupby(['solo_position_AU_distance_quartile', 'is_strong'])

# Compute median 4-10 keV intensity for strong flares and all other flares in each quartile
median_4_10_kev = grouped[['4-10 keV']].median().reset_index()

# Rename columns and pivot to have one row per quartile and group
median_4_10_kev = median_4_10_kev.pivot_table(index='solo_position_AU_distance_quartile', columns='is_strong', values='4-10 keV', aggfunc='median')

# Add flare count per group
count_per_group = grouped.size.to_frame(name='count').reset_index()
count_per_group = count_per_group.pivot_table(index='solo_position_AU_distance_quartile', columns='is_strong', values='count', aggfunc='sum')

# Combine counts and medians into a single Series with group names as index
group_names = ['all_flares', 'strong_flares']
data_series = pd.DataFrame({
    'count': count_per_group['count'],
    'median_4_10_kev': median_4_10_kev.iloc[:, 0] if len(median_4_10_kev.columns) > 0 else pd.Series([0]*4),
    'median_4_10_kev_strong': median_4_10_kev.iloc[:, 1] if len(median_4_10_kev.columns) > 1 else pd.Series([0]*4)
})

# Create a DataFrame with group names as index
result_df = pd.DataFrame({
    'group': group_names,
    'count': [count_per_group.loc[0, 'all_flares'], count_per_group.loc[1, 'all_flares']],
    'median_4_10_kev': [median_4_10_kev.loc[0, 0], median_4_10_kev.loc[1, 0]],
    'median_4_10_kev_strong': [median_4_10_kev.loc[0, 1], median_4_10_kev.loc[1, 1]]
})

# Report the numbers
report("median_4_10_kev_by_quartile_and_group", result_df)

# Plot: one bar per group (strong and all) with quartile bins as x-axis
quartile_labels = ['Q1', 'Q2', 'Q3', 'Q4']
x = np.arange(len(quartile_labels))

# Prepare data for plotting
all_flares_medians = median_4_10_kev.iloc[:, 0]
strong_flares_medians = median_4_10_kev.iloc[:, 1]

# Create the plot
plt.figure(figsize=(10, 6))
bar_width = 0.35
plt.bar(x - bar_width/2, all_flares_medians, width=bar_width, label='All Flares', edgecolor='black')
plt.bar(x + bar_width/2, strong_flares_medians, width=bar_width, label='Strong Flares', edgecolor='black')

plt.xlabel('Solar Orbital Distance Quartile')
plt.ylabel('Median 4-10 keV Intensity')
plt.title('Median 4-10 keV Intensity by Solar Orbital Distance Quartile')
plt.xticks(x, quartile_labels)
plt.legend()
plt.grid(axis='y', alpha=0.3)
plt.savefig("/outputs/median_4_10_kev_by_quartile.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
