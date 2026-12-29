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
import pandas as pd

# Define the groups: strong flares (start with M or X) and all others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Select numeric columns for analysis (excluding text and datetime)
numeric_columns = [col for col in df.columns if df[col].dtype in ['int64', 'float64']]

# Filter out non-numeric columns and use only the relevant ones (e.g., 4-10 keV, etc.)
# We will analyze the distribution of flares by heliographic longitude
# Only use hgs_lon if it's not missing, and only for flares with valid position
valid_positions = df[df['hgs_lon'].notna()]

# Group by hgs_lon and is_strong, then compute count and median of numeric columns
# We'll pick one numeric column (e.g., 4-10 keV) to represent flare strength
column_to_use = '4-10 keV'

# Only use valid positions and numeric values
data_with_position = valid_positions[column_to_use].dropna()

# Create a group-wise distribution by hgs_lon
grouped = valid_positions.groupby(['is_strong', 'hgs_lon']).agg({
    column_to_use: ['count', 'median']
}).reset_index()

# Rename columns for clarity
grouped.columns = ['is_strong', 'hgs_lon', 'count', 'median']

# Pivot to have one bar per group (strong vs non-strong) and per longitude group
# We'll bin longitudes into ranges to avoid too many bars
bins = [-180, -90, 0, 90, 180]
labels = ['West', 'Center-West', 'Center-East', 'East']
grouped['hgs_lon_bin'] = pd.cut(grouped['hgs_lon'], bins=bins, labels=labels, duplicates='drop')

# Aggregate by bin and is_strong
aggregated = grouped.groupby(['is_strong', 'hgs_lon_bin']).agg({
    'count': 'sum',
    'median': 'mean'
}).reset_index()

# Create a clean Series with group names as index: ['strong', 'non-strong'] and bins as labels
group_names = ['strong', 'non-strong']
bin_labels = aggregated['hgs_lon_bin'].unique()

# Create a Series for counts and medians per group
count_series = aggregated.groupby('is_strong')['count'].sum()
median_series = aggregated.groupby('is_strong')['median'].mean()

# Create a DataFrame with the two groups
result_df = pd.DataFrame({
    'count': count_series,
    'median': median_series
}).T

# Convert to Series with group names as index
count_series = pd.Series(count_series, index=group_names)
median_series = pd.Series(median_series, index=group_names)

# Plot: one bar per group (strong vs non-strong) with count and median
plt.figure(figsize=(10, 6))
bar_width = 0.35
index = [0, 1]
x = [0, 1]

# Plot counts
ax = plt.subplot(111)
ax.bar(x, count_series, width=bar_width, label='Number of flares', color=['skyblue', 'lightcoral'], edgecolor='black')
ax2 = ax.twinx()
ax2.bar(x, median_series, width=bar_width, label='Median 4-10 keV (in counts)', color=['skyblue', 'lightcoral'], edgecolor='black', alpha=0.7)

ax.set_xlabel('Flare Group')
ax.set_ylabel('Number of Flares')
ax2.set_ylabel('Median 4-10 keV Flux (in counts)')
ax.set_xticks(x)
ax.set_xticklabels(['Strong Flares', 'All Other Flares'])
ax.set_title('Distribution of Flares by Group and Median 4-10 keV Flux')
ax.legend(loc='upper left')
ax2.legend(loc='upper right')

plt.tight_layout()
plt.savefig("/outputs/heliographic_longitude_analysis.png")
plt.close()

