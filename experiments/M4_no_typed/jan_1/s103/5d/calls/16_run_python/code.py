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


DATA = load_data("/data/stix_flarelist.csv", typed=False)
results = {}


# ---- Count the flares per calendar month (by `start_UTC`) and find the busiest month.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract year and month from start_UTC string using string slicing and split
df['year_month'] = df['start_UTC'].str[:10].str.split('-').str[0] + '-' + df['start_UTC'].str[:10].str.split('-').str[1]

# Count flares per month
flare_month_count = df['year_month'].value_counts().to_dict()

# Prepare results
results["flares_per_month"] = flare_month_count
results["n_months"] = len(flare_month_count)
results["busiest_month"] = max(flare_month_count, key=flare_month_count.get)
results["busiest_month_count"] = flare_month_count[results["busiest_month"]]
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Count all flares and the strong flares per calendar year, for every year in the data.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract year from start_UTC to get the year of each flare
df['year'] = pd.to_datetime(df['start_UTC']).dt.year

# Count total flares and strong flares per year
flares_per_year = df['year'].value_counts().to_dict()

# Calculate number of strong flares (M or X class) using vectorized string operation
n_strong = df[df['goes_estimated_mean_class'].apply(lambda x: x.startswith('M') or x.startswith('X'))].shape[0]

# Calculate percentage of strong flares per year (in percent, 0-100)
pct_strong_per_year = {}
for year in flares_per_year:
    year_flares = df[df['year'] == year].shape[0]
    strong_in_year = df[(df['year'] == year) & (df['goes_estimated_mean_class'].apply(lambda x: x.startswith('M') or x.startswith('X')))].shape[0]
    pct_strong_per_year[year] = (strong_in_year / year_flares * 100) if year_flares > 0 else 0

# Store results
results["flares_per_year"] = flares_per_year
results["n_strong"] = n_strong
results["pct_strong_per_year"] = pct_strong_per_year

