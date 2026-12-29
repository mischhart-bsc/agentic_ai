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
df['year'] = df['start_UTC'].dt.year

# Count total flares per year
yearly_count = df.groupby('year').size()
results["flares_per_year"] = yearly_count.to_dict()

# Filter strong flares (goes_estimated_mean_class starts with 'M' or 'X')
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Count strong flares per year
strong_yearly = strong_flares.groupby('year').size()
results["n_strong"] = strong_yearly.sum()

# Calculate percentage of strong flares per year
for year in yearly_count.index:
    total_count = yearly_count.loc[year]
    strong_count = strong_yearly.get(year, 0)
    results["pct_strong_per_year"][year] = (strong_count / total_count) * 100 if total_count > 0 else 0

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


# ---- Show how the distribution of flare classes (strong vs. weak) correlates with the 4-10 keV X-ray coun
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter flares based on goes_estimated_mean_class starting with 'M' or 'X'
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
weak_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Extract 4-10 keV counts for each group
strong_counts = strong_flares['4-10 keV']
weak_counts = weak_flares['4-10 keV']

# Compute median 4-10 keV for each group
median_strong = strong_counts.median() if len(strong_counts) > 0 else 0
median_weak = weak_counts.median() if len(weak_counts) > 0 else 0

# Create a Series with group names as index and medians as values
median_series = pd.Series({
    'strong': median_strong,
    'weak': median_weak
})

# Report the median values
report("median_4_10_kev_by_group", median_series)

# Create a boxplot for 4-10 keV intensity by flare strength group
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([
    strong_counts if len(strong_counts) > 0 else [0],
    weak_counts if len(weak_counts) > 0 else [0]
], labels=['strong', 'weak'], patch_artist=True)

plt.title('Distribution of 4-10 keV X-ray Count Intensity by Flare Strength')
plt.xlabel('Flare Strength Group')
plt.ylabel('4-10 keV X-ray Count Intensity')
plt.grid(True, axis='y', alpha=0.3)

# Save the plot
plt.savefig("/outputs/4_10_kev_intensity_by_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the average flare X-position (hpc_x_solo) by Solar Orbiter's distance from the Sun, to explore 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Select numeric columns for plotting
x_pos = df['hpc_x_solo']
distance = df['solo_position_AU_distance']

# Ensure we only use rows where both columns have valid numeric values
mask = (pd.notna(x_pos)) & (pd.notna(distance))
x_pos = x_pos[mask]
distance = distance[mask]

# Create scatter plot
plt.figure(figsize=(10, 6))
plt.scatter(distance, x_pos, s=1, alpha=0.6, label='Flare X-position')

# Use logarithmic scale for distance (it spans several orders of magnitude)
plt.xscale('log')

# Labels and title
plt.title('Average Flare X-Position (hpc_x_solo) by Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance from Sun (AU) - Log Scale')
plt.ylabel('Flare X-Position (arcseconds)')

# Add median of x_pos in 4 equal groups of distance
distance_groups = pd.qcut(distance, q=4, labels=False)
x_pos_median_by_group = x_pos.groupby(distance_groups).median()

# Report the median values
report("median_x_pos_by_distance_quartile", x_pos_median_by_group)

# Compute rank correlation between distance and x_pos
rank_corr = rank_correlation(distance, x_pos)
report("rank_correlation_distance_x_pos", rank_corr)

# Save the plot
plt.savefig("/outputs/flare_position_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of strong flares (M- and X-class) across different Solar Orbiter distances 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter strong flares (GOES class starts with M or X)
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Get the solo_position_AU_distance for all flares (both strong and non-strong)
distance_col = 'solo_position_AU_distance'

# Group by distance and compute median of distance for each group
strong_distances = strong_flares[distance_col]
other_distances = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))][distance_col]

# Compute median values for each group
medians = pd.Series({
    'strong': strong_distances.median(),
    'other': other_distances.median()
})

# Compute count of flares in each group
counts = pd.Series({
    'strong': len(strong_flares),
    'other': len(df) - len(strong_flares)
})

# Create a DataFrame for plotting
data_for_plot = pd.DataFrame({
    'group': ['strong', 'other'],
    'count': counts,
    'median_distance': medians
})

# Plot: one bar per group for count and median
plt.figure(figsize=(10, 6))
bar_width = 0.35
index = range(len(data_for_plot))

