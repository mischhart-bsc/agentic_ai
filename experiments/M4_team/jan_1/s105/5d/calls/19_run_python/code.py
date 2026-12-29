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
        if len(value) > 2 and value.dtype != bool:
            print(f"  largest: {text(value.idxmax())} ({text(value.max())}), smallest: {text(value.idxmin())} ({text(value.min())}), "
                  f"median: {text(value.median())}")
        if 2 <= len(value) <= 8 and value.min() > 0:
            ratio = value.max() / value.min()
            print(f"  the largest is {ratio:.3g} times the smallest: "
                  + ("hardly any difference" if ratio < 1.2 else "a moderate difference" if ratio < 2 else "a large difference"))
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

# Select numeric columns for flare locations (both x and y positions)
x_positions = df['hpc_x_solo'].dropna()
y_positions = df['hpc_y_solo'].dropna()

# Combine both coordinates to analyze spatial patterns
# Use log10(|x| + 1) and log10(|y| + 1) to handle zeros and span large values
log_x = np.log10(np.abs(x_positions) + 1)
log_y = np.log10(np.abs(y_positions) + 1)

# Create a 2D histogram to show spatial concentration patterns
# Use log-space to better visualize distribution across the solar disk
hist, x_edges, y_edges = np.histogram2d(log_x, log_y, bins=50, range=[[0, np.max(log_x)], [0, np.max(log_y)]])

# Create the plot
plt.figure(figsize=(12, 10))
plt.hist2d(log_x, log_y, bins=50, cmap='Blues', cmin=1, edgecolor='black', alpha=0.8)
plt.title('Spatial Concentration Patterns of Flare Locations on the Sun (Log₁₀(|hpc_x_solo| + 1) vs Log₁₀(|hpc_y_solo| + 1))')
plt.xlabel('Log₁₀(|hpc_x_solo| + 1)')
plt.ylabel('Log₁₀(|hpc_y_solo| + 1)')
plt.colorbar(label='Count of Flares')
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/spatial_concentration_histogram.png")
plt.close()

# Report statistics for both x and y distributions
report("spatial_concentration", {
    "log_x_count": len(log_x),
    "log_y_count": len(log_y),
    "log_x_min": np.min(log_x),
    "log_x_q1": np.percentile(log_x, 25),
    "log_x_median": np.percentile(log_x, 50),
    "log_x_q3": np.percentile(log_x, 75),
    "log_x_max": np.max(log_x),
    "log_y_min": np.min(log_y),
    "log_y_q1": np.percentile(log_y, 25),
    "log_y_median": np.percentile(log_y, 50),
    "log_y_q3": np.percentile(log_y, 75),
    "log_y_max": np.max(log_y)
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


# ---- Compare the median 4-10 keV count of flares observed at different Solar Orbiter distances, grouped b
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter rows where error_with_imaging is True or False
groups = df.groupby('error_with_imaging')

# Select the 4-10 keV count column
count_column = '4-10 keV'

# Compute median 4-10 keV count for each group
median_counts = groups[count_column].median()

# Count number of flares in each group
flare_counts = groups.size()

# Create a Series with group names as index: one for each group
group_data = pd.Series(index=["error_with_imaging=False", "error_with_imaging=True"])

# Assign median values and flare counts
group_data["error_with_imaging=False"] = median_counts.get(False, 0)
group_data["error_with_imaging=True"] = median_counts.get(True, 0)

# Assign flare counts
flare_count_series = pd.Series(index=["error_with_imaging=False", "error_with_imaging=True"])
flare_count_series["error_with_imaging=False"] = flare_counts.get(False, 0)
flare_count_series["error_with_imaging=True"] = flare_counts.get(True, 0)

# Create the plot
plt.figure(figsize=(8, 6))
bar_width = 0.35
x = [0, 1]
median_values = [group_data["error_with_imaging=False"], group_data["error_with_imaging=True"]]
flare_counts_values = [flare_count_series["error_with_imaging=False"], flare_count_series["error_with_imaging=True"]]

# Create bar plot
plt.bar(x, median_values, width=bar_width, label='Median 4-10 keV count', color='skyblue')
plt.bar([i + bar_width for i in x], flare_counts_values, width=bar_width, label='Number of flares', color='lightcoral', alpha=0.7)

plt.title('Median 4-10 keV Count and Flare Count by Imaging Error Status')
plt.xlabel('Imaging Error Status')
plt.ylabel('Value')
plt.xticks([0.25, 1.25], ['No Imaging Error', 'Imaging Error'])
plt.legend()

# Save plot
plt.savefig("/outputs/median_4_10_kev_by_imaging_error.png")
plt.close()

# Report the computed values
report("median_4_10_kev_by_group", group_data)
report("flare_count_by_group", flare_count_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV count for each heliographic longitude bin, and compare it across strong 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define longitude bins: from -180 to 180 degrees, with 10-degree bins
bins = np.arange(-180, 181, 10)

# Filter flares: strong vs non-strong
df['goes_estimated_mean_class'] = df['goes_estimated_mean_class'].astype(str)
df_strong = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
df_non_strong = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Drop rows with missing hgs_lon
df_strong = df_strong.dropna(subset=['hgs_lon'])
df_non_strong = df_non_strong.dropna(subset=['hgs_lon'])

# Function to compute median 4-10 keV per longitude bin
def compute_median_by_bin(data, column_name):
    # Bin hgs_lon into 10-degree bins
    data['bin'] = pd.cut(data['hgs_lon'], bins=bins, include_lowest=True, right=False)
    median_counts = data.groupby('bin')[column_name].median()
    median_counts = median_counts.reset_index()
    median_counts['bin'] = median_counts['bin'].astype(str)
    return median_counts

# Compute medians for strong and non-strong flares per bin
strong_median = compute_median_by_bin(df_strong, '4-10 keV')
non_strong_median = compute_median_by_bin(df_non_strong, '4-10 keV')

# Combine into a DataFrame with bin information and group names
result_df = pd.DataFrame({
    'bin': strong_median['bin'].cat.add_categories(non_strong_median['bin'].cat.categories),
    'group': ['strong'] * len(strong_median) + ['non-strong'] * len(non_strong_median),
    'median_4_10_kev': strong_median['4-10 keV'].tolist() + non_strong_median['4-10 keV'].tolist()
})

# Ensure the bins are sorted and unique
result_df = result_df.sort_values(['bin', 'group']).reset_index(drop=True)

# Create a box plot for median 4-10 keV per longitude bin by group
plt.figure(figsize=(14, 8))
box_plot = plt.boxplot([
    strong_median['4-10 keV'],
    non_strong_median['4-10 keV']
], labels=['Strong Flares', 'Non-Strong Flares'], patch_artist=True)
plt.title('Median 4-10 keV Count by Heliographic Longitude Bin (Strong vs Non-Strong Flares)')
plt.xlabel('Heliographic Longitude Bin (degrees)')
plt.ylabel('Median 4-10 keV Count')
plt.xticks(ticks=range(1, 3), labels=['Strong Flares', 'Non-Strong Flares'])

# Save plot
plt.savefig("/outputs/median_4_10_kev_by_longitude_bin.png")
plt.close()

# Report the computed values per bin
report("median_4_10_kev_by_longitude_bin", result_df)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
