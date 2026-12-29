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
# Extract the year and month from start_UTC to create YYYY-MM keys
df['month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flares_per_month = df['month'].value_counts().to_dict()

# Total number of months
n_months = len(flares_per_month)

# Find the busiest month (max count)
busiest_month_count = max(flares_per_month.values())
busiest_month = None
for month, count in flares_per_month.items():
    if count == busiest_month_count:
        busiest_month = str(month)

# Store in results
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
results["flares_per_year"] = {}
results["n_strong"] = 0
results["pct_strong_per_year"] = {}

years = df["start_UTC"].dt.year.unique()
for year in years:
    year_mask = (df["start_UTC"].dt.year == year)
    total_flares = len(df[year_mask])
    results["flares_per_year"][year] = total_flares
    
    # Filter strong flares: goes_estimated_mean_class starts with 'M' or 'X'
    strong_mask = (df["goes_estimated_mean_class"].str.startswith("M")) | (df["goes_estimated_mean_class"].str.startswith("X"))
    strong_in_year = df[year_mask & strong_mask]
    strong_count = len(strong_in_year)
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
import matplotlib.pyplot as plt

# Create a line plot of monthly flares with ticks every 6 months
monthly = pd.Series(results['flares_per_month'])
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue', linewidth=2, markersize=4)

# Set x-axis ticks every 6 months
tick_months = [month for month in monthly.index if month[0:7] in ['2021', '2022', '2023', '2024', '2025', '2026']]
tick_labels = [month for month in tick_months]
plt.xticks(tick_labels, rotation=45)

# Set labels and title
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)', fontsize=14, pad=20)
plt.xlabel('Month', fontsize=12)
plt.ylabel('Number of Flares', fontsize=12)

# Improve layout and ensure readability
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/monthly_flares_trend.png")
plt.close()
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


# ---- Show how the distribution of flare strength (by GOES class) relates to the 4-10 keV X-ray count rate
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the two groups: strong flares (starts with M or X) and others
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
other_flares = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Extract the 4-10 keV count rate for each group
strong_counts = strong_flares['4-10 keV']
other_counts = other_flares['4-10 keV']

# Create a Series with group names as index and median 4-10 keV as values
median_counts = pd.Series({
    'strong': strong_counts.median() if len(strong_counts) > 0 else 0,
    'other': other_counts.median() if len(other_counts) > 0 else 0
})

# Create a Series with group names as index and count as values
n_flares = pd.Series({
    'strong': len(strong_flares),
    'other': len(other_flares)
})

# Create the box plot
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([strong_counts, other_counts], 
                       labels=['Strong Flares', 'Other Flares'],
                       patch_artist=True,
                       boxprops=dict(facecolor='lightblue'),
                       medianprops=dict(color='red'))

plt.title('Distribution of 4-10 keV X-ray Count Rate by Flare Strength Group')
plt.xlabel('Flare Strength Group')
plt.ylabel('4-10 keV X-ray Count Rate')
plt.grid(True, axis='y', linestyle='--', alpha=0.7)

# Save the plot
plt.savefig("/outputs/flare_strength_vs_4_10_keV.png")
plt.close()

# Report the numbers: count and median for each group
report("n_flares_per_group", n_flares)
report("median_4_10_keV_per_group", median_counts)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the distribution of flare longitudes on the Sun's disk between flares visible from Earth and
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter rows where the flare is visible from Earth
visible_flares = df[df['visible_from_earth'] == True]
not_visible_flares = df[df['visible_from_earth'] == False]

# Extract the hgs_lon values for each group
visible_lon = visible_flares['hgs_lon'].dropna()
not_visible_lon = not_visible_flares['hgs_lon'].dropna()

# Create a series for the median longitude per group
median_visible = visible_lon.median()
median_not_visible = not_visible_lon.median()

# Create a Series with group names as index
longitude_medians = pd.Series({
    'visible_from_earth': median_visible,
    'not_visible_from_earth': median_not_visible
})

# Create a Series with count per group
count_series = pd.Series({
    'visible_from_earth': len(visible_lon),
    'not_visible_from_earth': len(not_visible_lon)
})

# Plot: one bar per group (median longitude)
plt.figure(figsize=(10, 6))
plt.bar(['visible_from_earth', 'not_visible_from_earth'], 
        longitude_medians.values, 
        color=['skyblue', 'lightcoral'])
