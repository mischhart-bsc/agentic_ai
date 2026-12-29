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
import matplotlib.pyplot as plt
import pandas as pd

# Extract the numeric column 'goes_estimated_mean_flux' and the 4-10 keV count rate
flux = df['goes_estimated_mean_flux']
four_to_ten_kev = df['4-10 keV']

# Compute rank correlation between the two columns
rank_corr = rank_correlation(flux, four_to_ten_kev)

# Divide the flux data into four equal quantile groups
flux_quantiles = pd.qcut(flux, q=4, labels=False)

# Compute median of 4-10 keV in each group
median_four_to_ten = four_to_ten_kev.groupby(flux_quantiles).median()

# Create scatter plot with log scale on the 4-10 keV axis
plt.figure(figsize=(10, 6))
plt.scatter(flux, four_to_ten_kev, s=1, alpha=0.6, label='Flares')
plt.yscale('log')
plt.title('Distribution of Flare Strength vs 4-10 keV Count Rate')
plt.xlabel('GOES Estimated Mean Flux')
plt.ylabel('4-10 keV Count Rate (log scale)')
plt.grid(True, which="both", ls="--", alpha=0.3)

# Annotate the median 4-10 keV in each quartile group
for i in range(4):
    med = median_four_to_ten.iloc[i]
    plt.text(flux.quantile(0.25) + (i * 0.25), med, f'Q{i+1} median: {med:.1f}', 
             fontsize=8, color='blue', ha='left', va='bottom')

# Add rank correlation value as text
plt.text(0.02, 0.98, f"Rank Correlation: {rank_corr:.3f}", 
         transform=plt.gca().transAxes, fontsize=10, 
         bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.8))

# Save the plot
plt.savefig("/outputs/flare_strength_vs_intensity.png")
plt.close()

# Report computed values
report("rank_correlation", rank_corr)
report("median_4to10_kev_by_quartile", median_four_to_ten)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the flare positions (X-axis) at different solar orbital distances to see if the distance fro
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the columns to use: solar orbital distance and flare position X
solo_position_AU_distance = 'solo_position_AU_distance'
hpc_x_solo = 'hpc_x_solo'

# Extract the data
df_solo_dist = df[solo_position_AU_distance]
df_hpc_x = df[hpc_x_solo]

# Ensure we're using only numeric data
df_solo_dist = pd.to_numeric(df_solo_dist, errors='coerce')
df_hpc_x = pd.to_numeric(df_hpc_x, errors='coerce')

# Remove rows with missing values
df_clean = df.dropna(subset=[solo_position_AU_distance, hpc_x_solo])

# Compute rank correlation between the two variables
rank_corr = rank_correlation(df_clean[solo_position_AU_distance], df_clean[hpc_x_solo])

# Split the data into four equal groups based on solo_position_AU_distance using qcut
quartiles = pd.qcut(df_clean[solo_position_AU_distance], q=4, duplicates='drop')

# Compute median of hpc_x_solo in each quartile group
median_hpc_x_by_quartile = df_clean[hpc_x_solo].groupby(quartiles).median()

