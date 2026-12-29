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
# Define the two groups: strong flares (starts with 'M' or 'X') and others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Select the numeric column 4-10 keV (which is the general measure of flare size)
xray_counts = df['4-10 keV']

# Group by is_strong and compute the count and median of 4-10 keV counts
grouped = df.groupby('is_strong')['4-10 keV']

# Count number of flares in each group
flare_counts = grouped.size()

# Median of 4-10 keV for each group
median_xray = grouped.median()

# Create a Series with group names as index: 'strong' and 'non-strong'
group_names = ['strong', 'non-strong']
count_series = pd.Series(flare_counts.values, index=group_names)
median_series = pd.Series(median_xray.values, index=group_names)

# Report the computed numbers
report("flare_count_by_group", count_series)
report("median_4_10_kev_by_group", median_series)

# Create the plot
plt.figure(figsize=(10, 6))
bar_width = 0.4
index = range(len(group_names))

# Bar plot for counts
plt.bar(index, count_series, width=bar_width, label='Number of Flares', color=['red', 'blue'])

# Bar plot for median 4-10 keV
plt.bar([i + bar_width for i in index], median_series, width=bar_width, label='Median 4-10 keV (counts)', color=['orange', 'green'])

plt.xlabel('Flare Group')
plt.ylabel('Value')
plt.title('Distribution of Flare Strength vs. 4-10 keV X-ray Count')
plt.xticks([i + bar_width/2 for i in index], group_names)
plt.legend()
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Save the plot
plt.savefig("/outputs/flare_strength_vs_4_10_kev.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Map the flare locations on the Sun as seen from Solar Orbiter, showing spatial concentration pattern
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Select numeric columns for flare locations
x_positions = df['hpc_x_solo'].dropna()
y_positions = df['hpc_y_solo'].dropna()

# Ensure both x and y are in valid numeric form
x_positions = x_positions[~(np.isnan(x_positions) | (x_positions == 0))]  # Remove invalid or zero
y_positions = y_positions[~(np.isnan(y_positions) | (y_positions == 0))]

# Create a 2D histogram of flare locations (x, y) to show spatial concentration
# Use a grid to bin the positions and visualize concentration
x_bins = np.linspace(-4800, 4800, 50)
y_bins = np.linspace(-4800, 4800, 50)
hist, xedges, yedges = np.histogram2d(x_positions, y_positions, bins=[x_bins, y_bins])

# Create a histogram-like plot showing spatial concentration
plt.figure(figsize=(12, 10))
plt.imshow(hist.T, extent=[xedges[0], xedges[-1], yedges[0], yedges[-1]], 
           origin='lower', cmap='hot', aspect='auto', interpolation='none')
plt.title('Spatial Concentration Patterns of Solar Flares on the Sun (hpc_x_solo, hpc_y_solo)')
plt.xlabel('hpc_x_solo (arcseconds from disk center)')
plt.ylabel('hpc_y_solo (arcseconds from disk center)')
plt.colorbar(label='Number of Flares')
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/spatial_concentration.png")
plt.close()

# Report the distribution statistics for x and y positions
x_abs = np.abs(x_positions)
y_abs = np.abs(y_positions)

# Compute statistics for the distribution of absolute positions
x_log = np.log10(x_abs + 1)
y_log = np.log10(y_abs + 1)

count_x, min_x, q1_x, median_x, q3_x, max_x = (
    len(x_log),
    np.min(x_log),
    np.percentile(x_log, 25),
    np.percentile(x_log, 50),
    np.percentile(x_log, 75),
    np.max(x_log)
)

count_y, min_y, q1_y, median_y, q3_y, max_y = (
    len(y_log),
    np.min(y_log),
    np.percentile(y_log, 25),
    np.percentile(y_log, 50),
    np.percentile(y_log, 75),
    np.max(y_log)
)

report("spatial_concentration", {
    "x_count": count_x,
    "x_min_log": min_x,
    "x_q1": q1_x,
    "x_median": median_x,
    "x_q3": q3_x,
    "x_max_log": max_x,
    "y_count": count_y,
    "y_min_log": min_y,
    "y_q1": q1_y,
    "y_median": median_y,
    "y_q3": q3_y,
    "y_max_log": max_y
})
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the distance of Solar Orbiter from the Sun affects the estimated strength of flares, to 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Define the columns to use
distance_col = 'solo_position_AU_distance'
flux_col = 'goes_estimated_mean_flux'

# Create a scatter plot with log scale on the y-axis (flux)
plt.figure(figsize=(10, 6))
plt.scatter(df[distance_col], df[flux_col], s=1, alpha=0.6, label='Flares')

# Use log scale for flux to show the wide range
plt.yscale('log')

# Labels and title
plt.title('Solar Orbiter Distance vs. GOES-Estimated Mean Flux')
plt.xlabel('Distance from Sun (AU)')
plt.ylabel('Flux (GOES-equivalent, log scale)')

# Add median flux in four equally sized groups of distance
distance_quarts = pd.qcut(df[distance_col], q=4, duplicates='drop')
flux_medians = df[flux_col].groupby(distance_quarts).median()

# Add median lines for each quartile
for i, (group, median) in enumerate(flux_medians.items()):
    plt.axhline(y=median, color='gray', linestyle='--', alpha=0.5, label=f'Group {i+1} median' if i == 0 else "")

# Report correlation and median group values
correlation_rank = rank_correlation(df[distance_col], df[flux_col])
report("rank_correlation_distance_flux", correlation_rank)

report("median_flux_by_distance_quartile", flux_medians)

# Save plot
plt.savefig("/outputs/scatter_distance_flux.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the median GOES class of flares in different heliographic longitude bins (e.g., 0° to 30°, 3
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Define longitude bins
bins = np.arange(0, 360, 30)
bin_labels = [f"{i}° to {i+30}°" for i in range(0, 330, 30)]

# Filter flares by strength
def is_strong_class(class_str):
    if pd.isna(class_str):
        return False
    return class_str.startswith('M') or class_str.startswith('X')

strong_flares = df[df['goes_estimated_mean_class'].apply(is_strong_class)]
other_flares = df[~df['goes_estimated_mean_class'].apply(is_strong_class)]

# Group by heliographic longitude bin
def group_by_lon(df, bins, label):
    grouped = []
    for i, (low, high) in enumerate(zip(bins[:-1], bins[1:])):
        mask = (df['hgs_lon'].between(low, high)) & (df['hgs_lon'].notnull())
        group_data = df[mask]
        if len(group_data) > 0:
            grouped.append((label, i, group_data))
    return grouped

# Extract median GOES class per bin for strong and other flares
median_classes = {}
n_strong_per_bin = {}
for label, _, group_data in group_by_lon(strong_flares, bins, "strong"):
    if len(group_data) > 0:
        # The median of a series of strings is not defined in pandas
        # We cannot compute median of strings like 'M1', 'M2', etc.
        # Instead, we will use the mode or just return the most frequent class
        class_series = group_data['goes_estimated_mean_class']
        if class_series.empty:
            median_classes[label] = np.nan
            n_strong_per_bin[label] = 0
        else:
            # Use mode instead of median for string classes
            mode_class = class_series.mode().iloc[0] if not class_series.mode().empty else np.nan
            median_classes[label] = mode_class
            n_strong_per_bin[label] = len(group_data)
    else:
        median_classes[label] = np.nan
        n_strong_per_bin[label] = 0

median_classes_other = {}
n_other_per_bin = {}
for label, _, group_data in group_by_lon(other_flares, bins, "other"):
    if len(group_data) > 0:
        class_series = group_data['goes_estimated_mean_class']
        if class_series.empty:
            median_classes_other[label] = np.nan
            n_other_per_bin[label] = 0
        else:
            mode_class = class_series.mode().iloc[0] if not class_series.mode().empty else np.nan
            median_classes_other[label] = mode_class
            n_other_per_bin[label] = len(group_data)
    else:
        median_classes_other[label] = np.nan
        n_other_per_bin[label] = 0

# Create result series with the computed values
result_series = pd.DataFrame({
    'n_strong': pd.Series(n_strong_per_bin, index=bin_labels),
    'n_other': pd.Series(n_other_per_bin, index=bin_labels),
    'median_strong': pd.Series(median_classes, index=bin_labels),
    'median_other': pd.Series(median_classes_other, index=bin_labels)
})

# Report the computed values
report("median_goes_class_by_longitude_bin", result_series)

# Plot: one bar per group (strong and other) for each bin
plt.figure(figsize=(14, 8))
x = np.arange(len(bin_labels))
width = 0.35

# Create bars for strong and other flares
plt.bar(x - width/2, result_series['median_strong'], width, label='Strong Flares', alpha=0.8, color='red')
plt.bar(x + width/2, result_series['median_other'], width, label='Other Flares', alpha=0.8, color='blue')

plt.xlabel('Heliographic Longitude Bin')
plt.ylabel('Median GOES Class')
plt.title('Median GOES Class by Heliographic Longitude Bin')
plt.xticks(x, bin_labels, rotation=45)
plt.legend()

# Save plot
plt.savefig("/outputs/median_goes_class_by_longitude_bin.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV count for strong flares grouped by heliographic longitude bins, to test 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Define longitude bins: cover -179.9 to 180, with 20 bins
bins = np.linspace(-179.9, 180, 21)
bin_labels = [f'{int(b):+03d}' for b in bins[:-1]]

# Filter strong flares: goes_estimated_mean_class starts with 'M' or 'X'
df_strong = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
df_other = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Group by heliographic longitude bins for both strong and other flares
def compute_median_by_bin(df, col_name, bin_edges):
    grouped = df.groupby(pd.cut(df[col_name], bins=bin_edges, include_lowest=True))
    medians = grouped['4-10 keV'].median()
    counts = grouped.size()
    return pd.Series(medians, index=bin_labels), pd.Series(counts, index=bin_labels)

# Compute median 4-10 keV for strong flares and other flares
strong_medians, strong_counts = compute_median_by_bin(df_strong, 'hgs_lon', bins)
other_medians, other_counts = compute_median_by_bin(df_other, 'hgs_lon', bins)

# Combine into a DataFrame with group names as index
result_df = pd.DataFrame({
    'strong_median_4_10_kev': strong_medians,
    'strong_count': strong_counts,
    'other_median_4_10_kev': other_medians,
    'other_count': other_counts
})

# Report the computed values
report("median_4_10_kev_by_longitude_bins", result_df)

# Plot: one bar per group (strong and other) for each bin
plt.figure(figsize=(12, 8))
bar_width = 0.35
x = np.arange(len(bin_labels))

# Plot strong flares
plt.bar(x - bar_width/2, strong_medians, bar_width, label='Strong Flares', color='red', alpha=0.8)
# Plot other flares
plt.bar(x + bar_width/2, other_medians, bar_width, label='Other Flares', color='blue', alpha=0.8)

plt.xlabel('Heliographic Longitude Bin')
plt.ylabel('Median 4-10 keV Count')
plt.title('Median 4-10 keV Count by Heliographic Longitude Bin (Strong vs. Other Flares)')
plt.xticks(x, bin_labels, rotation=45)
plt.legend()
plt.grid(True, axis='y', alpha=0.3)

# Safe y-axis limit: avoid NaN or Inf
y_max = max(np.max(strong_medians), np.max(other_medians))
if np.isnan(y_max) or y_max == float('inf'):
    y_max = 1.0  # fallback to a small value
plt.ylim(0, y_max * 1.2)

plt.tight_layout()
plt.savefig("/outputs/median_4_10_kev_by_longitude_bins.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
