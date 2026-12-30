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
df['month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flare_counts = df['month'].value_counts().to_dict()

# Create the monthly dictionary with YYYY-MM keys
flares_per_month = {str(m): count for m, count in flare_counts.items()}

# Number of months
n_months = len(flares_per_month)

# Find the busiest month (max count)
busiest_month = max(flares_per_month, key=flares_per_month.get)
busiest_month_count = flares_per_month[busiest_month]

# Store results
results["flares_per_month"] = flares_per_month
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count

# Report the computed values
report("number of months", n_months)
report("flares per month", flares_per_month)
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

# Extract year from start_UTC
df["year"] = df["start_UTC"].dt.year

# Count total flares per year
yearly_flares = df.groupby("year").size()
results["flares_per_year"] = yearly_flares.to_dict()

# Filter strong flares: goes_estimated_mean_class starts with 'M' or 'X'
strong_flares = df[df["goes_estimated_mean_class"].str.startswith("M") | df["goes_estimated_mean_class"].str.startswith("X")]

# Total strong flares
results["n_strong"] = len(strong_flares)

# Calculate percentage of strong flares per year
yearly_flares_series = df.groupby("year").size()
strong_per_year = strong_flares.groupby("year").size()
results["pct_strong_per_year"] = {
    year: (strong_count / total_count) * 100 
    for year, total_count in yearly_flares_series.items()
    for strong_count in [strong_per_year.get(year, 0)]
}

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
    if pct_values[i] <= pct_values[i - 1]:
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
plt.ylim(0, 10)  # Ensure the scale is visible and meaningful
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show the distribution of flare strength (GOES class) across the 4-10 keV X-ray count intensity to re
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define groups: strong flares (starts with 'M' or 'X') and others
strong_mask = df['goes_estimated_mean_class'].str.startswith(('M', 'X'))
group_names = ['strong', 'other']

# Extract the 4-10 keV intensity for each group
strong_flares_4to10 = df.loc[strong_mask, '4-10 keV']
other_flares_4to10 = df.loc[~strong_mask, '4-10 keV']

# Create a Series with group names as index and median 4-10 keV as values
median_by_group = pd.Series([
    strong_flares_4to10.median(),
    other_flares_4to10.median()
], index=group_names)

# Create a Series with group names as index and count as values
count_by_group = pd.Series([
    strong_flares_4to10.count(),
    other_flares_4to10.count()
], index=group_names)

# Combine into a DataFrame for reporting
distribution_data = pd.DataFrame({
    'count': count_by_group,
    'median_4to10_kev': median_by_group
})

# Plot: one boxplot per group
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([
    strong_flares_4to10,
    other_flares_4to10
], labels=group_names, patch_artist=True)

plt.title('Distribution of 4-10 keV X-ray Counts by Flare Strength Group')
plt.ylabel('4-10 keV X-ray Counts')
plt.xlabel('Flare Strength Group')

# Add some formatting for visibility
plt.grid(True, axis='y', linestyle='--', alpha=0.7)

# Save the plot
plt.savefig("/outputs/flare_strength_vs_4to10_kev_distribution.png")
plt.close()

# Report the computed numbers
report("distribution_by_strength", distribution_data)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the distribution of flare positions (in arcseconds) as a function of Solar Orbiter's distance f
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the columns for distance and position
distance_col = 'solo_position_AU_distance'
position_col = 'hpc_x_solo'

# Filter data for valid distance and position
valid_data = df[(df[distance_col].notna()) & (df[position_col].notna())]

# Create a scatter plot with logarithmic y-axis (for position)
plt.figure(figsize=(10, 6))
plt.scatter(valid_data[distance_col], valid_data[position_col], s=1, alpha=0.6)

# Set logarithmic y-axis to handle large spans
plt.yscale('log')

# Title and labels
plt.title('Distribution of Flare Positions (arcseconds) by Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('Flare Position (arcseconds)')

# Compute rank correlation between distance and position
rank_corr = rank_correlation(valid_data[distance_col], valid_data[position_col])

# Divide the distance column into 4 equal groups using qcut
distance_groups = pd.qcut(valid_data[distance_col], q=4, duplicates='drop')

# Compute median position in each group
median_position_by_group = valid_data[position_col].groupby(distance_groups).median()

# Report the rank correlation and median positions
report("rank_correlation_distance_position", rank_corr)
report("median_position_by_distance_quartile", median_position_by_group)

# Save the plot
plt.savefig("/outputs/flares_position_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the average GOES flux of flares visible from Earth versus those on the far side, to determin
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter rows where the flare was visible from Earth or not
earth_facing = df[df['visible_from_earth'] == True]
far_side = df[df['visible_from_earth'] == False]

# Extract GOES estimated mean flux for each group
earth_flux = earth_facing['goes_estimated_mean_flux']
far_flux = far_side['goes_estimated_mean_flux']

# Create a Series with group names and median flux values
median_flux_series = pd.Series({
    'visible_from_earth': earth_flux.median(),
    'far_side': far_flux.median()
})

# Create a Series with group names and counts
count_series = pd.Series({
    'visible_from_earth': len(earth_facing),
    'far_side': len(far_side)
})

# Plot: box plot of GOES flux by visibility
plt.figure(figsize=(10, 6))
plt.boxplot([earth_flux, far_flux], labels=['visible_from_earth', 'far_side'], patch_artist=True)
plt.title('Distribution of GOES Estimated Mean Flux by Visibility from Earth')
plt.ylabel('GOES Estimated Mean Flux (flux units)')
plt.xlabel('Visibility from Earth')

# Save the plot
plt.savefig("/outputs/flux_by_visibility.png")
plt.close()

# Report the median flux and counts
report("median_flux_by_visibility", median_flux_series)
report("count_by_visibility", count_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine whether flares in different heliographic longitudes are more or less likely to be strong (M/
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter flares based on goes_estimated_mean_class to identify strong and other flares
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Group flares by heliographic longitude (only use non-missing values)
# Convert hgs_lon to bins or categories, using a reasonable range
lon_values = df['hgs_lon'].dropna()

# Create bins for heliographic longitude (from -179.9 to 180)
# We will use 10 bins for clarity and representativeness
import numpy as np
lon_bins = np.linspace(-180, 180, 11)
lon_labels = [f'{int(bins)}-{int(bins+10)}' for bins in np.linspace(-180, 180, 10)]

# Categorize flares by longitude using the bins
def get_lon_category(lon):
    if pd.isna(lon):
        return 'missing'
    for i, (low, high) in enumerate(zip(lon_bins[:-1], lon_bins[1:])):
        if low <= lon < high:
            return f'{int(low)}-{int(high)}'
    return 'missing'

# Apply the longitude categorization
strong_flares['lon_cat'] = strong_flares['hgs_lon'].apply(get_lon_category)
other_flares['lon_cat'] = other_flares['hgs_lon'].apply(get_lon_category)

# Count flares in each longitude group for both strong and other flares
strong_counts = strong_flares['lon_cat'].value_counts().reindex(lon_labels, fill_value=0)
other_counts = other_flares['lon_cat'].value_counts().reindex(lon_labels, fill_value=0)

# Compute median flux (goes_estimated_mean_flux) for each group
flux_column = 'goes_estimated_mean_flux'
strong_flares['flux'] = strong_flares[flux_column].astype(float)
other_flares['flux'] = other_flares[flux_column].astype(float)

# Compute median flux for each longitude group
strong_medians = strong_flares.groupby('lon_cat')[flux_column].median()
other_medians = other_flares.groupby('lon_cat')[flux_column].median()

# Create a DataFrame with medians and counts
medians_data = pd.concat([strong_medians, other_medians], axis=1)
medians_data.columns = ['strong', 'other']

# Add counts for each longitude group
counts_data = pd.DataFrame({
    'strong': strong_counts,
    'other': other_counts
})

# Combine counts and medians into a single DataFrame for plotting
final_plot_data = pd.concat([counts_data, medians_data], axis=1)

# Ensure consistent number of longitude zones (10 labels, 11 bins)
# We will use only the 10 labeled zones, and remove the 'missing' category if it exists
valid_labels = [label for label in lon_labels if label != 'missing']
if len(valid_labels) == 0:
    valid_labels = ['missing']

# Reindex to match the correct number of bins
valid_labels = [f'{int(bins)}-{int(bins+10)}' for bins in np.linspace(-180, 180, 10)]
valid_labels = [label for label in valid_labels if label != 'missing']

# Rebuild counts and medians for only valid zones
strong_counts_valid = strong_counts.reindex(valid_labels, fill_value=0)
other_counts_valid = other_counts.reindex(valid_labels, fill_value=0)
strong_medians_valid = strong_medians.reindex(valid_labels, fill_value=np.nan)
other_medians_valid = other_medians.reindex(valid_labels, fill_value=np.nan)

# Construct final data with only valid zones
counts_data_valid = pd.DataFrame({
    'strong': strong_counts_valid,
    'other': other_counts_valid
})
medians_data_valid = pd.DataFrame({
    'strong': strong_medians_valid,
    'other': other_medians_valid
})

# Combine into final_plot_data
final_plot_data = pd.concat([counts_data_valid, medians_data_valid], axis=1)

# Plot: one bar per group (strong vs other) for each longitude zone
plt.figure(figsize=(14, 8))
bar_width = 0.4
x = np.arange(len(valid_labels))

# Plot counts (number of flares) first
plt.bar(x - bar_width/2, counts_data_valid['strong'], width=bar_width, label='Strong flares', edgecolor='black', alpha=0.8)
plt.bar(x + bar_width/2, counts_data_valid['other'], width=bar_width, label='Other flares', edgecolor='black', alpha=0.8)

# Overlay medians as a separate line plot
median_values_strong = medians_data_valid['strong'].values
median_values_other = medians_data_valid['other'].values
plt.plot(x, median_values_strong, 'o-', color='red', markersize=6, linewidth=2, label='Median flux (strong)')
plt.plot(x, median_values_other, 's-', color='blue', markersize=6, linewidth=2, label='Median flux (other)')

plt.title('Number of Flares and Median Flux by Heliographic Longitude Zone')
plt.xlabel('Heliographic Longitude Zone')
plt.ylabel('Count or Median Flux')
plt.xticks(x, valid_labels, rotation=45)
plt.legend()
plt.grid(True, axis='y', alpha=0.3)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/flare_distribution_by_longitude.png")
plt.close()

# Report the counts and medians as a DataFrame
report("flare_distribution_by_longitude", final_plot_data)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
