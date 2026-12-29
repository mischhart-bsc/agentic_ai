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
# Extract the month from start_UTC and count flares per month
df['month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flare_counts = df['month'].value_counts().to_dict()

# Create the result dictionary
results["flares_per_month"] = flare_counts
results["n_months"] = len(flare_counts)
results["busiest_month"] = max(flare_counts, key=flare_counts.get)
results["busiest_month_count"] = flare_counts[results["busiest_month"]]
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
    year_mask = df["start_UTC"].dt.year == year
    total_flares = len(df[year_mask])
    results["flares_per_year"][year] = total_flares
    
    # Filter strong flares: goes_estimated_mean_class starts with 'M' or 'X'
    strong_mask = (df["goes_estimated_mean_class"].str.startswith('M')) | (df["goes_estimated_mean_class"].str.startswith('X'))
    strong_in_year = df[year_mask & strong_mask]
    strong_count = len(strong_in_year)
    results["n_strong"] += strong_count
    results["pct_strong_per_year"][year] = (strong_count / total_flares) * 100 if total_flares > 0 else 0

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
pct_values = [results["pct_strong_per_year"][year] for year in years]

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
plt.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/monthly_flares.png")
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


# ---- Plot the distribution of flare strength (GOES class) against the 4-10 keV count rate to show how the
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the numeric column 'goes_estimated_mean_flux' and the 4-10 keV count rate
flux = df['goes_estimated_mean_flux']
four_to_ten_kev = df['4-10 keV']

# Compute rank correlation between the two
rank_corr = rank_correlation(flux, four_to_ten_kev)

# Create quartiles of 'goes_estimated_mean_flux' using qcut
quartiles = pd.qcut(flux, q=4, labels=False)

# Compute median of 4-10 keV in each quartile group
median_four_to_ten = four_to_ten_kev.groupby(quartiles).median()

# Plot scatter plot with log scale on the 4-10 keV axis
plt.figure(figsize=(10, 6))
plt.scatter(flux, four_to_ten_kev, s=1, alpha=0.6, label='Flare data points')
plt.xscale('log')
plt.yscale('log')
plt.title('Distribution of Flare Strength vs 4-10 keV Count Rate')
plt.xlabel('GOES Estimated Mean Flux (estimated)')
plt.ylabel('4-10 keV Count Rate (counts per second)')
plt.grid(True, which="both", ls="--", alpha=0.3)

# Add median values of 4-10 keV in each quartile group as markers
for i in range(4):
    median_val = median_four_to_ten.loc[i]
    if not pd.isna(median_val):
        plt.axhline(median_val, color='red', linestyle='--', alpha=0.7, linewidth=1.5)

# Save the plot
plt.savefig("/outputs/flare_strength_vs_4_10_kev.png")
plt.close()

# Report the rank correlation and median values
report("rank_correlation", rank_corr)
report("median_4_10_kev_by_quartile", median_four_to_ten)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the flare positions (X-axis) at different solar orbital distances to see if the distance fro
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the columns for solar orbital distance and flare position (X-axis)
distance_col = 'solo_position_AU_distance'
x_pos_col = 'hpc_x_solo'

# Ensure we use all rows of df
df_filtered = df.copy()

# Extract the two columns for plotting
distances = df_filtered[distance_col]
x_positions = df_filtered[x_pos_col]

# Create a scatter plot with logarithmic y-axis (x_positions)
plt.figure(figsize=(10, 6))
plt.scatter(distances, x_positions, s=1, alpha=0.6, label='Flare positions')

# Set logarithmic axis for x_positions (since it spans several orders of magnitude)
plt.yscale('log')

# Title and labels
plt.title('Flare Position (X-axis) vs Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('Flare Position (arcseconds from disk center)')

# Add median of x_positions in quartiles of distance
quartiles = pd.qcut(distances, q=4, duplicates='drop', labels=False)
median_x_by_quartile = x_positions.groupby(quartiles).median()

# Report the medians
report("median_x_positions_by_quartile_of_distance", median_x_by_quartile)

# Compute rank correlation between distance and x-position
rank_correlation_value = rank_correlation(distances, x_positions)
report("rank_correlation_distance_x_position", rank_correlation_value)

# Save the plot
plt.savefig("/outputs/flare_position_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of strong flares (M/X class) across different Solar Orbiter distances from 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter strong flares (GOES class starts with 'M' or 'X')
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
other_flares = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Extract solo_position_AU_distance for both groups
strong_distances = strong_flares['solo_position_AU_distance']
other_distances = other_flares['solo_position_AU_distance']

# Create a DataFrame with median and count for each group
distance_summary = pd.DataFrame({
    'group': ['strong', 'other'],
    'count': [len(strong_flares), len(other_flares)],
    'median_distance': [strong_distances.median(), other_distances.median()]
})

# Plot: boxplot of solo_position_AU_distance for both groups
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([strong_distances, other_distances], labels=['Strong Flares', 'Other Flares'], patch_artist=True)
plt.title('Distribution of Solar Orbiter Distance from Sun by Flare Strength')
plt.xlabel('Flare Strength Group')
plt.ylabel('Solar Orbiter Distance (AU)')
plt.grid(True, axis='y', alpha=0.3)

# Save the plot
plt.savefig("/outputs/flares_by_distance_boxplot.png")
plt.close()

# Report the summary statistics
report("distribution_of_distances_summary", distance_summary)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
