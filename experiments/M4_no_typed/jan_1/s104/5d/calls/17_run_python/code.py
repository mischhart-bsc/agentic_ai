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
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Extract year and month from start_UTC
df['start_UTC'] = df['start_UTC'].str.replace('T', ' ').str.replace('Z', '')
df['date'] = pd.to_datetime(df['start_UTC'], format='%Y-%m-%dT%H:%M:%S.%f', errors='coerce')

# Extract year and month as strings
df['year_month'] = df['date'].dt.to_period('M').astype(str)

# Count flares per month
flares_per_month = df['year_month'].value_counts().to_dict()

# Total number of months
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
# Extract year from start_UTC to group by year
df['year'] = pd.to_datetime(df['start_UTC']).dt.year

# Count flares per year
flare_per_year = df.groupby('year').size().to_dict()

# Count strong flares (goes_estimated_mean_class starts with 'M' or 'X')
strong_condition = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
n_strong = strong_condition.sum()

# Calculate percentage of strong flares per year (in percent)
pct_strong_per_year = {}
for year in flare_per_year:
    year_flares = flare_per_year[year]
    strong_in_year = strong_condition[df['year'] == year].sum()
    pct_strong_per_year[year] = (strong_in_year / year_flares * 100) if year_flares > 0 else 0

# Store results
results["flares_per_year"] = flare_per_year
results["n_strong"] = n_strong
results["pct_strong_per_year"] = pct_strong_per_year

# Report computed values
report("n_strong", n_strong)
report("flares_per_year", flare_per_year)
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

# Check if the share increases from each year to the next (2022 to 2025)
for i in range(len(pct_values) - 1):
    if pct_values[i] >= pct_values[i + 1]:
        results["strong_share_increasing"] = False
        break
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a line plot of the Series `monthly` (index: month as text, values: number of flares) with a tic
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
monthly = pd.Series(results['flares_per_month'])
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue')
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/flares_per_month.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a bar plot of the Series `share` (index: year as text, values: percent of strong flares) for al
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
share = pd.Series(results['pct_strong_per_year'])
plt.bar(share.index, share.values, color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title('Share of Strong Flares by Year', fontsize=14, fontweight='bold', pad=20)
plt.xlabel('Year', fontsize=12, labelpad=10)
plt.ylabel('Percentage of Strong Flares', fontsize=12, labelpad=10)
plt.ylim(0, 100)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the distribution of flare strength (by GOES class) relates to the 4-10 keV X-ray counts, re
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define groups: strong flares (goes_estimated_mean_class starts with 'M' or 'X') and others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Select numeric column: 4-10 keV (int)
column_name = '4-10 keV'

# Group by is_strong and get median and count for each group
grouped_data = df.groupby('is_strong')[column_name].agg(['count', 'median'])

# Rename index for clarity
grouped_data.index = ['non-strong', 'strong']

# Create a bar plot for median values with counts
plt.figure(figsize=(10, 6))
median_values = grouped_data.loc[:, ('median')]
counts = grouped_data.loc[:, ('count')]

# Create bar chart with two bars: one for strong, one for non-strong
bars = plt.bar(['non-strong', 'strong'], median_values, color=['skyblue', 'lightcoral'], label='Median 4-10 keV counts')
plt.title('Median 4-10 keV Counts by Flare Strength Group')
plt.xlabel('Flare Strength Group')
plt.ylabel('Median 4-10 keV Counts')
plt.xticks(rotation=0)

# Add count labels on top of each bar
for i, count in enumerate(counts):
    plt.text(i, count + 100, f'{int(count)}', ha='center', va='bottom', fontsize=10, fontweight='bold')

# Save the plot
plt.savefig("/outputs/flare_strength_vs_4_10_kev_median.png")
plt.close()

# Report the series with group names as index: count and median
report("flare_strength_distribution", pd.DataFrame({
    'count': counts,
    'median': median_values
}).T)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Visualize the spatial distribution of flares as seen from Solar Orbiter, showing whether flares occu
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Select numeric columns for spatial distribution (hpc_x_solo and hpc_y_solo)
x_vals = df['hpc_x_solo'].dropna()
y_vals = df['hpc_y_solo'].dropna()

# Create a histogram of hpc_x_solo and hpc_y_solo using log scale if needed
plt.figure(figsize=(10, 8))

# Use log scale if values span several orders of magnitude
if x_vals.nunique() > 1000 or y_vals.nunique() > 1000:
    plt.hist(x_vals, bins=100, alpha=0.7, label='hpc_x_solo', density=True, log=True)
    plt.hist(y_vals, bins=100, alpha=0.7, label='hpc_y_solo', density=True, log=True)
else:
    plt.hist(x_vals, bins=100, alpha=0.7, label='hpc_x_solo')
    plt.hist(y_vals, bins=100, alpha=0.7, label='hpc_y_solo')

plt.title("Spatial Distribution of Flares as Seen from Solar Orbiter (Histogram)")
plt.xlabel("Position (arcseconds from disk center)")
plt.ylabel("Frequency")
plt.legend()
plt.grid(True, alpha=0.3)

# Report statistics for hpc_x_solo and hpc_y_solo
report("spatial_distribution_stats", {
    "count": len(x_vals),
    "min_x": x_vals.min(),
    "q1_x": x_vals.quantile(0.25),
    "median_x": x_vals.median(),
    "q3_x": x_vals.quantile(0.75),
    "max_x": x_vals.max(),
    "min_y": y_vals.min(),
    "q1_y": y_vals.quantile(0.25),
    "median_y": y_vals.median(),
    "q3_y": y_vals.quantile(0.75),
    "max_y": y_vals.max()
})

# Save the plot
plt.savefig("/outputs/spatial_distribution_histogram.png")
plt.close()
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

# Ensure both are numeric and handle any potential issues
flux = pd.to_numeric(flux, errors='coerce')
distance = pd.to_numeric(distance, errors='coerce')

# Remove rows with missing values in either column
mask = (pd.notna(flux)) & (pd.notna(distance))
flux = flux[mask]
distance = distance[mask]

# Compute the rank correlation between distance and flux
rank_corr = rank_correlation(distance, flux)

# Divide distance into 4 equal-sized groups using qcut
distance_groups = pd.qcut(distance, q=4, duplicates='drop', labels=False)

# Compute median flux in each group
median_flux_by_group = flux.groupby(distance_groups).median()

# Plot: scatter plot with log scale on flux axis
plt.figure(figsize=(10, 6))
plt.scatter(distance, flux, s=1, alpha=0.6, label='Flare data points')
plt.xscale('linear')
plt.yscale('log')
plt.title('Solar Orbiter Distance vs GOES Estimated Mean Flux (log scale)')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES Estimated Mean Flux (in W/m²/ster)')
plt.grid(True, which="both", ls="--", alpha=0.3)

# Add median flux values as markers
median_values = median_flux_by_group.values
group_labels = [f'Group {i}' for i in range(4)]
for i, (label, median_val) in enumerate(zip(group_labels, median_values)):
    plt.axhline(y=median_val, color='red', linestyle='--', linewidth=1, alpha=0.7)
    plt.text(0.05, 0.95 - i * 0.15, label, transform=plt.gca().transAxes, fontsize=10,
             verticalalignment='center', bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.8))

