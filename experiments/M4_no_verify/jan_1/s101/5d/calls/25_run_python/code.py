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
df['start_UTC_month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flare_counts = df['start_UTC_month'].value_counts().to_dict()

# Create the result dictionary
results["flares_per_month"] = flare_counts
results["n_months"] = len(flare_counts)
results["busiest_month"] = max(flare_counts, key=flare_counts.get)
results["busiest_month_count"] = flare_counts[results["busiest_month"]]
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

# Count total flares per year
for year in df_yearly.groups.keys():
    year_data = df[df['start_UTC'].dt.year == year]
    total_flares = len(year_data)
    results["flares_per_year"][year] = total_flares
    
    # Count strong flares (GOES class starts with M or X)
    strong_flares = year_data[year_data['goes_estimated_mean_class'].str.startswith('M') | year_data['goes_estimated_mean_class'].str.startswith('X')]
    strong_count = len(strong_flares)
    results["n_strong"] += strong_count
    results["pct_strong_per_year"][year] = (strong_count / total_flares) * 100 if total_flares > 0 else 0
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
s = pd.Series(results['flares_per_month'])
plt.figure(figsize=(10, 4))
plt.plot(range(len(s)), s.values)
plt.xticks(range(0, len(s), 6), s.index[::6], rotation=45)
plt.title('Flares per month')
plt.xlabel('Month')
plt.ylabel('Number of flares')
plt.tight_layout()
plt.savefig('/outputs/fallback_month.png')
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a bar plot of the Series `share` (index: year as text, values: percent of strong flares) for al
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
s = pd.Series(results['pct_strong_per_year'])
plt.figure(figsize=(8, 4))
plt.bar(s.index, s.values)
plt.title('Share of strong flares per year')
plt.xlabel('Year')
plt.ylabel('Percent of all flares')
plt.tight_layout()
plt.savefig('/outputs/fallback_year.png')
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of flare strength (GOES class) and its relationship to the 4-10 keV X-ray c
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the columns to use
flux_col = 'goes_estimated_mean_flux'
counts_col = '4-10 keV'

# Create a scatter plot of goes_estimated_mean_flux vs 4-10 keV counts
plt.figure(figsize=(10, 6))
plt.scatter(df[flux_col], df[counts_col], s=1, alpha=0.6)

# Set logarithmic scale for the y-axis (4-10 keV counts span several orders of magnitude)
plt.yscale('log')

# Labels and title
plt.title('Distribution of Flare Strength vs 4-10 keV X-ray Counts')
plt.xlabel('GOES-estimated Mean Flux (in W/m²/steradian)')
plt.ylabel('4-10 keV X-ray Counts (per second)')

# Add median of counts in four equally sized groups of flux
flux_groups = pd.qcut(df[flux_col], q=4, duplicates='drop', labels=False)
median_counts_by_group = df.groupby(flux_groups)[counts_col].median()

# Report the median values and the correlation
report("median_counts_by_flux_quartiles", median_counts_by_group)
report("rank_correlation", rank_correlation(df[flux_col], df[counts_col]))

# Save the plot
plt.savefig("/outputs/flare_strength_vs_counts.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the distribution of flare positions on the Sun's disk as seen from Solar Orbiter to identify if
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Select numeric column for position (hpc_x_solo or hpc_y_solo)
x_pos = df['hpc_x_solo']

# Drop rows with missing values
x_valid = x_pos.dropna()

# Compute summary statistics for the distribution
x_summary = x_valid.describe()

# Determine if log scale is needed based on spread
data_range = x_valid.max() - x_valid.min()
if data_range > 1000:
    # Log scale if values span several powers of ten
    min_val = x_valid.min()
    max_val = x_valid.max()
    bins_log = np.logspace(np.log10(min_val), np.log10(max_val), 50)
    plt.figure(figsize=(10, 6))
    plt.hist(x_valid, bins=bins_log, log=True, orientation='vertical', alpha=0.7, color='skyblue', edgecolor='black')
    plt.title('Distribution of Flare Positions (HPC X) on the Sun\'s Disk (as seen from Solar Orbiter) - Log Scale')
    plt.xlabel('HPC X (arcseconds from disk center)')
    plt.ylabel('Count')
    plt.grid(True, alpha=0.3)
    plt.xlim(min_val, max_val)
    plt.savefig("/outputs/flare_position_x_distribution_log.png")
    plt.close()
else:
    # Linear scale if values do not span several powers of ten
    plt.figure(figsize=(10, 6))
    plt.hist(x_valid, bins=50, color='skyblue', edgecolor='black', alpha=0.7)
    plt.title('Distribution of Flare Positions (HPC X) on the Sun\'s Disk (as seen from Solar Orbiter)')
    plt.xlabel('HPC X (arcseconds from disk center)')
    plt.ylabel('Count')
    plt.grid(True, alpha=0.3)
    plt.xlim(x_valid.min(), x_valid.max())
    plt.savefig("/outputs/flare_position_x_distribution.png")
    plt.close()

# Report summary statistics
report("x_position_summary", x_summary)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Analyze how the distance of Solar Orbiter from the Sun affects the estimated GOES class of flares to
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the relevant columns: goes_estimated_mean_flux and solo_position_AU_distance
flux = df['goes_estimated_mean_flux']
distance = df['solo_position_AU_distance']

# Compute the rank correlation between distance and flux
rank_corr = rank_correlation(distance, flux)

# Divide distance into 4 equal groups using qcut
distance_groups = pd.qcut(distance, q=4, duplicates='drop')

# Compute median flux in each group
median_flux_by_group = distance_groups.map(lambda x: flux[distance == x].median())

# Plot: scatter plot with log scale on the y-axis (flux)
plt.figure(figsize=(10, 6))
plt.scatter(distance, flux, s=1, alpha=0.6, label='Flares')
plt.yscale('log')
plt.title('GOES Estimated Mean Flux vs Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES Estimated Mean Flux (log scale)')
plt.grid(True, which="both", ls="--", alpha=0.3)

# Add median flux for each quartile group (as a line or marker)
# Ensure we have non-empty groups and align properly
unique_groups = distance_groups.unique()
median_values = median_flux_by_group.dropna()

# Reindex median_values to match unique_groups by mapping the category to the median
group_to_median = {}
for i, group in enumerate(unique_groups):
    group_data = distance == group
    if group_data.any():
        group_median = flux[group_data].median()
        group_to_median[group] = group_median

# Convert to list for plotting
group_labels = [str(group) for group in unique_groups]
median_list = [group_to_median.get(group, np.nan) for group in unique_groups]

# Only plot non-NaN median values
valid_indices = [i for i, val in enumerate(median_list) if not pd.isna(val)]
if len(valid_indices) > 0:
    plt.plot([unique_groups[i] for i in valid_indices], [median_list[i] for i in valid_indices], 'ro-', label='Median Flux by Distance Group', markersize=4)

# Report the rank correlation and median flux per group
report("rank_correlation_distance_flux", rank_corr)
report("median_flux_by_distance_group", median_flux_by_group)
plt.savefig("/outputs/scatter_flux_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the estimated strength of flares (by GOES class) varies by heliographic longitude, and w
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import matplotlib.pyplot as plt

# Create a boolean mask for strong flares: goes_estimated_mean_class starts with 'M' or 'X'
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by hgs_lon and split into two groups: strong and non-strong
grouped = df.groupby(['hgs_lon', 'is_strong']).agg({
    'goes_estimated_mean_class': 'count'
}).reset_index()

# Rename the count column and pivot to have one row per hgs_lon and two groups
count_series = grouped.rename(columns={'goes_estimated_mean_class': 'count'})

# Pivot to have strong and non-strong as columns
pivot_count = count_series.pivot_table(
    index='hgs_lon',
    columns='is_strong',
    values='count',
    fill_value=0
)

# Compute median of 4-10 keV for each group
median_4_10 = df.groupby(['hgs_lon', 'is_strong'])['4-10 keV'].median().reset_index()

# Pivot median 4-10 keV by hgs_lon and group
pivot_median = median_4_10.pivot_table(
    index='hgs_lon',
    columns='is_strong',
    values='4-10 keV',
    fill_value=0
)

# Create the plot: one bar per group (strong vs non-strong) per hgs_lon
plt.figure(figsize=(12, 8))

# Plot the count of flares per hgs_lon group
ax = pivot_count.plot(kind='bar', figsize=(12, 8), width=0.8, position=0, alpha=0.8, edgecolor='black', label='Flare count')
ax.set_title('Number of Flares by Heliographic Longitude (Strong vs Non-Strong)')
ax.set_xlabel('Heliographic Longitude (°)')
ax.set_ylabel('Number of Flares')
ax.set_xticklabels(ax.get_xticklabels(), rotation=45)

# Add median 4-10 keV values as a secondary y-axis
ax2 = ax.twinx()
ax2.plot(pivot_median.index, pivot_median.loc[:, True], marker='o', color='red', label='Median 4-10 keV (Strong)', linewidth=2)
ax2.plot(pivot_median.index, pivot_median.loc[:, False], marker='s', color='blue', label='Median 4-10 keV (Non-Strong)', linewidth=2)
ax2.set_ylabel('Median 4-10 keV (X-ray counts)')
ax2.set_ylim(0, max(pivot_median.loc[:, True]) * 1.1)

# Add legend
lines, labels = ax.get_legend_handles_labels()
lines2, labels2 = ax2.get_legend_handles_labels()
ax.legend(lines + lines2, labels + labels2, loc='upper right')

# Save the plot
plt.savefig("/outputs/hgs_lon_flare_strength.png")
plt.close()

# Report the count and median series
report("flare_count_by_hgs_lon", pivot_count)
report("median_4_10_kev_by_hgs_lon", pivot_median)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Check whether flares with higher estimated X-ray flux are more likely to occur when the protective a
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define the condition for strong flares
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Extract relevant columns for analysis
flux_column = 'goes_estimated_mean_flux'
attenuator_column = 'att_in'
distance_column = 'solo_position_AU_distance'

# Filter data for flares with non-missing flux, attenuator status, and distance
valid_data = df.dropna(subset=[flux_column, attenuator_column, distance_column])

# Group by attenuator status and distance from Sun
grouped = valid_data.groupby([attenuator_column, distance_column])

# Compute median flux and count per group
flux_medians = grouped[flux_column].median()
count_series = grouped.size()

# Create a Series of group names and corresponding counts and median flux
group_names = []
med_flux = []
counts = []

for (att, dist), group in grouped:
    group_names.append((att, dist))
    med_flux.append(group[flux_column].median())
    counts.append(group.shape[0])

# Create a DataFrame for the report with group names and values
grouped_data = pd.DataFrame({
    'group': [f"{att}_dist_{dist:.3f}" for att, dist in group_names],
    'count': counts,
    'median_flux': med_flux
})

# Prepare the plot
plt.figure(figsize=(14, 8))

# Create a boxplot for each group (attenuator status and distance)
# We need to create one boxplot per (attenuator, distance) group
unique_groups = valid_data[[attenuator_column, distance_column]].drop_duplicates()
group_labels = [f"{att} (dist={dist:.3f})" for att, dist in unique_groups.values]

# Create a list of flux values for each group
box_data = []
for (att, dist), group in grouped:
    box_data.append(group[flux_column])

# Use boxplot with proper grouping
box_plot = plt.boxplot(box_data, labels=group_labels, patch_artist=True,
                       boxprops=dict(facecolor='lightblue'),
                       flierprops=dict(markerfacecolor='red', markersize=5),
                       medianprops=dict(color='red'))

# Set title and labels
plt.title('Distribution of GOES Estimated Flux by Attenuator Status and Solar Orbiter Distance\n(Median Flux and Count per Group)')
plt.xlabel('Attenuator Status and Solar Orbiter Distance (AU)')
plt.ylabel('GOES Estimated Flux (flux)')
plt.grid(True, axis='y', alpha=0.3)

# Rotate x-axis labels to avoid overlap
plt.xticks(rotation=45)

# Adjust layout to avoid clipping
plt.tight_layout()

# Save plot
plt.savefig("/outputs/flux_vs_attenuator_status_and_distance.png")
plt.close()

# Report the results
report("median_flux_by_attenuator_status_and_distance", grouped_data.set_index('group'))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