# Report the computed numbers
report("flare_distribution_by_group", count_series)
report("median_4_10_kev_by_group", median_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV intensity for strong flares (M/X-class) grouped by heliographic longitud
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Filter strong flares (goes_estimated_mean_class starts with 'M' or 'X')
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Filter all other flares
other_flares = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Group by heliographic longitude (hgs_lon), only for flares with valid longitude
strong_by_lon = strong_flares.dropna(subset=['hgs_lon']).groupby('hgs_lon')['4-10 keV'].median()
other_by_lon = other_flares.dropna(subset=['hgs_lon']).groupby('hgs_lon')['4-10 keV'].median()

# Create a combined Series with group names as index
# Group names: "strong" and "other"
median_intensity_by_group = pd.Series(
    {
        "strong": strong_by_lon,
        "other": other_by_lon
    }
)

# Create a DataFrame with the median values for each group
result_df = pd.DataFrame({
    "median_4_10_kev": [
        strong_by_lon.median() if not strong_by_lon.empty else np.nan,
        other_by_lon.median() if not other_by_lon.empty else np.nan
    ],
    "n_flares": [
        len(strong_by_lon),
        len(other_by_lon)
    ]
}, index=["strong", "other"])

# Plot: one box per group (we'll use a boxplot for median comparison)
plt.figure(figsize=(10, 6))
ax = plt.subplot(111)

# Create a list of group names
groups = ["strong", "other"]

# Plot boxplot for median 4-10 keV intensity
box_data = [strong_by_lon, other_by_lon]
labels = ["strong", "other"]

# Only plot non-empty groups
valid_groups = [g for g in groups if not (g == "strong" and strong_by_lon.empty) or (g == "other" and other_by_lon.empty)]
if valid_groups:
    bp = ax.boxplot(
        [strong_by_lon, other_by_lon],
        labels=labels,
        patch_artist=True,
        showfliers=False
    )
    ax.set_title("Median 4-10 keV Intensity by Heliographic Longitude Group")
    ax.set_ylabel("Median 4-10 keV Intensity")
    ax.set_xlabel("Flare Group (Strong or Other)")
    plt.xticks(rotation=45)
    
    # Save the plot
    plt.savefig("/outputs/median_4_10_kev_by_lon.png")
    plt.close()

# Report the computed values: median intensity and count per group
report("median_4_10_kev_by_lon", result_df)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the median 4-10 keV intensity of flares observed from Earth's viewpoint versus those not vis
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import matplotlib.pyplot as plt

# Define the groups: visibility and distance
df['visible_group'] = df['visible_from_earth'].map({True: 'visible', False: 'not_visible'})
df['distance_group'] = pd.cut(df['solo_position_AU_distance'], 
                              bins=[0.29, 0.5, 0.75, 1.015], 
                              labels=['0.29-0.5', '0.5-0.75', '0.75-1.015'], 
                              right=False)

# Create a pivot for median 4-10 keV by visibility and distance group
grouped = df.groupby(['visible_group', 'distance_group'])['4-10 keV'].median()

# Count number of flares per group
counts = df.groupby(['visible_group', 'distance_group']).size()

# Prepare the Series for report: group names as index, with median and count
series = pd.DataFrame({
    'median_4_10_kev': grouped,
    'n_flares': counts
}).reset_index()

# Ensure correct order of groups
order = ['visible', 'not_visible']
series = series.sort_values(by='visible_group')

# Plot: one bar per group (visible vs not visible) in each distance bin
plt.figure(figsize=(12, 6))
bar_width = 0.35
index = series['visible_group'].unique()
distance_labels = series['distance_group'].unique()

# Create a bar plot for median 4-10 keV
x = range(len(index))
bars = []
for i, group in enumerate(index):
    positions = [pos + i * bar_width for pos in x]
    medians = series[series['visible_group'] == group]['median_4_10_kev'].values
    counts_vals = series[series['visible_group'] == group]['n_flares'].values
    # Ensure medians and counts_vals have the same length as distance_labels
    medians = medians.reindex(distance_labels, fill_value=None)
    counts_vals = counts_vals.reindex(distance_labels, fill_value=None)
    # Filter out NaN values
    valid_indices = ~pd.isna(medians) & ~pd.isna(counts_vals)
    medians = medians[valid_indices]
    counts_vals = counts_vals[valid_indices]
    if len(medians) == 0:
        continue
    bars.append(plt.bar(positions, medians, width=bar_width, label=f'{group}'))
    
# Add count as text on bars
for i, group in enumerate(index):
    for j, dist in enumerate(distance_labels):
        idx = (series['visible_group'] == group) & (series['distance_group'] == dist)
        if idx.any():
            pos = x[i] + j * bar_width
            median_val = series[series['visible_group'] == group]['median_4_10_kev'].values[j]
            if pd.notna(median_val):
                plt.text(pos, median_val + 10, f'{counts_vals[j]}', ha='center', va='bottom', fontsize=8)

plt.title('Median 4-10 keV Intensity by Visibility and Solar Orbiter Distance')
plt.xlabel('Visibility and Distance Group')
plt.ylabel('Median 4-10 keV Intensity')
plt.xticks(ticks=[x[i] + bar_width/2 for i in range(len(index))], 
           labels=[f'{g} - {d}' for g in index for d in distance_labels], 
           rotation=45)
plt.legend(title='Visibility')
plt.tight_layout()
plt.savefig("/outputs/median_4_10_kev_by_visibility_distance.png")
plt.close()

# Report the Series with group names, median, and count
report("median_4_10_kev_by_visibility_distance", series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