# Create scatter plot with logarithmic y-axis
plt.figure(figsize=(10, 6))
plt.scatter(df_clean[solo_position_AU_distance], df_clean[hpc_x_solo], s=1, alpha=0.6, label='Flare positions')
plt.yscale('log')
plt.title('Flare Position (X-axis) vs Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('Flare Position (arcseconds) - Log Scale')
plt.grid(True, which="both", ls="--", alpha=0.3)

# Add median values of hpc_x_solo in each quartile group as markers
quartile_labels = ['Q1', 'Q2', 'Q3', 'Q4']
for i, quartile in enumerate(quartile_labels):
    median_val = median_hpc_x_by_quartile.get(f'{quartile}', None)
    if median_val is not None:
        plt.scatter(df_clean[solo_position_AU_distance].quantile(0.25 + i * 0.25), median_val, 
                    color='red', s=50, marker='s', label=f'Q{i+1} median' if i == 0 else "")

# Add legend
plt.legend()

# Save plot
plt.savefig("/outputs/flare_position_vs_distance.png")
plt.close()

# Report the rank correlation and median values
report("rank_correlation_solo_distance_hpc_x", rank_corr)
report("median_hpc_x_by_quartile", median_hpc_x_by_quartile)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of strong flares (M/X class) across different Solar Orbiter distances from 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the group labels
group_names = ["strong", "other"]

# Filter data: strong flares (starts with M or X), otherwise "other"
def is_strong_class(class_str):
    return class_str.startswith('M') or class_str.startswith('X')

# Extract the solo_position_AU_distance for each group
strong_distances = df[df['goes_estimated_mean_class'].apply(is_strong_class)]['solo_position_AU_distance']
other_distances = df[~df['goes_estimated_mean_class'].apply(is_strong_class)]['solo_position_AU_distance']

# Compute median and count for each group
group_data = {
    "strong": {
        "count": len(strong_distances),
        "median": strong_distances.median() if len(strong_distances) > 0 else None
    },
    "other": {
        "count": len(other_distances),
        "median": other_distances.median() if len(other_distances) > 0 else None
    }
}

# Create a Series with group names as index and median values
medians_series = pd.Series(
    [group_data["strong"]["median"], group_data["other"]["median"]],
    index=group_names
)

# Create a Series with group names as index and count values
counts_series = pd.Series(
    [group_data["strong"]["count"], group_data["other"]["count"]],
    index=group_names
)

# Prepare data for plotting: one bar per group, show median value
plt.figure(figsize=(10, 6))
bars = plt.bar(group_names, medians_series, color=['red', 'blue'], label='Median distance (AU)')
plt.title("Median Solar Orbiter Distance (AU) by Flare Strength Group")
plt.xlabel("Flare Group")
plt.ylabel("Median Distance (AU)")
plt.ylim(0, 1.1)

# Add value labels on top of bars
for i, (group, median) in enumerate(medians_series.items()):
    if median is not None:
        plt.text(i, median + 0.01, f"{median:.3f}", ha='center', va='bottom', fontsize=10)

plt.tight_layout()

# Save the plot
plt.savefig("/outputs/flare_strength_vs_distance_median.png")
plt.close()

# Report the computed values
report("counts_by_group", counts_series)
report("medians_by_group", medians_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Check whether strong flares (M or X class) occur more frequently on the far side of the Sun (as infe
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: strong flares (M or X) and non-strong flares
strong_mask = df['goes_estimated_mean_class'].str.startswith(('M', 'X'))
strong_flares = df[strong_mask]
non_strong_flares = df[~strong_mask]

# Extract hpc_x_solo for both groups
strong_x = strong_flares['hpc_x_solo']
non_strong_x = non_strong_flares['hpc_x_solo']

# Create a Series with group names and median values
medians = pd.Series({
    'strong': strong_x.median(),
    'non-strong': non_strong_x.median()
})

# Create a Series with group names and count values
counts = pd.Series({
    'strong': len(strong_flares),
    'non-strong': len(non_strong_flares)
})

# Plot: one bar per group for median hpc_x_solo
plt.figure(figsize=(10, 6))
plt.bar(medians.index, medians.values, label='Median hpc_x_solo', color=['red', 'blue'])
plt.title('Median hpc_x_solo by flare strength group')
plt.xlabel('Flare Group')
plt.ylabel('Median hpc_x_solo (arcseconds)')
plt.grid(axis='y', alpha=0.3)
plt.ylim(-4800, 4800)
plt.savefig("/outputs/median_hpc_x_solo_by_strength.png")
plt.close()

# Report the counts and medians
report("counts_by_group", counts)
report("medians_by_group", medians)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV count rate for strong flares (M or X class) grouped by heliographic lati
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the condition for strong flares
strong_condition = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by heliographic latitude, using only the 4-10 keV column for analysis
df['hgs_lat'] = df['hgs_lat'].fillna(0)  # Replace missing values with 0

# Create a copy for analysis
filtered_df = df.copy()

# Separate strong and non-strong flares
strong_flares = filtered_df[strong_condition]
other_flares = filtered_df[~strong_condition]

# Define latitude bins
lat_bins = [-90, -45, 0, 45, 90]
lat_labels = ['South (≤ -45)', 'Mid-South (-45 to 0)', 'Equator (0 to 45)', 'North (≥ 45)']

# Function to assign label to a latitude
def get_lat_group(lat):
    if lat <= -45:
        return 'South (≤ -45)'
    elif lat <= 0:
        return 'Mid-South (-45 to 0)'
    elif lat <= 45:
        return 'Equator (0 to 45)'
    else:
        return 'North (≥ 45)'

# Apply grouping
strong_flares['lat_group'] = strong_flares['hgs_lat'].apply(get_lat_group)
other_flares['lat_group'] = other_flares['hgs_lat'].apply(get_lat_group)

# Aggregate median 4-10 keV for strong flares by lat group
strong_median_4to10 = strong_flares.groupby('lat_group')['4-10 keV'].median()

# Aggregate median 4-10 keV for non-strong flares by lat group
other_median_4to10 = other_flares.groupby('lat_group')['4-10 keV'].median()

# Combine into a single DataFrame with group names as index
median_4to10_by_group = pd.concat([
    strong_median_4to10.rename("strong_flare_median"),
    other_median_4to10.rename("non_strong_flare_median")
], axis=1)

# Add flare count per group
strong_counts = strong_flares.groupby('lat_group').size()
other_counts = other_flares.groupby('lat_group').size()

# Combine counts into a Series with same index
counts_by_group = pd.concat([
    strong_counts.rename("strong_flare_count"),
    other_counts.rename("non_strong_flare_count")
], axis=1)

# Report the numbers
report("median_4to10_keV_by_lat_group", median_4to10_by_group)
report("flare_count_by_lat_group", counts_by_group)

# Plot: one bar per group, showing median 4-10 keV for both strong and non-strong flares
plt.figure(figsize=(10, 6))
bar_width = 0.35
x_pos = range(len(lat_labels))

# Plot strong flares median
plt.bar([p - bar_width/2 for p in x_pos], 
        median_4to10_by_group["strong_flare_median"].values,
        width=bar_width, label="Strong Flares (M/X)", edgecolor='black', linewidth=1)

# Plot non-strong flares median
plt.bar([p + bar_width/2 for p in x_pos], 
        median_4to10_by_group["non_strong_flare_median"].values,
        width=bar_width, label="Non-Strong Flares", edgecolor='black', linewidth=1)

plt.xlabel("Heliographic Latitude Group")
plt.ylabel("Median 4-10 keV Count Rate")
plt.title("Median 4-10 keV Count Rate by Heliographic Latitude Group")
plt.xticks(x_pos, lat_labels)
plt.legend()
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/median_4to10_keV_by_lat_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
