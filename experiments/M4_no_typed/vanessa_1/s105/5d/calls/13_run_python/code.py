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
# Extract the start_UTC column and parse it to get the month
df['start_UTC'] = pd.to_datetime(df['start_UTC'])

# Extract the year-month from start_UTC
df['year_month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flares_per_month = df['year_month'].value_counts().to_dict()

# Number of unique months
n_months = len(flares_per_month)

# Find the busiest month
busiest_month = max(flares_per_month, key=flares_per_month.get)
busiest_month_count = flares_per_month[busiest_month]

# Store results
results["flares_per_month"] = flares_per_month
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Count all flares and the strong flares per calendar year, for every year in the data.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract year from start_UTC and group by year
df['year'] = pd.to_datetime(df['start_UTC']).dt.year

# Count total flares and strong flares per year
flares_per_year = df.groupby('year').size().to_dict()
n_strong = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')].shape[0]

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year in flares_per_year:
    year_data = df[df['year'] == year]
    strong_count = year_data[year_data['goes_estimated_mean_class'].str.startswith('M') | year_data['goes_estimated_mean_class'].str.startswith('X')].shape[0]
    pct_strong_per_year[year] = strong_count / flares_per_year[year] * 100 if flares_per_year[year] > 0 else 0

results["flares_per_year"] = flares_per_year
results["n_strong"] = n_strong
results["pct_strong_per_year"] = pct_strong_per_year

report("flares_per_year", flares_per_year)
report("n_strong", n_strong)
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
plt.xticks(rotation=45)
plt.tight_layout()
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/flares_per_month.png")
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
plt.title('Share of Strong Flares by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.xticks(rotation=0)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the distribution of flare strength (by GOES class) relates to the 4-10 keV X-ray count rate
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define the two groups: strong flares (starts with M or X) and others
strong_mask = df['goes_estimated_mean_class'].str.startswith(('M', 'X'))
other_mask = ~strong_mask

# Extract 4-10 keV values for each group
strong_flares_4_10 = df.loc[strong_mask, '4-10 keV']
other_flares_4_10 = df.loc[other_mask, '4-10 keV']

# Ensure the data is numeric and handle any non-numeric entries
strong_flares_4_10 = strong_flares_4_10.astype(float)
other_flares_4_10 = other_flares_4_10.astype(float)

# Compute median of 4-10 keV for each group
medians = pd.Series({
    'Strong': strong_flares_4_10.median(),
    'Other': other_flares_4_10.median()
})

# Report the medians as a Series with group names as index
report("median_4_10_kev_by_group", medians)

# Create a box plot for the two groups
plt.figure(figsize=(10, 6))
plt.boxplot([strong_flares_4_10, other_flares_4_10], labels=['Strong Flares', 'Other Flares'])
plt.title('Distribution of 4-10 keV X-ray Count Rate by Flare Strength Group')
plt.xlabel('Flare Strength Group')
plt.ylabel('4-10 keV X-ray Count Rate')
plt.savefig("/outputs/median_4_10_kev_by_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the distance of Solar Orbiter from the Sun affects the measured flare position accuracy,
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Select relevant columns: solo_position_AU_distance and hpc_x_solo
x_col = 'solo_position_AU_distance'
y_col = 'hpc_x_solo'

# Filter out rows with missing values in the selected columns
df_filtered = df.dropna(subset=[x_col, y_col])

# Create scatter plot with logarithmic y-axis
plt.figure(figsize=(10, 6))
plt.scatter(df_filtered[x_col], df_filtered[y_col], s=1, alpha=0.6)

# Set logarithmic y-axis to handle large range
plt.yscale('log')

# Labels and title
plt.title('Solar Orbiter Distance vs. Flare Position (x-direction) - Log Scale')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('Flare Position (x-direction, arcseconds)')

# Add rank correlation
corr_rank = rank_correlation(df_filtered[x_col], df_filtered[y_col])
report("rank_correlation_solo_distance_x_position", corr_rank)

# Split into 4 equal groups using quantiles and get median of y_col in each group
df_filtered['quintile'] = pd.qcut(df_filtered[x_col], q=4, labels=False, duplicates='drop')
median_y_by_quintile = df_filtered.groupby('quintile')[y_col].median()

# Report the medians
report("median_hpc_x_by_solo_distance_quintile", median_y_by_quintile)

# Save plot
plt.savefig("/outputs/solo_distance_vs_hpc_x_log.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute and plot the distribution of flare strength categories (M/X/B/C) across different distances 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define strength category: strong if goes_estimated_mean_class starts with M or X
df['strength_category'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Compute count of flares and mode (most frequent class) for each strength group
count_series = df.groupby('strength_category').size()
mode_series = df.groupby('strength_category')['goes_estimated_mean_class'].apply(lambda x: x.mode().iloc[0] if len(x.mode()) > 0 else 'Unknown')

# Create a Series with group names as index, containing count and median_class (mode as proxy)
result_series = pd.Series({
    'strong': {
        'count': count_series.get(True, 0),
        'median_class': mode_series.get(True, 'Unknown')
    },
    'not_strong': {
        'count': count_series.get(False, 0),
        'median_class': mode_series.get(False, 'Unknown')
    }
})

# Report the computed values
report("strength_distribution_per_group", result_series)

# Plot: bar chart with two groups (strong and not strong)
plt.figure(figsize=(10, 6))
x = ['strong', 'not_strong']
counts = [count_series.get(True, 0), count_series.get(False, 0)]
medians = [mode_series.get(True, 'Unknown'), mode_series.get(False, 'Unknown')]

bars = plt.bar(x, counts, color=['skyblue', 'lightcoral'])

# Add count labels on bars
for i, count in enumerate(counts):
    plt.text(i, count + 0.1, str(count), ha='center', va='bottom', fontsize=12)

# Add median class annotations
for i, median in enumerate(medians):
    plt.text(i, counts[i] - 0.2, f'Median Class: {median}', ha='center', va='top', fontsize=10, color='purple')

plt.title('Distribution of Flare Strength Categories by Group (Strong vs Not Strong)')
plt.xlabel('Strength Category Group')
plt.ylabel('Number of Flares')
plt.savefig("/outputs/strength_distribution_per_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