# Bar plot for counts
plt.bar(index, data_for_plot['count'], bar_width, label='Number of flares', color='skyblue', edgecolor='black')
# Bar plot for median distance
plt.bar([i + bar_width for i in index], data_for_plot['median_distance'], bar_width, label='Median distance (AU)', color='salmon', edgecolor='black')

plt.xlabel('Flare Group')
plt.ylabel('Value')
plt.title('Distribution of Strong Flares vs. All Flares by Solar Orbiter Distance')
plt.xticks([i + bar_width/2 for i in index], ['Strong Flares (M/X)', 'Other Flares'])
plt.legend()
plt.tight_layout()

# Save plot
plt.savefig("/outputs/flare_distribution_by_distance.png")
plt.close()

# Report the computed values
report("flare_counts_by_group", counts)
report("median_distance_by_group", medians)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine whether strong flares occur more frequently at specific heliographic longitudes or positions
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Select relevant columns for plotting: heliographic longitude (hgs_lon) and solar orbiter distance (solo_position_AU_distance)
# Use hgs_lon as the first column, solo_position_AU_distance as the second column
# We will use a logarithmic scale for solo_position_AU_distance since it spans several orders of magnitude

# Create scatter plot
plt.figure(figsize=(10, 6))
plt.scatter(df['hgs_lon'], df['solo_position_AU_distance'], s=1, alpha=0.6, label='Flare positions')

# Set logarithmic scale for distance (solo_position_AU_distance)
plt.xscale('linear')
plt.yscale('log')

# Title and labels
plt.title('Heliographic Longitude vs Solar Orbiter Distance (Log Scale)')
plt.xlabel('Heliographic Longitude (degrees)')
plt.ylabel('Solar Orbiter Distance from Sun (AU) - Log Scale')

# Compute rank correlation between hgs_lon and solo_position_AU_distance
rank_corr = rank_correlation(df['hgs_lon'], df['solo_position_AU_distance'])

# Divide the hgs_lon values into 4 equal groups using qcut and compute median of solo_position_AU_distance in each group
qcut_groups = pd.qcut(df['hgs_lon'], q=4, duplicates='drop')
median_distance_by_group = df.groupby(qcut_groups).agg({'solo_position_AU_distance': 'median'}).reset_index()
median_distance_by_group.columns = ['hgs_lon_group', 'median_distance']

# Report the rank correlation and the median distances in the four groups
report("rank_correlation_hgs_lon_distance", rank_corr)
report("median_distance_by_hgs_lon_group", median_distance_by_group)

# Save the plot
plt.savefig("/outputs/hgs_lon_vs_distance_log.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median GOES-estimated flux for strong flares grouped by heliographic longitude, and plot
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Filter strong flares: those with goes_estimated_mean_class starting with 'M' or 'X'
df_strong = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Extract heliographic longitude (hgs_lon) and GOES-estimated mean flux (goes_estimated_mean_flux)
# Drop rows where hgs_lon is missing or NaN
df_strong_valid = df_strong.dropna(subset=['hgs_lon', 'goes_estimated_mean_flux'])

# Group by heliographic longitude bins (4 equally sized groups)
longitude_bins = pd.qcut(df_strong_valid['hgs_lon'], q=4, duplicates='drop')

# Compute median GOES-estimated flux for strong flares in each longitude group
median_flux_by_bin = df_strong_valid.groupby(longitude_bins)['goes_estimated_mean_flux'].median()

# Create scatter plot: all strong flares with small points, log scale for flux
plt.figure(figsize=(10, 6))
plt.scatter(df_strong_valid['hgs_lon'], df_strong_valid['goes_estimated_mean_flux'], s=2, alpha=0.6, label='Strong flares')
plt.xscale('linear')
plt.yscale('log')
plt.title('Distribution of Strong Flares by Heliographic Longitude (Log Scale)')
plt.xlabel('Heliographic Longitude (degrees)')
plt.ylabel('Median GOES-estimated Flux (log scale)')
plt.grid(True, which="both", ls="--", alpha=0.3)

# Compute rank correlation between hgs_lon and goes_estimated_mean_flux
rank_corr = rank_correlation(df_strong_valid['hgs_lon'], df_strong_valid['goes_estimated_mean_flux'])

# Report the median flux in four groups
report("median_flux_by_longitude_group", median_flux_by_bin)

# Save plot
plt.savefig("/outputs/median_flux_by_longitude.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
