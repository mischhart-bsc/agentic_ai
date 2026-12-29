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
df['year'] = df['start_UTC'].dt.year

# Count total flares per year
yearly_counts = df.groupby('year').size()
results["flares_per_year"] = yearly_counts.to_dict()

# Identify strong flares: those with goes_estimated_mean_class starting with 'M' or 'X'
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Count strong flares overall
results["n_strong"] = len(strong_flares)

# Calculate percentage of strong flares per year
yearly_flares = df.groupby('year').size()
yearly_strong = strong_flares.groupby('year').size()

# Compute percentage of strong flares per year
pct_strong_per_year = {}
for year in yearly_flares.index:
    total_flares = yearly_flares.loc[year]
    strong_count = yearly_strong.get(year, 0)
    if total_flares > 0:
        pct_strong_per_year[year] = strong_count / total_flares * 100
    else:
        pct_strong_per_year[year] = 0

results["pct_strong_per_year"] = pct_strong_per_year

# Report the computed values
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
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue')

# Set tick labels every 6 months
plt.xticks(rotation=45, fontsize=10)
tick_labels = [label for label in monthly.index if label[0:7] != '2026-0']
# Keep only every 6th month starting from 2021-02
months_list = [str(i) for i in range(2021, 2027)]
tick_positions = []
for year in range(2021, 2026):
    tick_positions.append(f"{year}-02")
    for m in range(2, 13, 6):
        tick_positions.append(f"{year}-{str(m).zfill(2)}")
tick_positions.append("2026-02")
tick_positions = [p for p in tick_positions if p in monthly.index]
plt.xticks(tick_positions, rotation=45)

# Set labels and title
plt.title('Monthly Number of Solar Flares (Feb 2021 to Feb 2026)', fontsize=14, pad=20)
plt.xlabel('Month', fontsize=12)
plt.ylabel('Number of Flares', fontsize=12)

