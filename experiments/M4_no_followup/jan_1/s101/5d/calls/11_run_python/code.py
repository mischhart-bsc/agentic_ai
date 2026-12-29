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
df['start_UTC_month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flare_counts = df['start_UTC_month'].value_counts().to_dict()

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
# Count flares and strong flares per year
results["flares_per_year"] = {}
results["n_strong"] = 0
results["pct_strong_per_year"] = {}

# Extract year from start_UTC and group by year
df_yearly = df.groupby(df['start_UTC'].dt.year)

# Count total flares per year
for year in df_yearly.groups.keys():
    year_data = df[df['start_UTC'].dt.year == year]
    total_flares = len(year_data)
    results["flares_per_year"][year] = total_flares
    
    # Count strong flares (GOES class starts with M or X)
    strong_flares = year_data[year_data['goes_estimated_mean_class'].str.startswith('M') | year_data['goes_estimated_mean_class'].str.startswith('X')]
    strong_count = len(strong_flares)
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
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', linewidth=2, markersize=4)
plt.title("Monthly Number of Solar Flares (February 2021 to February 2026)")
plt.xlabel("Month")
plt.ylabel("Number of Flares")
plt.xticks(range(0, 61, 6), rotation=45, fontsize=10)
plt.tight_layout()
plt.savefig("/outputs/monthly_flare_trend.png")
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
plt.ylim(0, 10)  # Ensure visibility and clarity
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of strong flares (M/X-class) by Solar Orbiter's distance from the Sun, to s
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter strong flares (goes_estimated_mean_class starts with 'M' or 'X')
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Extract solo_position_AU_distance for each group
strong_distances = strong_flares['solo_position_AU_distance']
other_distances = other_flares['solo_position_AU_distance']

# Compute median distance for each group
median_strong = strong_distances.median()
median_other = other_distances.median()

# Create a Series with group names as index and median values
median_series = pd.Series({
    "strong flares": median_strong,
    "other flares": median_other
})

# Count number of flares in each group
count_series = pd.Series({
    "strong flares": len(strong_flares),
    "other flares": len(other_flares)
})

# Prepare data for plotting: one bar per group for median distance
plt.figure(figsize=(10, 6))
group_names = ["strong flares", "other flares"]
median_vals = [median_strong, median_other]
plt.bar(group_names, median_vals, color=['skyblue', 'lightcoral'])
plt.title("Median Solar Orbiter Distance from Sun by Flare Type")
plt.xlabel("Flare Type")
plt.ylabel("Median Distance (AU)")
plt.ylim(0, 1.1)
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Save plot
plt.savefig("/outputs/median_distance_by_flare_type.png")
plt.close()

# Report the counts and median values
report("count_series", count_series)
report("median_series", median_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the correlation between 4–10 keV and 10–15 keV X-ray counts to assess how the energy spectrum o
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Extract the 4-10 keV and 10-15 keV columns
column_4_10_kev = df['4-10 keV']
column_10_15_kev = df['10-15 keV']

# Filter out rows where either column is missing or zero (to avoid trivial or invalid values)
valid_mask = (column_4_10_kev > 0) & (column_10_15_kev > 0)
column_4_10_kev = column_4_10_kev[valid_mask]
column_10_15_kev = column_10_15_kev[valid_mask]

# Compute logarithm of the values for histogram (log scale)
log_4_10_kev = np.log10(column_4_10_kev)
log_10_15_kev = np.log10(column_10_15_kev)

# Create histogram of the logarithm of the counts
plt.figure(figsize=(10, 6))
hist, xedges, yedges = np.histogram2d(log_4_10_kev, log_10_15_kev, bins=50, range=[[log_4_10_kev.min(), log_4_10_kev.max()], [log_10_15_kev.min(), log_10_15_kev.max()]])
hist = hist.astype(float)

# Create a 2D histogram with proper binning
plt.imshow(hist, extent=[xedges[0], xedges[-1], yedges[0], yedges[-1]], origin='lower', cmap='plasma', aspect='auto')

# Add labels and title
plt.xlabel('log10(4–10 keV X-ray counts)')
plt.ylabel('log10(10–15 keV X-ray counts)')
plt.title('Histogram of log10(4–10 keV) vs log10(10–15 keV) X-ray counts')

# Add grid
plt.grid(True, alpha=0.3)

# Save the plot
plt.savefig("/outputs/spectrum_energy_spectrum_log_histogram.png")
plt.close()

# Report summary statistics for the log-transformed data
report("log_4_10_kev_summary", pd.Series({
    "count": len(log_4_10_kev),
    "min": log_4_10_kev.min(),
    "q1": np.percentile(log_4_10_kev, 25),
    "median": np.median(log_4_10_kev),
    "q3": np.percentile(log_4_10_kev, 75),
    "max": log_4_10_kev.max()
}))

report("log_10_15_kev_summary", pd.Series({
    "count": len(log_10_15_kev),
    "min": log_10_15_kev.min(),
    "q1": np.percentile(log_10_15_kev, 25),
    "median": np.median(log_10_15_kev),
    "q3": np.percentile(log_10_15_kev, 75),
    "max": log_10_15_kev.max()
}))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the distribution of flare latitudes for flares visible from Earth versus those not visible, 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter rows where the flare is visible from Earth
visible_flares = df[df['visible_from_earth'] == True]
not_visible_flares = df[df['visible_from_earth'] == False]

# Extract latitude for each group
visible_latitudes = visible_flares['hgs_lat'].dropna()
not_visible_latitudes = not_visible_flares['hgs_lat'].dropna()

# Compute median latitude and count for each group
group_medians = pd.Series({
    'visible_from_earth': visible_latitudes.median(),
    'not_visible': not_visible_latitudes.median()
})

group_counts = pd.Series({
    'visible_from_earth': len(visible_latitudes),
    'not_visible': len(not_visible_latitudes)
})

# Create plot
plt.figure(figsize=(10, 6))
group_names = ['visible_from_earth', 'not_visible']
medians = group_medians.values
counts = group_counts.values

plt.bar(group_names, medians, color=['skyblue', 'lightcoral'], alpha=0.8, label='Median Latitude (degrees)')
plt.title('Median Heliographic Latitude of Solar Flares by Visibility from Earth')
plt.xlabel('Visibility from Earth')
plt.ylabel('Median Latitude (degrees)')
plt.ylim(-90, 90)
plt.grid(axis='y', alpha=0.3)

# Annotate counts on top of bars
for i, count in enumerate(counts):
    plt.text(i, medians[i] + 0.5, f'{int(count)}', ha='center', va='bottom', fontsize=10, fontweight='bold')

plt.tight_layout()
plt.savefig("/outputs/flare_latitude_by_visibility.png")
plt.close()

# Report the numbers
report("group_counts", group_counts)
report("group_medians", group_medians)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
