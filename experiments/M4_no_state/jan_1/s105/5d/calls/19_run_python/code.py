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
# Extract the start_UTC column and extract the month from it
df['start_UTC_month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flares_per_month = df['start_UTC_month'].value_counts().to_dict()

# Convert to dictionary with YYYY-MM keys
flares_per_month = dict(flares_per_month)

# Number of unique months
n_months = len(flares_per_month)

# Find the busiest month
busiest_month = max(flares_per_month, key=flares_per_month.get)
busiest_month_count = flares_per_month[busiest_month]

# Store in results
results["flares_per_month"] = flares_per_month
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count

# Report the values
report("flares_per_month", flares_per_month)
report("n_months", n_months)
report("busiest_month", busiest_month)
report("busiest_month_count", busiest_month_count)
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

# Extract year from start_UTC and group by year
df_yearly = df.groupby(df['start_UTC'].dt.year)

for year in df_yearly.groups.keys():
    year_data = df_yearly.get_group(year)
    total_flares = len(year_data)
    results["flares_per_year"][year] = total_flares
    
    # Filter strong flares (goes_estimated_mean_class starts with 'M' or 'X')
    strong_flares = year_data[year_data['goes_estimated_mean_class'].str.startswith('M') | year_data['goes_estimated_mean_class'].str.startswith('X')]
    strong_count = len(strong_flares)
    results["n_strong"] += strong_count
    results["pct_strong_per_year"][year] = (strong_count / total_flares) * 100 if total_flares > 0 else 0

# Report the computed values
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
pct_values = list(results["pct_strong_per_year"].values())

for i in range(1, len(pct_values)):
    if pct_values[i] <= pct_values[i - 1]:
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
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue')
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45, fontsize=10)
plt.tight_layout()
plt.savefig("/outputs/monthly_flares_trend.png")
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
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the distribution of flare strength (by GOES class) correlates with the 4-10 keV X-ray count
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define the two groups: strong flares (M or X) and all others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Select only numeric column '4-10 keV' and group by is_strong
xray_counts = df[['4-10 keV', 'is_strong']]

# Aggregate: count of flares and median of 4-10 keV per group
grouped_data = xray_counts.groupby('is_strong').agg({
    '4-10 keV': ['count', 'median']
}).round(2)

# Rename columns properly without nesting
grouped_data.columns = ['count', 'median_4_10_kev']
grouped_data = grouped_data.rename(index={True: 'Strong flares', False: 'Non-strong flares'})

# Prepare the Series with group names as index: count and median
result_series = grouped_data[['count', 'median_4_10_kev']].T
result_series.index.name = 'Group'

# Create the plot
plt.figure(figsize=(10, 6))
bar_width = 0.35
indices = [0, 1]
groups = ['Strong flares', 'Non-strong flares']
values_count = grouped_data['count'].values
values_median = grouped_data['median_4_10_kev'].values

bars = plt.bar(indices, values_count, bar_width, label='Number of flares', color=['red', 'blue'])
plt.title('Distribution of Flare Strength by Number of Flares and Median 4-10 keV Counts')
plt.xlabel('Flare Strength Group')
plt.ylabel('Number of Flares')
plt.xticks(indices, groups)
plt.ylim(0, max(values_count) * 1.1)

# Add median values as text on the bars
for i, (group, value) in enumerate(zip(groups, values_count)):
    plt.text(i, value + 10, f'{value}', ha='center', va='bottom', fontsize=12)

# Add median values in the plot as text next to the bars
for i, (group, median_val) in enumerate(zip(groups, values_median)):
    plt.text(i, values_count[i] + 10, f'Median: {median_val:.2f}', ha='center', va='bottom', fontsize=10, color='black', style='italic')

# Save plot
plt.savefig("/outputs/flare_strength_distribution.png")
plt.close()