# Improve layout and save
plt.tight_layout()
plt.savefig("/outputs/monthly_flares_lineplot.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a bar plot of the Series `share` (index: year as text, values: percent of strong flares) for al
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
share = pd.Series(results['pct_strong_per_year'])
share = pd.Series(results['pct_strong_per_year'])
import matplotlib.pyplot as plt

# Create a bar plot for the share of strong flares per year
plt.figure(figsize=(10, 6))
plt.bar(share.index, share.values, color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title('Share of Strong Flares (M/X Class) by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 10)  # Ensure the scale is visible and appropriate
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Ensure years are in correct order (2021 to 2026)
years = sorted(share.index)
plt.xticks(years, rotation=45)

# Save the plot
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the median 4-10 keV count rate varies by GOES class, to reveal the typical intensity of fla
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Filter out rows where goes_estimated_mean_flux is missing (nan)
df_filtered = df.dropna(subset=['goes_estimated_mean_flux'])

# Extract the GOES class from goes_estimated_mean_class (only M or X are strong, others are weak)
df_filtered['goes_class'] = df_filtered['goes_estimated_mean_class'].astype(str).str[0]

# Map GOES class to numerical category: M -> 1, X -> 2, others -> 0 (weak)
df_filtered['class_category'] = df_filtered['goes_class'].map({'M': 1, 'X': 2}).fillna(0).astype(int)

# Use goes_estimated_mean_flux as the intensity measure
flux = df_filtered['goes_estimated_mean_flux']

# Group by class category and compute median flux in each group
median_flux_by_class = df_filtered.groupby('class_category')['goes_estimated_mean_flux'].median()

# Use qcut to divide the data into 4 equal groups based on flux (not class)
flux_groups = pd.qcut(df_filtered['goes_estimated_mean_flux'], 4, labels=False)

# Compute median flux in each of the 4 groups
median_flux_by_quartile = df_filtered.groupby(flux_groups)['goes_estimated_mean_flux'].median()

# Compute the correlation between class category and goes_estimated_mean_flux
rank_corr = rank_correlation(df_filtered['class_category'], df_filtered['goes_estimated_mean_flux'])

# Prepare data for scatter plot
x = df_filtered['class_category']
y = df_filtered['goes_estimated_mean_flux']

# Plot scatter with log scale on y-axis
plt.figure(figsize=(10, 6))
plt.scatter(x, y, s=1, alpha=0.6, label='All flares')
plt.yscale('log')
plt.title('Median 4-10 keV Flux by GOES Class Category')
plt.xlabel('GOES Class (M=1, X=2)')
plt.ylabel('Estimated GOES Flux (log scale)')
plt.grid(True, which="both", ls="--", alpha=0.3)

# Add median values for each class category as markers
for i in range(3):
    if i in median_flux_by_class.index:
        plt.axhline(median_flux_by_class[i], color='red', linestyle='--', linewidth=1, alpha=0.7)
        plt.text(i + 0.5, median_flux_by_class[i] * 1.1, f'Median: {median_flux_by_class[i]:.2e}', 
                 ha='center', va='bottom', color='red', fontsize=8)

# Set x-axis ticks to show the categories clearly
plt.xticks([0, 1, 2], ['Weak', 'M', 'X'])

# Adjust axis limits to show actual data range
min_flux = df_filtered['goes_estimated_mean_flux'].min()
max_flux = df_filtered['goes_estimated_mean_flux'].max()
plt.ylim(min_flux * 0.8, max_flux * 1.2)

# Save the plot
plt.savefig("/outputs/median_flux_by_class.png")
plt.close()

# Report the computed values
report("median_flux_by_class", median_flux_by_class)
report("median_flux_by_quartile", median_flux_by_quartile)
report("rank_correlation", rank_corr)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the distribution of flares observed from Earth-facing versus far-side locations at different
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the groups: observation angle (visible_from_earth) and SO distance (solo_position_AU_distance)
# We will group by visible_from_earth and solo_position_AU_distance, then compute count and median of flares

# Extract unique groups
groups = df.groupby(['visible_from_earth', 'solo_position_AU_distance'])

# Initialize a dictionary to store results
group_data = {}

for (visible, distance), group in groups:
    count = len(group)
    # Use median of the peak_UTC (or any numeric column) — we'll use peak_UTC to represent flare timing
    # But since we are comparing distributions by visibility and distance, we use a numeric quantity
    # We pick a meaningful numeric column: e.g., 4-10 keV intensity
    median_4_10 = group['4-10 keV'].median()
    group_data[(visible, distance)] = {
        'count': count,
        'median_4_10_keV': median_4_10
    }

# Convert to DataFrame for plotting
index = [f"{v}-{d}" for v, d in group_data.keys()]
data_series = pd.Series(
    [group_data[(v, d)]['median_4_10_keV'] for v, d in group_data.keys()],
    index=index
)

# Create a DataFrame with group names and values
grouped_df = pd.DataFrame({
    'group': index,
    'median_4_10_keV': data_series.values,
    'count': [group_data[(v, d)]['count'] for v, d in group_data.keys()]
})

# Plot: one bar per group showing median 4-10 keV and count
plt.figure(figsize=(12, 8))
bar_width = 0.35
x_positions = range(len(grouped_df))

# Bars for median 4-10 keV
plt.bar(x_positions, grouped_df['median_4_10_keV'], width=bar_width, label='Median 4-10 keV', edgecolor='black')

# Bars for count
plt.bar([p + bar_width for p in x_positions], grouped_df['count'], width=bar_width, label='Count', edgecolor='black', alpha=0.7)

plt.xlabel('Observation Group (Visible from Earth / Distance in AU)')
plt.ylabel('Value')
plt.title('Distribution of Flares by Observation Angle and Solar Orbiter Distance')
plt.xticks([p + bar_width / 2 for p in x_positions], [f"{v}-{d}" for v, d in group_data.keys()], rotation=45, ha='right')
plt.legend()
plt.tight_layout()

# Save plot
plt.savefig("/outputs/flare_distribution_by_visibility_and_distance.png")
plt.close()

# Report the data series (median and count per group)
report("median_4_10_keV_by_group", data_series)
report("count_by_group", pd.Series([group_data[(v, d)]['count'] for v, d in group_data.keys()], index=[f"{v}-{d}" for v, d in group_data.keys()]))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
