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
# Extract the start_UTC column and extract the year and month from it
df['year_month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flare_count_per_month = df['year_month'].value_counts().to_dict()

# Create the result dictionary
results["flares_per_month"] = flare_count_per_month
results["n_months"] = len(flare_count_per_month)
results["busiest_month"] = max(flare_count_per_month, key=flare_count_per_month.get)
results["busiest_month_count"] = flare_count_per_month[results["busiest_month"]]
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
    
    # Count strong flares (goes_estimated_mean_class starts with 'M' or 'X')
    strong_mask = (df["goes_estimated_mean_class"].str.startswith('M') | df["goes_estimated_mean_class"].str.startswith('X'))
    strong_in_year = (strong_mask & year_mask).sum()
    results["n_strong"] += strong_in_year
    results["pct_strong_per_year"][year] = (strong_in_year / total_flares) * 100 if total_flares > 0 else 0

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
for year in range(2022, 2026):
    current_pct = results["pct_strong_per_year"][f"{year}"]
    next_year = year + 1
    if next_year not in results["pct_strong_per_year"]:
        results["strong_share_increasing"] = False
        break
    next_pct = results["pct_strong_per_year"][f"{next_year}"]
    if current_pct >= next_pct:
        results["strong_share_increasing"] = False
        break
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a line plot of the Series `monthly` (index: month as text, values: number of flares) with a tic
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
monthly = pd.Series(results['flares_per_month'])
import matplotlib.pyplot as plt

# Create a line plot of monthly flares with ticks every 6 months
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue')

# Set x-axis ticks every 6 months
xticks = [month for month in monthly.index if month[0:7] in ['2021', '2022', '2023', '2024', '2025', '2026']]
plt.xticks(xticks, rotation=45)

# Labels and title
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')

# Ensure months are in chronological order and years are clear
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/monthly_flares_line_plot.png")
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
plt.ylim(0, 10)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.xticks(rotation=0, fontsize=10)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show the distribution of flare strength (by GOES class) and its relationship to the 4-10 keV X-ray c
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Extract the numeric columns
flux = df['goes_estimated_mean_flux']
xray_counts = df['4-10 keV']

# Create a scatter plot
plt.figure(figsize=(10, 8))
plt.scatter(flux, xray_counts, s=1, alpha=0.6, label='Flares')

# Use logarithmic scale for x-ray counts (4-10 keV) since it spans several orders of magnitude
plt.xscale('log')
plt.yscale('log')

# Set title and labels
plt.title('Distribution of Flare Strength vs. 4-10 keV X-ray Count Intensity')
plt.xlabel('GOES-estimated Mean Flux (log scale)')
plt.ylabel('4-10 keV X-ray Counts (log scale)')

# Compute rank correlation between the two columns
rank_corr = rank_correlation(flux, xray_counts)

# Divide the data into four equal groups based on flux using qcut
flux_groups = pd.qcut(flux, q=4, labels=False, duplicates='drop')

# Create a mapping from quartile to median x-ray counts, with quartile labels
quartile_labels = ['Q1', 'Q2', 'Q3', 'Q4']
median_xray_by_quartile = pd.Series(
    [xray_counts[flux_groups == i].median() for i in range(4)],
    index=quartile_labels
)

# Report the computed values
report("rank_correlation_flux_xray", rank_corr)
report("median_xray_counts_by_quartile", median_xray_by_quartile)

# Save the plot
plt.savefig("/outputs/flare_strength_vs_xray_counts.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the distribution of flare positions in the solar disk (as seen from Solar Orbiter) between f
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter rows based on visibility from Earth
visible_earth = df[df['visible_from_earth'] == True]
not_visible_earth = df[df['visible_from_earth'] == False]

# Extract hpc_x_solo for both groups
x_solo_visible = visible_earth['hpc_x_solo']
x_solo_not_visible = not_visible_earth['hpc_x_solo']

# Create a Series with group names as index and values as median of hpc_x_solo
median_x_solo = pd.Series({
    'visible_from_earth': x_solo_visible.median() if len(x_solo_visible) > 0 else None,
    'not_visible_from_earth': x_solo_not_visible.median() if len(x_solo_not_visible) > 0 else None
})

# Create a Series with group names as index and values as count of flares
count_x_solo = pd.Series({
    'visible_from_earth': len(x_solo_visible),
    'not_visible_from_earth': len(x_solo_not_visible)
})

# Plot: one bar per group for median hpc_x_solo, with counts as numbers on the same plot
plt.figure(figsize=(10, 6))
bar_width = 0.35
index = ['visible_from_earth', 'not_visible_from_earth']

# Bar plot for median hpc_x_solo
medians = median_x_solo.values
bars = plt.bar(index, medians, width=bar_width, label='Median hpc_x_solo (arcseconds)', color=['skyblue', 'lightcoral'])

# Add counts as text above bars
for i, count in enumerate(count_x_solo.values):
    plt.text(i, medians[i] + 0.5, f'{int(count)}', ha='center', va='bottom', fontsize=10, color='black')

plt.title('Distribution of Flare Positions (hpc_x_solo) by Visibility from Earth')
plt.xlabel('Visibility from Earth')
plt.ylabel('hpc_x_solo (arcseconds)')
plt.ylim(-4800, 4800)
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Save the plot
plt.savefig("/outputs/hpc_x_solo_by_visibility.png")
plt.close()

# Hand over the computed numbers
report("median_hpc_x_solo_by_visibility", median_x_solo)
report("count_hpc_x_solo_by_visibility", count_x_solo)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the distance of Solar Orbiter from the Sun affects the estimated strength of flares, to 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Select relevant columns
df_filtered = df.copy()

# Extract solar orbiter distance and goes_estimated_mean_flux
distance = df_filtered['solo_position_AU_distance']
flux = df_filtered['goes_estimated_mean_flux']

# Create a scatter plot with logarithmic y-axis
plt.figure(figsize=(10, 6))
plt.scatter(distance, flux, s=1, alpha=0.6, label='Flares')
plt.yscale('log')
plt.title('Solar Orbiter Distance vs. GOES-Equivalent Flux (log scale)')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES-Equivalent Flux (log scale)')
plt.grid(True, which="both", ls="--", alpha=0.3)

# Compute rank correlation
rank_corr = rank_correlation(distance, flux)

# Divide distance into 4 equal groups using qcut and get median flux in each group
distance_groups = pd.qcut(distance, q=4, labels=False)
flux_medians = flux.groupby(distance_groups).median()

# Report the computed values
report("rank_correlation_distance_flux", rank_corr)
report("median_flux_by_distance_groups", flux_medians)

# Save the plot
plt.savefig("/outputs/solar_orbiter_distance_vs_flux.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of flare classes by heliographic longitude to see if strong flares (M/X) cl
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Define the two groups: strong flares (M/X) and all other flares
strong_condition = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
strong_flares = df[strong_condition]
other_flares = df[~strong_condition]

# Extract heliographic longitude (hgs_lon) for both groups
hgs_lon_strong = strong_flares['hgs_lon'].dropna()
hgs_lon_other = other_flares['hgs_lon'].dropna()

# Compute median hgs_lon for each group
median_lon_strong = hgs_lon_strong.median()
median_lon_other = hgs_lon_other.median()

# Count number of flares in each group
n_strong = len(strong_flares)
n_other = len(other_flares)

# Create a Series with group names as index and values as median heliographic longitude
median_lon_series = pd.Series({
    'strong flares': median_lon_strong,
    'other flares': median_lon_other
})

# Create a Series with group names as index and values as count of flares
count_series = pd.Series({
    'strong flares': n_strong,
    'other flares': n_other
})

# Plot: one bar per group for median heliographic longitude
plt.figure(figsize=(10, 6))
bars = plt.bar(['strong flares', 'other flares'], 
               median_lon_series.values, 
               color=['skyblue', 'lightcoral'],
               alpha=0.8, edgecolor='black', linewidth=1.2)

# Labels and title
plt.title('Median Heliographic Longitude of Flare Groups', fontsize=14, pad=20)
plt.xlabel('Flare Group', fontsize=12)
plt.ylabel('Median Heliographic Longitude (degrees)', fontsize=12)

# Add value labels on top of bars
for i, bar in enumerate(bars):
    plt.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1,
             f'{median_lon_series.values[i]:.2f}',
             ha='center', va='bottom', fontsize=10, fontweight='bold')

# Adjust layout and save
plt.tight_layout()
plt.savefig("/outputs/median_hgs_lon_by_group.png")
plt.close()

# Report the computed Series
report("median_hgs_lon_by_group", median_lon_series)
report("count_by_group", count_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the 4-10 keV X-ray intensity varies with GOES class and Solar Orbiter's distance from th
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the two groups: strong flares (goes_estimated_mean_class starts with 'M' or 'X') and others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Select numeric column '4-10 keV' and group by is_strong
data = df[['4-10 keV', 'is_strong']].dropna()

# Group by is_strong and compute median of 4-10 keV and count of flares
grouped = data.groupby('is_strong')['4-10 keV'].agg(['median', 'count']).reset_index()

# Rename columns for clarity
grouped.columns = ['group', 'median_4_10_kev', 'count']

# Assign group names: 'strong' and 'other'
grouped['group'] = grouped['group'].map({True: 'strong', False: 'other'})

# Create a bar plot: one bar per group
plt.figure(figsize=(10, 6))
bars = plt.bar(grouped['group'], grouped['median_4_10_kev'], color=['red', 'blue'], alpha=0.8)
plt.title('Median 4-10 keV X-ray Intensity by Flare Strength Group')
plt.xlabel('Flare Group')
plt.ylabel('Median 4-10 keV Intensity')
plt.ylim(0, max(grouped['median_4_10_kev']) * 1.1)

# Add value labels on top of bars
for i, bar in enumerate(bars):
    height = bar.get_height()
    plt.text(bar.get_x() + bar.get_width()/2., height + 0.5,
             f'{grouped["median_4_10_kev"][i]:.1f}',
             ha='center', va='bottom', fontsize=10)

# Save the plot
plt.savefig("/outputs/median_4_10_kev_by_group.png")
plt.close()

# Report the computed Series with group names as index
report("median_4_10_kev_by_group", grouped[['group', 'median_4_10_kev']].set_index('group'))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