# Report the computed numbers
report("flare_count_and_median_4_10_kev", result_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Map the flare locations on the Sun as seen from Solar Orbiter, showing spatial concentration pattern
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute histogram statistics for the distribution of flare positions in x and y
x_pos = df['hpc_x_solo'].dropna()
y_pos = df['hpc_y_solo'].dropna()

# Compute summary statistics for x and y positions
stats_x = {
    "count": len(x_pos),
    "min": x_pos.min(),
    "q1": x_pos.quantile(0.25),
    "median": x_pos.median(),
    "q3": x_pos.quantile(0.75),
    "max": x_pos.max()
}

stats_y = {
    "count": len(y_pos),
    "min": y_pos.min(),
    "q1": y_pos.quantile(0.25),
    "median": y_pos.median(),
    "q3": y_pos.quantile(0.75),
    "max": y_pos.max()
}

# Create a DataFrame with the required statistics
spatial_stats_df = pd.DataFrame({
    "x_position": [stats_x["min"], stats_x["q1"], stats_x["median"], stats_x["q3"], stats_x["max"]],
    "y_position": [stats_y["min"], stats_y["q1"], stats_y["median"], stats_y["q3"], stats_y["max"]],
    "label": ["min", "q1", "median", "q3", "max"]
})

# Report the computed statistics
report("spatial_distribution_stats", spatial_stats_df)

# Plot a histogram of the x and y positions using logarithmic scale if needed
# We will create a 1D histogram for both x and y positions, with log scale if data spans several powers of ten
x_hist, x_bins = np.histogram(x_pos, bins=50)
y_hist, y_bins = np.histogram(y_pos, bins=50)

# Determine if log scale is needed
x_log = np.log10(x_hist) if x_hist.max() > 1000 else x_hist
y_log = np.log10(y_hist) if y_hist.max() > 1000 else y_hist

# Create the plot with a histogram of the x and y positions
plt.figure(figsize=(12, 6))

# Histogram for x position
plt.subplot(1, 2, 1)
plt.hist(x_pos, bins=50, edgecolor='black', alpha=0.7)
plt.yscale('log')
plt.title('Distribution of HPC X (arcseconds) - Log Scale')
plt.xlabel('HPC X (arcseconds from disk center)')
plt.ylabel('Count (log scale)')

# Histogram for y position
plt.subplot(1, 2, 2)
plt.hist(y_pos, bins=50, edgecolor='black', alpha=0.7)
plt.yscale('log')
plt.title('Distribution of HPC Y (arcseconds) - Log Scale')
plt.xlabel('HPC Y (arcseconds from disk center)')
plt.ylabel('Count (log scale)')

# Adjust layout
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/spatial_distribution_histogram.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the distance of Solar Orbiter from the Sun affects the estimated strength of flares, to 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Extract the columns we need
df['solo_position_AU_distance'] = df['solo_position_AU_distance'].astype(float)
df['goes_estimated_mean_flux'] = df['goes_estimated_mean_flux'].astype(float)

# Create scatter plot with log scale on the y-axis (goes_estimated_mean_flux)
plt.figure(figsize=(10, 6))
plt.scatter(df['solo_position_AU_distance'], df['goes_estimated_mean_flux'], s=5, alpha=0.6)

# Log scale for goes_estimated_mean_flux
plt.yscale('log')

# Labels and title
plt.title('Solar Orbiter Distance from Sun vs. GOES-Estimated Mean Flux')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES-Estimated Mean Flux (log scale)')

# Add median of goes_estimated_mean_flux in four quartiles of solo_position_AU_distance
quartiles = pd.qcut(df['solo_position_AU_distance'], q=4, duplicates='drop')
median_flux_by_quartile = df.groupby(quartiles)['goes_estimated_mean_flux'].median()

# Report the quartile medians
report("median_flux_by_quartile_of_distance", median_flux_by_quartile)

# Report rank correlation between distance and flux
rank_correlation(df['solo_position_AU_distance'], df['goes_estimated_mean_flux'])

# Save plot
plt.savefig("/outputs/scatter_distance_flux.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV X-ray count for strong flares (M/X class) grouped by heliographic latitu
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter strong flares: goes_estimated_mean_class starts with 'M' or 'X'
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Group by heliographic latitude for strong flares and compute median 4-10 keV and count
strong_by_lat = strong_flares.groupby('hgs_lat').agg(
    n_flares=('hgs_lat', 'count'),
    median_4to10_kev=('4-10 keV', 'median')
).reset_index()

# All other flares (not strong)
other_flares = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Group by heliographic latitude for other flares and compute median 4-10 keV and count
other_by_lat = other_flares.groupby('hgs_lat').agg(
    n_flares=('hgs_lat', 'count'),
    median_4to10_kev=('4-10 keV', 'median')
).reset_index()

# Combine both groups into a single DataFrame with group names as index
combined = pd.concat([
    strong_by_lat.assign(group='strong'),
    other_by_lat.assign(group='other')
], axis=0)

# Ensure consistent ordering of latitudes
combined = combined.sort_values('hgs_lat').reset_index(drop=True)

# Prepare data for plotting: only valid (non-missing) latitudes
valid_indices = combined['hgs_lat'].notna()
valid_combined = combined[valid_indices].copy()

# Extract values for plotting
x = valid_combined['hgs_lat'].values
n_flares_values = valid_combined['n_flares'].values
median_values = valid_combined['median_4to10_kev'].values

# Create the plot with two bars per latitude: one for strong, one for other
plt.figure(figsize=(12, 6))
bar_width = 0.4
x_pos = valid_combined['hgs_lat'].values

# Plot bars for number of flares and median counts
bar1 = plt.bar(x_pos - bar_width/2, n_flares_values, bar_width, label='Number of Flares', color='skyblue', alpha=0.8)
bar2 = plt.bar(x_pos + bar_width/2, median_values, bar_width, label='Median 4-10 keV Count', color='lightcoral', alpha=0.8)

plt.title('Number of Flares and Median 4-10 keV X-ray Count by Heliographic Latitude')
plt.xlabel('Heliographic Latitude (degrees)')
plt.ylabel('Value')
plt.ylim(0, max(n_flares_values.max(), median_values.max()) * 1.1)
plt.grid(axis='y', alpha=0.3)
plt.legend()
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/median_4to10_kev_by_latitude_with_counts.png")
plt.close()

# Report the numbers: series with group names as index
report("median_4to10_kev_by_lat", combined[['group', 'hgs_lat', 'n_flares', 'median_4to10_kev']])
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the median GOES-equivalent flux of strong flares between events with and without the protect
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import matplotlib.pyplot as plt

# Define the groups: attenuator state and solo distance bins
attenuator_groups = df['att_in'].astype(bool).map({True: 'attenuator_in', False: 'attenuator_out'})
distance_groups = pd.cut(df['solo_position_AU_distance'], bins=[0.29, 0.5, 0.75, 1.0, 1.015], labels=['0.29-0.5', '0.5-0.75', '0.75-1.0', '1.0-1.015'])

# Filter strong flares: those with goes_estimated_mean_class starting with 'M' or 'X'
df_strong = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# If no strong flares, return empty result
if df_strong.empty:
    report("median_flux_by_group", pd.DataFrame())
    plt.savefig("/outputs/median_flux_by_group.png")
    return

# Create a multi-index group by (attenuator, distance)
grouped = df_strong.groupby([attenuator_groups, distance_groups])

# Compute median flux and count per group
median_flux = grouped['goes_estimated_mean_flux'].median()
counts = grouped.size()

# Build result Series: one per group, with group name as index
result_series = pd.concat([
    pd.Series(counts, name="count"),
    pd.Series(median_flux, name="median_flux")
], axis=1)

# Reset index to have group names as index
result_series.index.name = "group"
result_series = result_series.reset_index()

# Ensure the group names are in a consistent order
result_series['group'] = result_series['group'].astype(str)

# Report the result
report("median_flux_by_group", result_series)

# Plot
plt.figure(figsize=(12, 8))
bar_width = 0.25
x_pos = range(len(result_series))
plt.bar(x_pos, result_series['count'], width=bar_width, label='count', edgecolor='black')
plt.bar([p + bar_width for p in x_pos], result_series['median_flux'], width=bar_width, label='median flux', edgecolor='black', color='orange')
plt.xlabel('Group (Attenuator & Distance)')
plt.ylabel('Value')
plt.title('Median GOES-equivalent flux of strong flares by attenuator and distance group')
plt.xticks([p + bar_width/2 for p in x_pos], result_series['group'], rotation=45)
plt.legend()
plt.tight_layout()
plt.savefig("/outputs/median_flux_by_group.png")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
