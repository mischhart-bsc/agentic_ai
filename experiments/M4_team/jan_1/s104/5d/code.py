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
monthly = pd.Series(results['flares_per_month'])
import matplotlib.pyplot as plt

# Create a line plot of monthly flares with ticks every 6 months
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
plt.savefig("/outputs/monthly_flares_lineplot.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a bar plot of the Series `share` (index: year as text, values: percent of strong flares) for al
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
share = pd.Series(results['pct_strong_per_year'])
plt.figure(figsize=(10, 6))
share.plot(kind='bar', color='skyblue', edgecolor='black', linewidth=1.2)
plt.title('Share of Strong Flares by Year', fontsize=14, fontweight='bold', pad=20)
plt.xlabel('Year', fontsize=12, labelpad=10)
plt.ylabel('Percentage of Strong Flares', fontsize=12, labelpad=10)
plt.ylim(0, 10)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.xticks(rotation=0, ha='center')
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the median 4-10 keV count rate varies by the estimated GOES class of the flare, to reveal w
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: strong flares (M or X) and all others
strong_mask = df['goes_estimated_mean_class'].str.startswith(('M', 'X'))
other_mask = ~strong_mask

# Extract 4-10 keV counts for each group
strong_4_10 = df.loc[strong_mask, '4-10 keV']
other_4_10 = df.loc[other_mask, '4-10 keV']

# Compute median 4-10 keV for each group
medians = pd.Series({
    'strong': strong_4_10.median(),
    'other': other_4_10.median()
})

# Count number of flares in each group
counts = pd.Series({
    'strong': len(strong_4_10),
    'other': len(other_4_10)
})

# Create a DataFrame with the results
result_series = pd.DataFrame({
    'count': counts,
    'median_4_10_keV': medians
}).T

# Plot: boxplot for median 4-10 keV by group
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([
    strong_4_10,
    other_4_10
], labels=['Strong flares (M/X)', 'Other flares'], patch_artist=True)

plt.title('Median 4-10 keV Count Rate by GOES Class Group')
plt.xlabel('GOES Class Group')
plt.ylabel('Median 4-10 keV Count Rate')
plt.grid(axis='y', alpha=0.3)

# Save the plot
plt.savefig("/outputs/median_4_10_keV_by_class.png")
plt.close()

# Hand over the computed numbers
report("median_4_10_keV_by_group", result_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the average GOES-equivalent flux against Solar Orbiter's distance from the Sun to see if observ
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import matplotlib.pyplot as plt

# Define the columns
distance_col = 'solo_position_AU_distance'
flux_col = 'goes_estimated_mean_flux'

# Filter out rows where flux is missing or zero (to avoid issues with log scale)
df_filtered = df.dropna(subset=[flux_col])

# Ensure distance is not zero or negative
df_filtered = df_filtered[df_filtered[distance_col] > 0]

# Create quartile groups for distance (using qcut to split into 4 equal groups)
qcut_groups = pd.qcut(df_filtered[distance_col], q=4, duplicates='drop', labels=False)

# Use median of flux within each group
flux_by_group = df_filtered.groupby(qcut_groups)[flux_col].median()

# Create a scatter plot with log scale on the y-axis
plt.figure(figsize=(10, 6))
plt.scatter(df_filtered[distance_col], df_filtered[flux_col], s=1, alpha=0.6, label="Flare data points")

# Log scale for flux (since it spans several orders of magnitude)
plt.yscale('log')

# Labels and title
plt.title("Average GOES-equivalent flux vs Solar Orbiter's distance from the Sun")
plt.xlabel("Solar Orbiter's distance from the Sun (AU)")
plt.ylabel("GOES-equivalent flux (log scale)")

# Add median values for each quartile group as horizontal lines
for i, (group, median_flux) in enumerate(flux_by_group.items()):
    plt.axhline(y=median_flux, color='red', linestyle='--', linewidth=1, label=f'Group {i+1} median' if i == 0 else "")

# Show only one legend (the one for the data points and the median lines)
plt.legend(loc='upper right')

# Save the plot
plt.savefig("/outputs/flux_vs_distance.png")

# Report the median flux in each group
report("median_flux_by_quartile", flux_by_group)

# Compute and report the rank correlation between distance and flux
rank_corr_value = rank_correlation(df[distance_col], df[flux_col])
report("rank_correlation", rank_corr_value)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of flare strength across different heliographic longitudes, stratified by S
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the columns to use
flux_col = 'goes_estimated_mean_flux'
lon_col = 'hgs_lon'
dist_col = 'solo_position_AU_distance'

# Filter valid data: only rows with valid longitude and distance
valid_mask = (df[lon_col].notna()) & (df[dist_col].notna()) & (df[flux_col] > 0)

# Subset the data
subset = df[valid_mask].copy()

# Ensure we have valid data
if subset.empty:
    raise ValueError("No valid data found for plotting")

# Create scatter plot
plt.figure(figsize=(10, 8))
scatter = plt.scatter(
    subset[lon_col], 
    subset[flux_col], 
    s=1, 
    alpha=0.6, 
    c=subset[dist_col], 
    cmap='viridis', 
    edgecolors='none'
)

# Set logarithmic y-axis for flux (goes_estimated_mean_flux)
plt.yscale('log')

# Labels and title
plt.title('Distribution of Flare Flux by Heliographic Longitude and Solar Orbiter Distance')
plt.xlabel('Heliographic Longitude (degrees)')
plt.ylabel('GOES-Equivalent Flux (log scale)')

# Add colorbar for distance
cbar = plt.colorbar(scatter)
cbar.set_label('Solar Orbiter Distance (AU)')

# Compute rank correlation between longitude and flux
rank_corr = rank_correlation(subset[lon_col], subset[flux_col])

# Divide the flux into four equal groups using qcut
flux_groups = pd.qcut(subset[flux_col], q=4, labels=False, duplicates='drop')

# Compute median flux in each group
median_flux_per_group = subset.groupby(flux_groups)[flux_col].median()

# Report the median flux in four groups
report("median_flux_by_quartile", median_flux_per_group)

# Save the plot
plt.savefig("/outputs/flare_flux_by_longitude_and_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the median 4-10 keV count rate for flares with and without the protective attenuator inserte
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the groups: strong flares (goes_estimated_mean_class starts with 'M' or 'X') and all other flares
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by is_strong and extract median 4-10 keV count rate
median_4to10_kev = df.groupby('is_strong')['4-10 keV'].median()

# Count number of flares in each group
group_counts = df.groupby('is_strong').size()

# Create a Series with group names as index: 'strong' and 'non-strong'
group_names = ['strong', 'non-strong']
group_data = pd.Series({
    'strong': {
        'count': group_counts.get(True, 0),
        'median_4to10_kev': median_4to10_kev.get(True, 0)
    },
    'non-strong': {
        'count': group_counts.get(False, 0),
        'median_4to10_kev': median_4to10_kev.get(False, 0)
    }
})

# Prepare the output for report
report("median_4to10_kev_by_group", group_data)

# Plot: one bar per group showing median 4-10 keV
plt.figure(figsize=(10, 6))
bars = plt.bar(group_names, [group_data.loc[group]['median_4to10_kev'] for group in group_names], 
               color=['skyblue', 'lightcoral'], edgecolor='black', linewidth=1.2)

# Add counts on top of bars
for i, group in enumerate(group_names):
    plt.text(i, bars[i].get_height() + 50, f"{group_data.loc[group]['count']}", 
             ha='center', va='bottom', fontsize=11, fontweight='bold')

plt.title('Median 4-10 keV Count Rate by Flare Strength Group')
plt.xlabel('Flare Group')
plt.ylabel('Median 4-10 keV Count Rate (counts per second)')
plt.ylim(0, max([group_data.loc[group]['median_4to10_kev'] for group in group_names]) + 500)

# Save plot
plt.savefig("/outputs/median_4to10_kev_by_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV count rate for strong flares (M/X class) grouped by Solar Orbiter's dist
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter strong flares (goes_estimated_mean_class starts with 'M' or 'X')
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
non_strong_flares = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Group by solo_position_AU_distance and compute median 4-10 keV count rate for each group
strong_grouped = strong_flares.groupby('solo_position_AU_distance')['4-10 keV'].median()
non_strong_grouped = non_strong_flares.groupby('solo_position_AU_distance')['4-10 keV'].median()

# Combine into a single DataFrame with distance as index and two columns (strong and non_strong)
result_df = pd.DataFrame({
    'strong_median_4_10_kev': strong_grouped,
    'non_strong_median_4_10_kev': non_strong_grouped
}, index=strong_grouped.index)

# Create a Series for reporting: number of flares per group and median count rate per distance bin
n_flares_per_group = pd.Series({
    'strong': len(strong_flares),
    'non_strong': len(non_strong_flares)
})

# The median count rate per distance bin for each group
median_4_10_kev_per_distance = pd.concat({
    'strong': strong_grouped,
    'non_strong': non_strong_grouped
}, axis=1)

# Plot: one boxplot per group, showing median 4-10 keV count rate by distance
plt.figure(figsize=(12, 6))
ax = plt.subplot()
ax.boxplot([strong_grouped, non_strong_grouped], labels=['Strong Flares', 'Non-Strong Flares'], patch_artist=True)
ax.set_title('Median 4-10 keV Count Rate by Solar Orbiter Distance from Sun')
ax.set_xlabel('Solar Orbiter Distance from Sun (AU)')
ax.set_ylabel('Median 4-10 keV Count Rate')
ax.set_xticklabels(['Strong Flares', 'Non-Strong Flares'])
plt.savefig("/outputs/median_4_10_kev_by_distance.png")
plt.close()

# Report the results: number of flares and median count rate per distance bin
report("median_4_10_kev_by_distance", median_4_10_kev_per_distance)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