plt.savefig("/outputs/scatter_distance_flux.png")
plt.close()

# Report computed values
report("rank_correlation_distance_flux", rank_corr)
report("median_flux_by_distance_group", median_flux_by_group)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of heliographic longitude (hgs_lon) for each GOES class, to see if strong f
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter flares by GOES class to identify strong flares
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Compute median hgs_lon for each group
hgs_lon_median = pd.Series({
    'Strong Flares': strong_flares['hgs_lon'].dropna().median(),
    'Other Flares': other_flares['hgs_lon'].dropna().median()
})

# Compute count of flares in each group
hgs_lon_count = pd.Series({
    'Strong Flares': len(strong_flares),
    'Other Flares': len(other_flares)
})

# Plot: one bar per group for median hgs_lon
plt.figure(figsize=(10, 6))
plt.bar(hgs_lon_median.index, hgs_lon_median.values, color=['red', 'blue'])
plt.title('Median Heliographic Longitude of Flares by GOES Class Group')
plt.xlabel('Flare Group')
plt.ylabel('Median Heliographic Longitude (degrees)')
plt.ylim(-180, 180)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.savefig("/outputs/hgs_lon_median_by_group.png")
plt.close()

# Report the count and median values
report("hgs_lon_count", hgs_lon_count)
report("hgs_lon_median", hgs_lon_median)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the 4-10 keV emission intensity varies with flare position on the solar disk as seen fro
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the columns for position and emission
x_col = 'hpc_x_solo'
y_col = 'hpc_y_solo'
emission_col = '4-10 keV'

# Create a scatter plot with logarithmic y-axis for emission intensity
plt.figure(figsize=(10, 8))
scatter = plt.scatter(df[x_col], df[emission_col], s=1, alpha=0.6)

# Set logarithmic scale for emission intensity
plt.yscale('log')

# Labels and title
plt.title('4-10 keV Emission Intensity vs. Flare Position on Solar Disk (from Solar Orbiter)')
plt.xlabel('Flare Position (arcseconds) from Disk Center (X)')
plt.ylabel('4-10 keV Emission Intensity (log scale)')

# Compute rank correlation between position X and emission intensity
rank_corr = rank_correlation(df[x_col], df[emission_col])

# Divide data into 4 equal groups by X position using qcut
df_qcut = pd.qcut(df[x_col], q=4, duplicates='drop', labels=False)
emission_median_by_group = df[emission_col].groupby(df_qcut).median()

# Report the rank correlation and median emissions by quartile
report("rank_correlation_position_intensity", rank_corr)
report("median_emission_by_quartile", emission_median_by_group)

# Save the plot
plt.savefig("/outputs/scatter_emission_vs_position.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
