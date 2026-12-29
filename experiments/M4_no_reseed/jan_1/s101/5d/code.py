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
# Extract the year and month from start_UTC to create YYYY-MM key
df['start_UTC'] = pd.to_datetime(df['start_UTC'])

# Create a dictionary to count flares per month
flares_per_month = df['start_UTC'].dt.to_period('M').value_counts().to_dict()

# Convert to dictionary with YYYY-MM keys
flares_per_month = {str(period): count for period, count in flares_per_month.items()}

# Number of months
n_months = len(flares_per_month)

# Find the busiest month
busiest_month = max(flares_per_month, key=flares_per_month.get)
busiest_month_count = flares_per_month[busiest_month]

# Store in results
results["flares_per_month"] = flares_per_month
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count

# Report the computed values
report("number of months", n_months)
report("busiest month", busiest_month)
report("count in busiest month", busiest_month_count)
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
df['year'] = df['start_UTC'].dt.year

# Total flares per year
yearly_flares = df.groupby('year').size()
results["flares_per_year"] = yearly_flares.to_dict()

# Filter strong flares: goes_estimated_mean_class starts with 'M' or 'X'
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Total strong flares
results["n_strong"] = len(strong_flares)

# Share of strong flares per year
yearly_flares_count = df.groupby('year').size()
yearly_strong_count = strong_flares.groupby('year').size()

# Compute percentage of strong flares per year (in percent)
pct_strong_per_year = {}
for year in yearly_flares_count.index:
    total = yearly_flares_count.loc[year]
    strong = yearly_strong_count.loc[year] if year in yearly_strong_count.index else 0
    pct = strong / total if total > 0 else 0
    pct_strong_per_year[year] = float(pct * 100)  # Convert to percent

results["pct_strong_per_year"] = pct_strong_per_year

# Report results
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
monthly = pd.Series(results['flares_per_month'])
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue')
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45, fontsize=10)
plt.tight_layout()
plt.savefig("/outputs/monthly_flares_tick_every_6_months.png")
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
plt.title('Share of Strong Flares by Year', fontsize=14, fontweight='bold', pad=20)
plt.xlabel('Year', fontsize=12, labelpad=10)
plt.ylabel('Percentage of Strong Flares', fontsize=12, labelpad=10)
plt.ylim(0, 10)  # Ensure the scale is visible and meaningful
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the median 4-10 keV count rate varies by the estimated GOES class of the flare, to reveal w
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define the two groups: strong flares (starts with M or X) and all others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Filter numeric column '4-10 keV' and group by is_strong
grouped = df.groupby('is_strong')['4-10 keV'].median()

# Count number of flares in each group
count_series = df.groupby('is_strong').size()

# Create a Series with group names as index: 'strong' and 'other'
group_names = ['strong', 'other']
median_series = pd.Series(
    [grouped.get(True), grouped.get(False)],
    index=group_names
)

# Create a Series with flare counts
count_series = pd.Series(
    [count_series.get(True), count_series.get(False)],
    index=group_names
)

# Prepare the report with the required structure
report("median_4_10_kev_by_group", pd.DataFrame({
    'flare_count': count_series,
    'median_4_10_kev': median_series
}))

# Plot: one bar per group (median 4-10 keV)
plt.figure(figsize=(8, 5))
bar_width = 0.4
index = range(len(group_names))
median_values = median_series.values

