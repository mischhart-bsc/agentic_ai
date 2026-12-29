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
# Extract the start_UTC column and parse the date part to get the month
df['date'] = pd.to_datetime(df['start_UTC'].str.extract(r'(\d{4}-\d{2}-\d{2})')[0], errors='coerce')

# Create a dictionary to count flares per month
flare_month_counts = df['date'].dt.to_period('M').value_counts().to_dict()

# Convert the dictionary to a dictionary with YYYY-MM keys
flares_per_month = {}
for period in flare_month_counts:
    flares_per_month[period] = flare_month_counts[period]

# Number of months
n_months = len(flares_per_month)

# Find the busiest month
busiest_month = max(flares_per_month, key=flares_per_month.get)
busiest_month_count = flares_per_month[busiest_month]

# Store results
results["flares_per_month"] = flares_per_month
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count

# Report the computed values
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
# Extract year from start_UTC and group by year
df['year'] = pd.to_datetime(df['start_UTC']).dt.year

# Count total flares and strong flares per year
flares_per_year = df.groupby('year').size().to_dict()
n_strong = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))].shape[0]

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year in flares_per_year:
    year_data = df[df['year'] == year]
    strong_count = year_data[year_data['goes_estimated_mean_class'].str.startswith(('M', 'X'))].shape[0]
    pct_strong_per_year[year] = strong_count / flares_per_year[year] * 100 if flares_per_year[year] > 0 else 0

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
monthly.plot(kind='line', marker='o', figsize=(12, 6), markerfacecolor='white', markersize=4)
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/flares_per_month_lineplot.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a bar plot of the Series `share` (index: year as text, values: percent of strong flares) for al
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
share = pd.Series(results['pct_strong_per_year'])
plt.bar(share.index, share.values, color='steelblue', edgecolor='black', linewidth=1.2)
plt.title('Share of Strong Flares by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 10)
plt.grid(axis='y', alpha=0.3)
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the distribution of flare classes (B, C, M, X) relates to the 4-10 keV X-ray count intensit
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define groups: strong flares (M or X) and others (B or C)
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Extract 4-10 keV counts for each group
strong_counts = strong_flares['4-10 keV']
other_counts = other_flares['4-10 keV']

# Create a Series with group names as index and values as median of 4-10 keV
medians = pd.Series({
    'Strong': strong_counts.median() if len(strong_counts) > 0 else 0,
    'Other': other_counts.median() if len(other_counts) > 0 else 0
})

# Create a Series with group names as index and values as count of flares
counts = pd.Series({
    'Strong': len(strong_flares),
    'Other': len(other_flares)
})

# Report the computed values
report("flare_class_vs_4_10_kev_medians", medians)
report("flare_class_vs_4_10_kev_counts", counts)

# Plot: boxplot of 4-10 keV counts by flare class group
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([strong_counts, other_counts], labels=['Strong (M/X)', 'Other (B/C)'], patch_artist=True)
plt.title('Distribution of 4-10 keV X-ray Counts by Flare Class')
plt.xlabel('Flare Class Group')
plt.ylabel('4-10 keV X-ray Counts')
plt.ylim(0, max(max(strong_counts), max(other_counts)) * 1.1 if len(strong_counts) > 0 and len(other_counts) > 0 else 10000)
plt.grid(True, axis='y', linestyle='--', alpha=0.7)
plt.savefig("/outputs/flare_class_vs_4_10_kev_boxplot.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Map the spatial distribution of flares across the solar disk as seen from Solar Orbiter, showing whe
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Select only the spatial coordinates
x_data = df['hpc_x_solo'].dropna()
y_data = df['hpc_y_solo'].dropna()

# If no data, skip
if len(x_data) == 0:
    pass  # removed: nothing computed in it
else:
    # Compute statistics on the original coordinates (absolute values for symmetry)
    x_abs = np.abs(x_data)
    y_abs = np.abs(y_data)
    
    # Combine all values for histogram (use the absolute values as they represent distance from center)
    values = np.concatenate([x_abs, y_abs])
    
    # Compute summary statistics for the original spatial values
    count = len(values)
    min_val = np.min(values)
    q1_val = np.percentile(values, 25)
    median_val = np.median(values)
    max_val = np.max(values)
    
    report("spatial_distribution_stats", {
        "count": count,
        "minimum": min_val,
        "quartiles": q1_val,
        "median": median_val,
        "maximum": max_val
    })

# Plot histogram of the absolute values of spatial coordinates (x and y)
plt.figure(figsize=(10, 6))
plt.hist(values, bins=50, edgecolor='black', alpha=0.7)
plt.title("Spatial Distribution of Flare Positions (|hpc_x_solo| and |hpc_y_solo|) from Solar Orbiter")
plt.xlabel("Distance from Solar Disk Center (arcseconds)")
plt.ylabel("Frequency")
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/spatial_distribution_histogram.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Determine whether the likelihood of observing strong flares (M/X-class) changes with Solar Orbiter’s
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: strong flares (M/X) and all other flares
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
other_flares = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Extract solo_position_AU_distance for both groups
strong_distances = strong_flares['solo_position_AU_distance']
other_distances = other_flares['solo_position_AU_distance']

# Create a Series with group names and median values
median_distances = pd.Series({
    'strong': strong_distances.median(),
    'other': other_distances.median()
})

# Create a Series with group names and count
count_series = pd.Series({
    'strong': len(strong_flares),
    'other': len(other_flares)
})

# Report the numbers
report("flare_count_by_group", count_series)
report("median_solo_distance_by_group", median_distances)

# Plot: one bar per group showing median distance
plt.figure(figsize=(10, 6))
plt.bar(median_distances.index, median_distances.values, color=['skyblue', 'lightcoral'])
plt.title('Median Solar Orbiter Distance from Sun by Flare Group')
plt.xlabel('Flare Group')
plt.ylabel('Median Distance (AU)')
plt.ylim(0, 1.1)
plt.tight_layout()
plt.savefig("/outputs/median_solo_distance_by_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median heliographic longitude (hgs_lon) for strong and non-strong flares separately, and
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Filter strong and non-strong flares
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
non_strong_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Compute median hgs_lon for each group
median_lon_strong = strong_flares['hgs_lon'].median()
median_lon_non_strong = non_strong_flares['hgs_lon'].median()

# Count flares in each group
count_strong = len(strong_flares)
count_non_strong = len(non_strong_flares)

# Create a Series with group names as index
result_series = pd.Series({
    'strong': [count_strong, median_lon_strong],
    'non-strong': [count_non_strong, median_lon_non_strong]
}, name="flare_group_summary")

report("median_hgs_lon_by_group", result_series)

# Plot distribution using box plots
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([strong_flares['hgs_lon'], non_strong_flares['hgs_lon']], 
                       labels=['Strong Flares', 'Non-Strong Flares'],
                       patch_artist=True)
plt.title('Distribution of Heliographic Longitude by Flare Strength')
plt.xlabel('Flare Strength')
plt.ylabel('Heliographic Longitude (degrees)')
plt.grid(True, axis='y', linestyle='--', alpha=0.7)

# Save the plot
plt.savefig("/outputs/hgs_lon_distribution_by_strength.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median hpc_x_solo (flare longitude) for strong and non-strong flares, stratified by Sola
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define the condition for strong flares
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by distance and is_strong
grouped = df.groupby(['solo_position_AU_distance', 'is_strong'])

# Compute median hpc_x_solo for each group
median_hpc_x_solo = grouped['hpc_x_solo'].median()

# Reset index to make it a DataFrame with proper structure
median_hpc_x_solo_df = median_hpc_x_solo.reset_index()

# Create a Series with group names as index (strong vs non-strong at each distance)
group_names = median_hpc_x_solo_df['is_strong'].map({True: 'strong', False: 'non-strong'})
median_hpc_x_solo_df['group'] = group_names
median_hpc_x_solo_df['solo_position_AU_distance'] = median_hpc_x_solo_df['solo_position_AU_distance'].round(3)

# Pivot to have one row per distance, with columns for strong and non-strong
pivot_data = median_hpc_x_solo_df.pivot_table(
    index='solo_position_AU_distance',
    columns='group',
    values='hpc_x_solo',
    aggfunc='median'
)

# Add count of flares per group per distance
flare_count = df.groupby(['solo_position_AU_distance', 'is_strong']).size().reset_index(name='count')
count_pivot = flare_count.pivot_table(
    index='solo_position_AU_distance',
    columns='is_strong',
    values='count',
    aggfunc='sum'
)

# Replace column names: True -> 'strong', False -> 'non-strong'
count_pivot.columns = [ 'strong' if col == True else 'non-strong' for col in count_pivot.columns]

# Combine median and count into a single result Series for reporting
result_series = pd.Series(dtype='object')
# Correctly build result_series with proper index and values
result_series = pd.Series({
    'median_hpc_x_solo': pivot_data.iloc[:, 0].dropna(),
    'count': count_pivot.iloc[:, 0].dropna()
}, name="combined")

# Report the computed values
report("median_hpc_x_solo_by_group_and_distance", pivot_data)
report("flare_count_by_group_and_distance", count_pivot)

# Plot
plt.figure(figsize=(10, 6))
ax = pivot_data.plot(kind='bar', figsize=(12, 6), width=0.5, alpha=0.8, color=['skyblue', 'lightcoral'])

plt.title("Median hpc_x_solo (flare longitude) by flare strength and Solar Orbiter distance")
plt.xlabel("Solar Orbiter Distance from Sun (AU)")
plt.ylabel("Median hpc_x_solo (arcseconds)")
plt.xticks(rotation=45)
plt.grid(axis='y', alpha=0.3)

# Add value labels on bars
for i, (distance, row) in enumerate(pivot_data.iterrows()):
    for j, (group, median) in enumerate(row.items()):
        if pd.notna(median):
            plt.text(i, median + 0.5, f'{median:.2f}', ha='center', va='bottom', fontsize=10)

plt.tight_layout()
plt.savefig("/outputs/median_hpc_x_solo_by_group_and_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
