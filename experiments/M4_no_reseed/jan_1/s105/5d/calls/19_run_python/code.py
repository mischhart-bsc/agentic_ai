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
# Extract the year and month from start_UTC to form YYYY-MM
df['year_month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flare_counts = df['year_month'].value_counts().to_dict()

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
    year_data = df[df["start_UTC"].dt.year == year]
    total_flares = len(year_data)
    results["flares_per_year"][year] = total_flares
    
    # Filter strong flares (goes_estimated_mean_class starts with 'M' or 'X')
    strong_flares = year_data[year_data["goes_estimated_mean_class"].str.startswith("M") | year_data["goes_estimated_mean_class"].str.startswith("X")]
    n_strong = len(strong_flares)
    results["n_strong"] += n_strong
    if total_flares > 0:
        pct_strong = n_strong / total_flares * 100
        results["pct_strong_per_year"][year] = pct_strong
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Decide from results["pct_strong_per_year"] whether the share of strong flares rises from each year t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["strong_share_increasing"] = all(
    results["pct_strong_per_year"][list(results["pct_strong_per_year"].keys())[i]] < 
    results["pct_strong_per_year"][list(results["pct_strong_per_year"].keys())[i+1]]
    for i in range(len(list(results["pct_strong_per_year"].keys())) - 1)
)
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
share = pd.Series(results['pct_strong_per_year'])
plt.bar(share.index, share.values, color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title('Share of Strong Flares by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 10)
plt.grid(axis='y', alpha=0.3)
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the distribution of flare classes by Solar Orbiter's distance from the Sun to identify if flare
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the column names
flux_col = 'goes_estimated_mean_flux'
distance_col = 'solo_position_AU_distance'

# Extract the data
df_filtered = df.copy()

# Create a scatter plot with logarithmic scale for flux
plt.figure(figsize=(10, 6))
scatter = plt.scatter(
    df_filtered[distance_col],
    df_filtered[flux_col],
    s=1, alpha=0.6, c='blue'
)

# Use logarithmic scale for flux (goes_estimated_mean_flux)
plt.yscale('log')

# Set labels and title
plt.title('Distribution of Flare Flux by Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES-Equivalent Mean Flux (log scale)')

# Add median of flux in four equal groups of distance
qcut_groups = pd.qcut(df_filtered[distance_col], 4, duplicates='drop')
median_flux_by_group = df_filtered.groupby(qcut_groups)[flux_col].median()

# Report the medians
report("median_flux_by_distance_quartile", median_flux_by_group)

# Compute rank correlation between distance and flux
rank_corr = rank_correlation(df_filtered[distance_col], df_filtered[flux_col])
report("rank_correlation_distance_flux", rank_corr)

# Save the plot
plt.savefig("/outputs/flares_flux_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare how the 4-10 keV and 10-15 keV X-ray counts relate across flares to assess whether higher-en
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Select only the numeric columns 4-10 keV and 10-15 keV
data_4_10 = df['4-10 keV']
data_10_15 = df['10-15 keV']

# Compute logarithm of the values to visualize spread across powers of ten
log_4_10 = np.log10(data_4_10)
log_10_15 = np.log10(data_10_15)

# Compute statistics for the log-transformed data
stats_4_10 = {
    "count": len(log_4_10),
    "min": np.min(log_4_10),
    "q1": np.percentile(log_4_10, 25),
    "median": np.median(log_4_10),
    "q3": np.percentile(log_4_10, 75),
    "max": np.max(log_4_10)
}

stats_10_15 = {
    "count": len(log_10_15),
    "min": np.min(log_10_15),
    "q1": np.percentile(log_10_15, 25),
    "median": np.median(log_10_15),
    "q3": np.percentile(log_10_15, 75),
    "max": np.max(log_10_15)
}

# Plot histogram of log-transformed 4-10 keV and 10-15 keV counts
plt.figure(figsize=(12, 6))

# Histogram for 4-10 keV
plt.hist(log_4_10, bins=50, alpha=0.7, label='4-10 keV (log10)', color='skyblue', edgecolor='black')
# Histogram for 10-15 keV
plt.hist(log_10_15, bins=50, alpha=0.7, label='10-15 keV (log10)', color='salmon', edgecolor='black')

plt.title('Logarithmic Distribution of 4-10 keV and 10-15 keV X-ray Counts')
plt.xlabel('Log₁₀(X-ray Counts)')
plt.ylabel('Frequency')
plt.legend()
plt.grid(True, alpha=0.3)

# Save plot
plt.savefig("/outputs/log_xray_counts_histogram.png")
plt.close()

# Report statistics
report("log_4_10_stats", stats_4_10)
report("log_10_15_stats", stats_10_15)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the number of flares observed from Earth in each heliographic longitude bin to see if solar 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Define longitude bins (from -180 to 180 degrees)
bins = np.linspace(-180, 180, 20)  # 19 bins from -180 to 180

# Extract heliographic longitude and filter only rows with valid hgs_lon
valid_lon = df['hgs_lon'].dropna()

# Group by longitude bins and compute count and median of flares per bin
grouped = pd.cut(valid_lon, bins=bins, right=False)
flare_counts = grouped.value_counts().reindex(bins, fill_value=0)
median_values = valid_lon.groupby(grouped).median()

# Create a Series for counts and median values with bin edges as index
count_series = flare_counts.to_frame(name='count').reset_index()
count_series.columns = ['hgs_lon_bin', 'count']
median_series = median_values.to_frame(name='median_hgs_lon').reset_index()
median_series.columns = ['hgs_lon_bin', 'median_hgs_lon']

# Combine into a single DataFrame for plotting
data = count_series.merge(median_series, on='hgs_lon_bin', how='outer')

# Plot: one bar per bin for count, one box per bin for median (using median as a point)
plt.figure(figsize=(12, 6))
bar_width = 0.4
x_pos = range(len(data['hgs_lon_bin']))

# Convert bin edges to string format safely
bin_labels = [f'{int(bin_):.0f}°' if isinstance(bin_, (int, float)) else '' for bin_ in data['hgs_lon_bin']]
# Replace any invalid or missing labels
bin_labels = [lbl if lbl else 'Unknown' for lbl in bin_labels]

# Bar plot for count
plt.bar(x_pos, data['count'], width=bar_width, label='Number of Flares', alpha=0.8)

# Add median values as points (on top of bars)
plt.scatter(x_pos, data['median_hgs_lon'], color='red', s=50, label='Median Heliographic Longitude', zorder=5)

plt.title("Number of Flares and Median Heliographic Longitude per Bin (Feb 2021 - Feb 2026)")
plt.xlabel("Heliographic Longitude Bin (degrees)")
plt.ylabel("Count or Median Value")
plt.xticks(x_pos, bin_labels, rotation=45)
plt.legend()

# Save plot
plt.savefig("/outputs/hgs_lon_flares_distribution.png")
plt.close()

# Report the computed Series
report("flare_counts_by_hgs_lon_bin", data['count'])
report("median_hgs_lon_by_bin", data['median_hgs_lon'])
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the ratio of 4-10 keV to 10-15 keV counts varies with flare strength, to assess whether 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define the ratio of 4-10 keV to 10-15 keV counts
df['ratio_4_10_to_10_15'] = df['4-10 keV'] / df['10-15 keV']

# Create two groups: strong flares (goes_estimated_mean_class starts with 'M' or 'X') and others
df['group'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Split the data by group
strong_flares = df[df['group']]
others = df[~df['group']]

# Compute median ratio for each group
ratio_by_group = pd.Series({
    'strong': strong_flares['ratio_4_10_to_10_15'].median(),
    'others': others['ratio_4_10_to_10_15'].median()
})

# Number of flares in each group
n_flares_by_group = pd.Series({
    'strong': len(strong_flares),
    'others': len(others)
})

# Prepare the result for reporting
result_series = pd.DataFrame({
    'n_flares': n_flares_by_group,
    'median_ratio': ratio_by_group
})

report("flare_strength_ratio_summary", result_series)

# Plot: bar chart showing median ratio per group
plt.figure(figsize=(10, 6))
group_names = ['strong', 'others']
median_ratios = [ratio_by_group['strong'], ratio_by_group['others']]
plt.bar(group_names, median_ratios, color=['red', 'blue'])
plt.title('Median Ratio of 4-10 keV to 10-15 keV Counts by Flare Strength Group')
plt.xlabel('Flare Group')
plt.ylabel('Median Ratio (4-10 keV / 10-15 keV)')
plt.ylim(0, max(median_ratios) * 1.2)
plt.savefig("/outputs/flare_strength_ratio_plot.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of flare classes across heliographic longitudes, and show how the visibilit
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import matplotlib.pyplot as plt

# Define the groups: strong flares (M or X) and all others
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
other_flares = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Extract heliographic longitude (hgs_lon) and visibility (visible_from_earth)
hgs_lon_strong = strong_flares['hgs_lon'].dropna()
visible_strong = strong_flares['visible_from_earth'].dropna()

hgs_lon_other = other_flares['hgs_lon'].dropna()
visible_other = other_flares['visible_from_earth'].dropna()

# Group by hgs_lon and visible_from_earth, then compute counts and medians
class_groups = ['strong', 'other']
data = []

# For strong flares
hgs_lon_bins = pd.cut(hgs_lon_strong, bins=10, include_lowest=True, duplicates='drop')
visible_strong_values = visible_strong.fillna(False)
data.append(pd.Series([len(hgs_lon_bins), hgs_lon_bins.median()], index=['count', 'median'], name='strong'))

# For other flares
hgs_lon_bins_other = pd.cut(hgs_lon_other, bins=10, include_lowest=True, duplicates='drop')
visible_other_values = visible_other.fillna(False)
data.append(pd.Series([len(hgs_lon_bins_other), hgs_lon_bins_other.median()], index=['count', 'median'], name='other'))

# Combine into a DataFrame
result_df = pd.DataFrame(data).T

# Report the computed numbers
report("flare_class_distribution_by_longitude", result_df)

# Plot: one bar per group showing median hgs_lon
plt.figure(figsize=(10, 6))
groups = ['strong', 'other']
medians = [result_df.loc['strong', 'median'], result_df.loc['other', 'median']]
counts = [result_df.loc['strong', 'count'], result_df.loc['other', 'count']]

plt.bar(groups, medians, color=['red', 'blue'], label='median hgs_lon')
plt.title('Median Heliographic Longitude of Flares by Group')
plt.xlabel('Flare Group')
plt.ylabel('Median Heliographic Longitude (degrees)')
plt.xticks(groups)
plt.grid(axis='y', alpha=0.3)
plt.savefig("/outputs/flare_class_distribution_by_longitude.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