# Report the computed values
report("flares_per_year", flares_per_year)
report("n_strong", n_strong)
report("pct_strong_per_year", pct_strong_per_year)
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
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue')
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("/outputs/flares_per_month.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a bar plot of the Series `share` (index: year as text, values: percent of strong flares) for al
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
share = pd.Series(results['pct_strong_per_year'])
plt.figure(figsize=(10, 6))
share.plot(kind='bar', color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title('Share of Strong Flares by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.xticks(rotation=0)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.ylim(0, 10)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the 4-10 keV X-ray count intensity varies by the estimated GOES class of the flare, to reve
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter data into strong and other flares
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Extract 4-10 keV values for each group
strong_4_kv = strong_flares['4-10 keV']
other_4_kv = other_flares['4-10 keV']

# Create a Series with group names and median 4-10 keV values
median_4_kv_series = pd.Series({
    'strong': strong_4_kv.median(),
    'other': other_4_kv.median()
})

# Create a Series with group names and count of flares
count_series = pd.Series({
    'strong': len(strong_flares),
    'other': len(other_flares)
})

# Plot: one box per group
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([
    strong_4_kv,
    other_4_kv
], labels=['strong', 'other'], patch_artist=True)

plt.title('Distribution of 4-10 keV X-ray Counts by GOES Class')
plt.ylabel('4-10 keV X-ray Counts (per energy band)')
plt.xlabel('GOES Class Group')
plt.ylim(0, max([strong_4_kv.max(), other_4_kv.max()]) * 1.1)

# Save the plot
plt.savefig("/outputs/4_10_kev_by_goes_class.png")
plt.close()

# Report the median values and counts
report("median_4_10_kev_by_group", median_4_kv_series)
report("count_by_group", count_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Map the spatial distribution of flares across the solar disk as seen from Solar Orbiter, revealing w
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Select only numeric columns for spatial distribution
numeric_columns = [col for col in df.columns if df[col].dtype in ['int64', 'float64']]

# Filter relevant spatial columns (only those from Solar Orbiter view)
spatial_cols = ['hpc_x_solo', 'hpc_y_solo']

# Extract only the numeric spatial data
x_data = df[spatial_cols[0]].dropna()
y_data = df[spatial_cols[1]].dropna()

# Create a histogram of hpc_x_solo (X direction) with log scale if needed
plt.figure(figsize=(10, 6))
counts, bins, patches = plt.hist(x_data, bins=50, density=False, alpha=0.7, color='skyblue', edgecolor='black')
# Check if values span several orders of magnitude
x_min, x_max = x_data.min(), x_data.max()
if x_max > 10 * x_min:
    # Use log scale for visibility
    plt.xscale('log')
    plt.title("Spatial Distribution of Flares (hpc_x_solo) - Log Scale", fontsize=14)
else:
    plt.title("Spatial Distribution of Flares (hpc_x_solo)", fontsize=14)

plt.xlabel("X Position (arcseconds from disk center)", fontsize=12)
plt.ylabel("Count of Flares", fontsize=12)

# Add basic statistics
stats = {
    "count": len(x_data),
    "min": x_data.min(),
    "q1": x_data.quantile(0.25),
    "median": x_data.median(),
    "q3": x_data.quantile(0.75),
    "max": x_data.max()
}

report("spatial_distribution_x", stats)
report("spatial_distribution_x_bins", bins)

# Save the plot
plt.savefig("/outputs/spatial_distribution_x.png")
plt.close()

# Repeat for hpc_y_solo (Y direction)
plt.figure(figsize=(10, 6))
y_counts, y_bins, y_patches = plt.hist(y_data, bins=50, density=False, alpha=0.7, color='lightcoral', edgecolor='black')
y_min, y_max = y_data.min(), y_data.max()
if y_max > 10 * y_min:
    plt.yscale('log')
    plt.title("Spatial Distribution of Flares (hpc_y_solo) - Log Scale", fontsize=14)
else:
    plt.title("Spatial Distribution of Flares (hpc_y_solo)", fontsize=14)

plt.xlabel("Y Position (arcseconds from disk center)", fontsize=12)
plt.ylabel("Count of Flares", fontsize=12)

# Add basic statistics for Y
y_stats = {
    "count": len(y_data),
    "min": y_data.min(),
    "q1": y_data.quantile(0.25),
    "median": y_data.median(),
    "q3": y_data.quantile(0.75),
    "max": y_data.max()
}

report("spatial_distribution_y", y_stats)
report("spatial_distribution_y_bins", y_bins)

# Save the plot
plt.savefig("/outputs/spatial_distribution_y.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the distance of Solar Orbiter from the Sun affects the estimated strength of flares, to 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the columns to use
distance_col = 'solo_position_AU_distance'
flux_col = 'goes_estimated_mean_flux'

# Create a scatter plot with log scale on the y-axis (flux)
plt.figure(figsize=(10, 6))
plt.scatter(df[distance_col], df[flux_col], s=1, alpha=0.6, label='Flares')

# Set logarithmic scale for flux (goes_estimated_mean_flux)
plt.yscale('log')

# Labels and title
plt.title('Solar Orbiter Distance vs. GOES-Estimated Mean Flux of Flares')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES-Equivalent Flux (log scale)')

# Add median flux values in four equal groups of distance
distance_groups = pd.qcut(df[distance_col], q=4, duplicates='drop')
median_flux_by_group = df.groupby(distance_groups)[flux_col].median()

# Report the median flux values by quartile of distance
report("median_flux_by_distance_quartile", median_flux_by_group)

# Compute rank correlation between distance and flux
rank_correlation_value = rank_correlation(df[distance_col], df[flux_col])
report("rank_correlation_distance_flux", rank_correlation_value)

# Save the plot
plt.savefig("/outputs/scatter_distance_flux.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median flare strength (by GOES class) and median heliographic longitude for flares in ea
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Define the longitude bins (10-degree bins from -180 to 180)
lon_bins = np.arange(-180, 181, 10)

# Create a function to check if a flare is strong
def is_strong(class_val):
    return class_val.startswith('M') or class_val.startswith('X')

# Extract median GOES class and median heliographic longitude for each bin
# We'll group by longitude bin and compute median strength and median longitude
# First, create a copy of df with appropriate filtering
df_filtered = df.copy()

# Filter out rows with missing hgs_lon
df_filtered = df_filtered.dropna(subset=['hgs_lon'])

# Create a list of bins for longitude
bins = np.arange(-180, 181, 10)

# Group by longitude bin and classification
grouped = df_filtered.groupby(['hgs_lon', 'goes_estimated_mean_class'])

# Prepare data for plotting: one bar or box per group (strong vs non-strong)
# We'll compute median of goes_estimated_mean_class (as text) and median hgs_lon per bin
# But since class is text, we can't compute a "median" in usual sense
# Instead, we compute the median of hgs_lon for each group, and for strong vs non-strong

# Create a DataFrame to store results per bin
bins_labels = [f'{i}-{i+10}' for i in range(-180, 180, 10)]
data = []

# Group by longitude bin (10-degree bins)
bin_groups = df_filtered['hgs_lon'].cut(bins, include_lowest=True)

# Create a DataFrame with bin labels and values
bin_series = bin_groups.value_counts().sort_index()

# Compute median of hgs_lon and median strength (by class) per bin
# We need to split into strong and non-strong
strong_flares = df_filtered[df_filtered['goes_estimated_mean_class'].apply(is_strong)]
non_strong_flares = df_filtered[~df_filtered['goes_estimated_mean_class'].apply(is_strong)]

# Group by bin for both
strong_groups = strong_flares.groupby(pd.cut(strong_flares['hgs_lon'], bins, include_lowest=True))
non_strong_groups = non_strong_flares.groupby(pd.cut(non_strong_flares['hgs_lon'], bins, include_lowest=True))

# Compute median hgs_lon and median class (we can't take median of text, so we use the class distribution)
# Instead, we will report median hgs_lon and the median GOES class (as text) — but since text, we can't compute median
# So we will report: count, median hgs_lon, and the most common class in strong flares

# We will compute median hgs_lon per bin for each group
strong_med_lon = strong_groups['hgs_lon'].median()
non_strong_med_lon = non_strong_groups['hgs_lon'].median()

# Combine into a series with bin labels
strong_med_lon_series = strong_med_lon.groupby(strong_med_lon.index).median()
non_strong_med_lon_series = non_strong_med_lon.groupby(non_strong_med_lon.index).median()

# Create a list of bin labels
bin_labels = [f'{i}-{i+10}' for i in range(-180, 180, 10)]

# Prepare data for plotting: one bar per group (strong vs non-strong)
# We will create a Series with group names as index: 'strong' and 'non-strong'
# Each group has a Series of median hgs_lon per bin

# For strong flares
strong_lon_med = strong_med_lon_series.reindex(bins_labels, fill_value=np.nan)
non_strong_lon_med = non_strong_med_lon_series.reindex(bins_labels, fill_value=np.nan)

# Create a DataFrame with the median hgs_lon for each group per bin
result_df = pd.DataFrame({
    'strong_median_lon': strong_lon_med,
    'non_strong_median_lon': non_strong_lon_med
})

# Report the results
report("median_heliographic_longitude_by_bin", result_df)

# Plot
plt.figure(figsize=(14, 8))
ax = plt.subplot(111)
ax.set_title("Median Heliographic Longitude by 10-Degree Bin (Strong vs Non-Strong Flares)")
ax.set_xlabel("Heliographic Longitude Bin (degrees)")
ax.set_ylabel("Median Heliographic Longitude (degrees)")

# Create bins labels
bins_labels = [f'{i}-{i+10}' for i in range(-180, 180, 10)]
x_positions = np.arange(len(bins_labels))

# Plot strong and non-strong medians
ax.bar(x_positions, strong_lon_med, width=0.4, label='Strong Flares', alpha=0.7)
ax.bar(x_positions + 0.4, non_strong_lon_med, width=0.4, label='Non-Strong Flares', alpha=0.7)

ax.set_xticks(x_positions + 0.2)
ax.set_xticklabels(bins_labels, rotation=45)

plt.legend()
plt.tight_layout()
plt.savefig("/outputs/median_heliographic_longitude_by_bin.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