plt.title('Median Heliographic Longitude of Flares by Visibility from Earth')
plt.xlabel('Visibility from Earth')
plt.ylabel('Median Heliographic Longitude (degrees)')
plt.ylim(-180, 180)
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Save the plot
plt.savefig("/outputs/median_longitude_by_visibility.png")
plt.close()

# Report the counts and median longitudes
report("flare_count_by_visibility", count_series)
report("median_hgs_lon_by_visibility", longitude_medians)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the distance of Solar Orbiter from the Sun affects the estimated strength of flares, to 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Extract the relevant columns: goes_estimated_mean_flux (numeric) and solo_position_AU_distance (numeric)
flux = df['goes_estimated_mean_flux']
distance = df['solo_position_AU_distance']

# Compute the rank correlation between distance and flux
rank_corr = rank_correlation(distance, flux)

# Divide distance into 4 equal groups using quantiles (qcut)
distance_groups = pd.qcut(distance, q=4, duplicates='drop')

# Compute median flux in each of the 4 distance groups
median_flux_by_group = distance_groups.map(lambda x: flux[distance == x].median())

# Prepare the result for reporting
report("rank_correlation_distance_flux", rank_corr)
report("median_flux_by_distance_quartile", median_flux_by_group)

# Create scatter plot with logarithmic y-axis (flux)
plt.figure(figsize=(10, 6))
plt.scatter(distance, flux, s=1, alpha=0.6, label="Flare data points")
plt.yscale('log')
plt.title("Solar Orbiter Distance vs. Estimated GOES Flux (log scale)")
plt.xlabel("Solar Orbiter Distance from Sun (AU)")
plt.ylabel("GOES-Equivalent Mean Flux (log scale)")
plt.grid(True, which="both", ls="--", alpha=0.3)
plt.savefig("/outputs/scatter_distance_flux_log.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine whether strong flares (M/X class) occur more frequently at specific heliographic longitudes,
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define groups: strong flares (M/X) and all other flares
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
other_flares = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Extract heliographic longitude (only when available)
hgs_lon_strong = strong_flares['hgs_lon'].dropna()
hgs_lon_other = other_flares['hgs_lon'].dropna()

# Group by hgs_lon and compute median 4-10 keV for each group
median_4_10_kev_strong = hgs_lon_strong.groupby(hgs_lon_strong.index).agg({'4-10 keV': 'median'}).reset_index(name='median_4_10_kev')
median_4_10_kev_other = hgs_lon_other.groupby(hgs_lon_other.index).agg({'4-10 keV': 'median'}).reset_index(name='median_4_10_kev')

# Combine into a single Series with group names as index
grouped_data = pd.concat([
    pd.Series([len(strong_flares)], index=['strong']),
    pd.Series([len(other_flares)], index=['other'])
], axis=1).T

# Create a DataFrame with median 4-10 keV for each group, but only for non-empty longitudes
median_4_10_strong = strong_flares['4-10 keV'].dropna().median()
median_4_10_other = other_flares['4-10 keV'].dropna().median()

# Create a Series of medians for each group
median_series = pd.Series({
    'strong': median_4_10_strong,
    'other': median_4_10_other
})

# Prepare data for plotting
data_to_plot = pd.DataFrame({
    'group': ['strong', 'other'],
    'count': [len(strong_flares), len(other_flares)],
    'median_4_10_kev': [median_4_10_strong, median_4_10_other]
})

# Plot: bar chart for count and median
plt.figure(figsize=(10, 6))
bar_width = 0.35
index = range(len(data_to_plot))

# Count bars
plt.bar(index, data_to_plot['count'], bar_width, label='Number of flares', color='skyblue', edgecolor='black')
# Median 4-10 keV bars
plt.bar([i + bar_width for i in index], data_to_plot['median_4_10_kev'], bar_width, label='Median 4-10 keV', color='salmon', edgecolor='black')

plt.xlabel('Flare Group')
plt.ylabel('Value')
plt.title('Number of Flares and Median 4-10 keV Intensity by Flare Group')
plt.xticks([i + bar_width / 2 for i in index], ['Strong (M/X)', 'Other'])
plt.legend()
plt.grid(axis='y', alpha=0.3)

# Save the plot
plt.savefig("/outputs/flare_group_analysis.png")
plt.close()

# Report the computed values
report("flare_group_count", data_to_plot['count'])
report("flare_group_median_4_10_kev", median_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
