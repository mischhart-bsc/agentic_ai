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


# ---- Show how the distribution of flare strength (by GOES class) relates to the 4-10 keV X-ray count leve
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: strong flares (M or X) and others
strong_mask = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
group_names = ['strong', 'other']
groups = ['strong' if strong_mask.iloc[i] else 'other' for i in range(len(df))]

# Split data by group and compute median for each group
grouped_medians = df.groupby(groups)['4-10 keV'].median()

# Create a Series with group names as index and median values
median_series = pd.Series(
    [grouped_medians.get('strong', 0), grouped_medians.get('other', 0)],
    index=group_names
)

# Report the median values
report("median_4_10_kev_by_group", median_series)

# Create a bar plot
plt.figure(figsize=(10, 6))
plt.bar(group_names, grouped_medians, color=['red', 'blue'])
plt.title('Median 4-10 keV X-ray Count Level by Flare Strength Group')
plt.xlabel('Flare Strength Group')
plt.ylabel('Median 4-10 keV X-ray Count Level')
plt.ylim(0, max(grouped_medians) * 1.1)
plt.savefig("/outputs/median_4_10_kev_by_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the distribution of flares observed from Earth-facing versus non-Earth-facing sides of the S
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: observation side and Solar Orbiter's distance
# We stratify by both 'visible_from_earth' and 'solo_position_AU_distance'

# Group by visible_from_earth and solo_position_AU_distance
grouped = df.groupby(['visible_from_earth', 'solo_position_AU_distance'])

# We are interested in the count of flares and the median of a physical quantity
# Instead of using 4-10 keV (which is energy flux, not a raw physical quantity of flares), 
# we use the raw count of flares (which is what we are already counting) and the median of a valid energy channel
# But the job asks for the distribution of flares, so we focus on count and median of a reasonable energy channel
# We use '4-10 keV' as a proxy for flare intensity, but only if it's valid (non-zero, not missing)

# Filter out any rows where 4-10 keV is NaN or zero (to avoid noise)
valid_data = df.dropna(subset=['4-10 keV']).copy()

# Group by the two categorical variables
grouped_stats = grouped.agg({
    '4-10 keV': ['count', 'median']
})

# Rename and reshape for clarity
grouped_stats.columns = ['count', 'median_4_10_keV']
grouped_stats = grouped_stats.reset_index()

# Ensure we have valid data: if count is zero, skip
grouped_stats = grouped_stats[grouped_stats['count'] > 0]

# Create group names
group_names = grouped_stats['visible_from_earth'].astype(str) + "_" + grouped_stats['solo_position_AU_distance'].astype(str)

# Set index to group names
grouped_stats.index = group_names

# Prepare data for plotting
# We will create a bar plot with one bar per group: count and median_4_10_keV
# We only plot groups with at least one flare

# Plot: one bar per group for count and median_4_10_keV
plt.figure(figsize=(14, 8))

# Bar positions
x_pos = range(len(grouped_stats))

# Count bar
plt.bar(x_pos, grouped_stats['count'], width=0.4, label='Number of Flares', alpha=0.8)

# Median bar (shifted)
plt.bar([p + 0.4 for p in x_pos], grouped_stats['median_4_10_keV'], width=0.4, label='Median 4-10 keV (keV)', alpha=0.8)

plt.xlabel('Observation Group (visible_from_earth + solo_position_AU_distance)')
plt.ylabel('Value')
plt.title('Distribution of Flares by Observation Geometry and Solar Orbiter Distance')
plt.xticks([p + 0.2 for p in x_pos], [f"{row['visible_from_earth']}_{row['solo_position_AU_distance']:.2f}" for _, row in grouped_stats.iterrows()], rotation=45, ha='right')
plt.legend()

# Save the plot
plt.savefig("/outputs/flare_distribution_by_observation_geometry.png")
plt.close()

# Report the computed series
report("flare_count_and_median_4_10_keV", grouped_stats[['count', 'median_4_10_keV']])
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine the distribution of flare occurrences by heliographic longitude, and identify whether certai
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: strong flares (starts with M or X) and all other flares
strong_mask = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
other_mask = ~strong_mask

# Select numeric columns for analysis (only use those with numeric dtype)
numeric_columns = [col for col in df.columns if df[col].dtype in ['int64', 'float64']]

# Filter out columns that are not relevant to heliographic longitude or flare strength
# We focus on hgs_lon as it's the key variable for heliographic longitude
hgs_lon_data = df['hgs_lon'].dropna()

# Create a Series for the distribution of hgs_lon for each group
strong_hgs_lon = hgs_lon_data[strong_mask]
other_hgs_lon = hgs_lon_data[other_mask]

# Count number of flares in each group
n_strong = len(strong_hgs_lon)
n_other = len(other_hgs_lon)

# Compute median of hgs_lon for each group
median_strong = strong_hgs_lon.median()
median_other = other_hgs_lon.median()

# Create a DataFrame with the required numbers
distribution_series = pd.Series({
    "group": ["strong flares", "other flares"],
    "count": [n_strong, n_other],
    "median_hgs_lon": [median_strong, median_other]
})

# Plot: one bar per group for count, one box per group for median hgs_lon
fig, ax1 = plt.subplots(figsize=(10, 6))

# Bar plot for count
ax1.bar(distribution_series.index, distribution_series['count'], color=['skyblue', 'lightcoral'], edgecolor='black', label='Number of flares')
ax1.set_title('Distribution of Flare Occurrences by Heliographic Longitude (Grouped by Flare Strength)')
ax1.set_xlabel('Flare Group')
ax1.set_ylabel('Number of Flares')
ax1.grid(axis='y', linestyle='--', alpha=0.7)

# Add text annotations for count
for i, v in enumerate(distribution_series['count']):
    ax1.text(i, v + 0.5, str(int(v)), ha='center', va='bottom', fontsize=10, fontweight='bold')

# Create a second subplot for median hgs_lon (box plot)
fig, ax2 = plt.subplots(figsize=(10, 6))

# Use boxplot to show median and distribution
ax2.boxplot([strong_hgs_lon, other_hgs_lon], labels=["Strong Flares", "Other Flares"], patch_artist=True)
ax2.set_title('Median Heliographic Longitude by Flare Strength Group')
ax2.set_xlabel('Flare Group')
ax2.set_ylabel('Heliographic Longitude (degrees)')
ax2.grid(axis='y', linestyle='--', alpha=0.7)

# Save the plots
plt.savefig("/outputs/hgs_lon_distribution.png")
plt.savefig("/outputs/median_hgs_lon_by_group.png")

# Report the computed series
report("distribution_of_flares_by_hgs_lon", distribution_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