plt.bar(index, median_values, width=bar_width, label='Median 4-10 keV count rate', color=['red', 'blue'])
plt.xlabel('Flare Group')
plt.ylabel('Median 4-10 keV Count Rate')
plt.title('Median 4-10 keV Count Rate by Flare Strength Group')
plt.xticks(index, group_names)
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Save plot
plt.savefig("/outputs/median_4_10_kev_by_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the average GOES-equivalent flux of flares against Solar Orbiter's distance from the Sun to see
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Select relevant columns: goes_estimated_mean_flux and solo_position_AU_distance
df_filtered = df[['goes_estimated_mean_flux', 'solo_position_AU_distance']]

# Ensure we have valid numeric data
df_numeric = df_filtered.dropna()

# Create scatter plot
plt.figure(figsize=(10, 6))
plt.scatter(df_numeric['solo_position_AU_distance'], df_numeric['goes_estimated_mean_flux'], s=1, alpha=0.6)

# Use logarithmic scale for goes_estimated_mean_flux (spans several orders of magnitude)
plt.yscale('log')

# Labels and title
plt.title('Average GOES-equivalent Flux of Flares vs Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES-equivalent Flux (log scale)')

# Compute rank correlation
rank_corr = rank_correlation(df_numeric['solo_position_AU_distance'], df_numeric['goes_estimated_mean_flux'])

# Compute median of goes_estimated_mean_flux in four equally sized groups of solo_position_AU_distance
qcut_groups = pd.qcut(df_numeric['solo_position_AU_distance'], q=4, duplicates='drop')
median_flux_by_group = df_numeric['goes_estimated_mean_flux'].groupby(qcut_groups).median()

# Report the rank correlation and median flux by group
report("rank_correlation", rank_corr)
report("median_flux_by_distance_quartiles", median_flux_by_group)

# Save plot
plt.savefig("/outputs/flares_flux_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the distribution of flare positions (in arcseconds) on the Earth-facing side versus the far 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter flares by visibility from Earth (visible_from_earth is True or False)
earth_facing = df[df['visible_from_earth'] == True]
far_side = df[df['visible_from_earth'] == False]

# Extract hpc_x_solo (flare position in arcseconds from disk center) for both groups
earth_x = earth_facing['hpc_x_solo']
far_x = far_side['hpc_x_solo']

# Create a series for median and count per group
grouped_data = {
    'group': ['Earth-facing', 'Far-side'],
    'count': [len(earth_x), len(far_x)],
    'median_hpc_x': [earth_x.median() if len(earth_x) > 0 else 0, far_x.median() if len(far_x) > 0 else 0]
}

# Convert to DataFrame
series_data = pd.Series(grouped_data['median_hpc_x'], index=grouped_data['group'])
series_count = pd.Series(grouped_data['count'], index=grouped_data['group'])

# Plot: one bar per group for median hpc_x_solo
plt.figure(figsize=(10, 6))
bar_colors = ['skyblue', 'lightcoral']
plt.bar(grouped_data['group'], series_data, color=bar_colors, alpha=0.8)
plt.title('Median Flare Position (hpc_x_solo) by Side of the Sun')
plt.xlabel('Side of the Sun')
plt.ylabel('Median Position (arcseconds from disk center)')
plt.ylim(-5000, 5000)
plt.grid(axis='y', alpha=0.3)

# Save plot
plt.savefig("/outputs/flare_position_by_side.png")
plt.close()

# Report the computed numbers
report("median_hpc_x_per_side", series_data)
report("count_per_side", series_count)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the flare's position on the Sun (hpc_x_solo) varies with Solar Orbiter's distance from t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the columns for plotting
x_column = 'solo_position_AU_distance'
y_column = 'hpc_x_solo'

# Extract the relevant columns and ensure they are numeric
df_filtered = df[[x_column, y_column]].dropna()

# Compute rank correlation between the two columns
rank_corr = rank_correlation(df_filtered[x_column], df_filtered[y_column])

# Create quartile groups of x_column using qcut
quartiles = pd.qcut(df_filtered[x_column], q=4, labels=False)

# Compute median of y_column (hpc_x_solo) in each quartile group
median_by_quartile = df_filtered.groupby(quartiles)[y_column].median()

# Plot scatter plot with logarithmic y-axis
plt.figure(figsize=(10, 6))
plt.scatter(df_filtered[x_column], df_filtered[y_column], s=1, alpha=0.6, label='Flare positions')
plt.yscale('log')
plt.title('Flare Position (hpc_x_solo) vs Solar Orbiter Distance (AU)')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('hpc_x_solo (arcseconds)')
plt.grid(True, which="both", ls="--", alpha=0.3)

# Add median values as markers with a legend
median_values = median_by_quartile.values
quartile_labels = ['Q1', 'Q2', 'Q3', 'Q4']
for i, (label, median_val) in enumerate(zip(quartile_labels, median_values)):
    plt.axhline(y=median_val, color='red', linestyle='--', linewidth=1, alpha=0.7)
    plt.text(0.05, 0.95 - i * 0.15, f'Q{i+1}: {median_val:.2f}', 
             transform=plt.gca().transAxes, fontsize=10, 
             verticalalignment='center', bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.5))

plt.savefig("/outputs/flares_position_vs_distance.png")
plt.close()

# Report the rank correlation and median by quartile
report("rank_correlation_position_distance", rank_corr)
report("median_hpc_x_solo_by_quartile", median_by_quartile)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median heliographic latitude and longitude of strong flares (M/X class) and compare them
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: strong flares (M/X) and all other flares
strong_mask = df['goes_estimated_mean_class'].str.startswith(('M', 'X'))
all_flares = df

# Filter data for strong flares and all flares
strong_flares = df[strong_mask][['hgs_lat', 'hgs_lon']]
other_flares = df[~strong_mask][['hgs_lat', 'hgs_lon']]

# Compute median heliographic latitude and longitude for each group
median_strong = strong_flares[['hgs_lat', 'hgs_lon']].median()
median_other = other_flares[['hgs_lat', 'hgs_lon']].median()

# Create a DataFrame with the results
result_series = pd.Series({
    'strong_flares_count': len(strong_flares),
    'other_flares_count': len(other_flares),
    'median_lat_strong': median_strong['hgs_lat'],
    'median_lon_strong': median_strong['hgs_lon'],
    'median_lat_other': median_other['hgs_lat'],
    'median_lon_other': median_other['hgs_lon']
})

# Create a DataFrame for plotting: one bar per group, showing median values
plot_data = pd.DataFrame({
    'Group': ['Strong Flares', 'All Other Flares'],
    'Median Latitude': [median_strong['hgs_lat'], median_other['hgs_lat']],
    'Median Longitude': [median_strong['hgs_lon'], median_other['hgs_lon']]
})

# Plot with two bars per group (latitude and longitude)
fig, ax1 = plt.subplots(figsize=(10, 6))

# Latitude bar plot
ax1.bar(plot_data['Group'], plot_data['Median Latitude'], color=['skyblue', 'lightcoral'], label='Median Latitude', alpha=0.8)
ax1.set_xlabel('Group')
ax1.set_ylabel('Median Heliographic Latitude (degrees)')
ax1.set_title('Median Heliographic Latitude of Flares by Group')
ax1.grid(axis='y', alpha=0.3)
ax1.set_ylim(-90, 90)

# Second subplot for longitude
fig, ax2 = plt.subplots(figsize=(10, 6))
ax2.bar(plot_data['Group'], plot_data['Median Longitude'], color=['skyblue', 'lightcoral'], label='Median Longitude', alpha=0.8)
ax2.set_xlabel('Group')
ax2.set_ylabel('Median Heliographic Longitude (degrees)')
ax2.set_title('Median Heliographic Longitude of Flares by Group')
ax2.grid(axis='y', alpha=0.3)
ax2.set_ylim(-180, 180)

# Save plots
plt.savefig("/outputs/median_heliographic_latitude.png")
plt.savefig("/outputs/median_heliographic_longitude.png")

# Report the computed values
report("median_heliographic_lat_lon", result_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
