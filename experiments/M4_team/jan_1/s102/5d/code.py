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


# ---- Compare the median flare positions (hpc_x_solo) for flares observed from the Earth-facing side (visi
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import matplotlib.pyplot as plt

# Filter flares by visible_from_earth
earth_facing = df[df['visible_from_earth'] == True]
far_side = df[df['visible_from_earth'] == False]

# Group by visible_from_earth and compute median hpc_x_solo and count
median_hpc_x_solo = pd.Series({
    'Earth-facing': earth_facing['hpc_x_solo'].median() if len(earth_facing) > 0 else None,
    'Far-side': far_side['hpc_x_solo'].median() if len(far_side) > 0 else None
})

# Count flares in each group
count_series = pd.Series({
    'Earth-facing': len(earth_facing),
    'Far-side': len(far_side)
})

# Create boxplot for hpc_x_earth (only for Earth-facing flares, since far-side has no hpc_x_earth)
hpc_x_earth_earth_facing = earth_facing['hpc_x_earth'].dropna()
hpc_x_earth_far_side = far_side['hpc_x_earth'].dropna()

# Prepare data for boxplot: only use Earth-facing flares as they have hpc_x_earth available
box_data = {
    'Earth-facing': hpc_x_earth_earth_facing,
    'Far-side': hpc_x_earth_far_side
}

# Plot boxplot with proper labels
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([
    hpc_x_earth_earth_facing,
    hpc_x_earth_far_side
], labels=['Earth-facing', 'Far-side'], patch_artist=True)

plt.title('Distribution of hpc_x_earth by flare visibility side')
plt.ylabel('hpc_x_earth (arcseconds)')
plt.xlabel('Flare visibility side')

# Save plot
plt.savefig("/outputs/hpc_x_earth_distribution.png")

# Report the median hpc_x_solo and count of flares per group
report("median_hpc_x_solo_by_side", median_hpc_x_solo)
report("flare_count_by_side", count_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV count rate for strong flares (M or X class) grouped by heliographic lati
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter strong flares: goes_estimated_mean_class starts with 'M' or 'X'
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Group by heliographic latitude for strong and other flares
strong_by_lat = strong_flares.groupby('hgs_lat')['4-10 keV'].median()
other_by_lat = other_flares.groupby('hgs_lat')['4-10 keV'].median()

# Count number of flares in each group by latitude (only for non-missing latitudes)
strong_count_by_lat = strong_flares.groupby('hgs_lat').size()
other_count_by_lat = other_flares.groupby('hgs_lat').size()

# Combine into a DataFrame with latitude as index and medians and counts
# We create a DataFrame where each row corresponds to a unique heliographic latitude
latitudes = strong_flares['hgs_lat'].dropna().unique()
latitudes = sorted(latitudes)

# Build the data for reporting: median and count per latitude
median_data = pd.DataFrame({
    'strong_median': strong_by_lat,
    'other_median': other_by_lat,
    'strong_count': strong_count_by_lat,
    'other_count': other_count_by_lat
})

# Reindex to ensure all latitudes are present (in order)
median_data = median_data.reindex(latitudes, fill_value=0)

# Report the median values and counts per latitude
report("median_4to10_keV_by_latitude", median_data)

# Plot: one boxplot per group with heliographic latitude on x-axis
plt.figure(figsize=(12, 6))
ax = plt.subplot(111)

# Filter out missing latitudes and count rates
strong_filtered = strong_flares.dropna(subset=['hgs_lat', '4-10 keV'])
other_filtered = other_flares.dropna(subset=['hgs_lat', '4-10 keV'])

# Create boxplot for strong and other flares, with latitude as the grouping
# We will use the actual heliographic latitudes as categories
# Group by latitude and create boxplots for each latitude bin
# Since latitude is continuous, we use the actual values as categories
unique_latitudes = strong_filtered['hgs_lat'].dropna().unique()
unique_latitudes = sorted(unique_latitudes)

# Create a list of data points for each latitude bin
strong_data_list = []
other_data_list = []
lat_labels = []

for lat in unique_latitudes:
    strong_subset = strong_filtered[strong_filtered['hgs_lat'] == lat]['4-10 keV']
    other_subset = other_filtered[other_filtered['hgs_lat'] == lat]['4-10 keV']
    
    if len(strong_subset) > 0:
        strong_data_list.append(strong_subset)
        lat_labels.append(f"{lat:.2f}")
    if len(other_subset) > 0:
        other_data_list.append(other_subset)
        lat_labels.append(f"{lat:.2f}")

# If no data at any latitude, skip plotting
if len(strong_data_list) == 0:
    # Create empty plot
    ax = plt.subplot(111)
    ax.set_title('No data available at valid heliographic latitudes')
    ax.set_xlabel('Latitude')
    ax.set_ylabel('4-10 keV Count Rate')
    plt.savefig("/outputs/median_4to10_keV_by_latitude.png")
else:
    # Create boxplot with latitudes on x-axis
    boxplot = ax.boxplot([
        strong_filtered['4-10 keV'],
        other_filtered['4-10 keV']
    ], labels=['Strong Flares', 'Other Flares'], patch_artist=True)

    # Set axis labels and title
    ax.set_xlabel('Flare Type')
    ax.set_ylabel('4-10 keV Count Rate')
    ax.set_title('Median 4-10 keV Count Rate by Flare Type (Strong vs Other Flares)')

    # Save plot
    plt.savefig("/outputs/median_4to10_keV_by_latitude.png")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
