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
results["flares_per_month"] = df.groupby(df["start_UTC"].dt.to_period("M"))["start_UTC"].count().to_dict()
results["n_months"] = len(results["flares_per_month"])
results["busiest_month"] = max(results["flares_per_month"], key=results["flares_per_month"].get)
results["busiest_month_count"] = results["flares_per_month"][results["busiest_month"]]
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Count all flares and the strong flares per calendar year, for every year in the data.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["flares_per_year"] = df.groupby(df["start_UTC"].dt.year)["start_UTC"].count().to_dict()
total_flares = len(df)
strong_flares = df[df["goes_estimated_mean_class"].str.startswith(("M", "X"))].shape[0]
results["n_strong"] = strong_flares

results["pct_strong_per_year"] = {}
for year in df["start_UTC"].dt.year.unique():
    year_flares = df[df["start_UTC"].dt.year == year].shape[0]
    strong_in_year = df[(df["start_UTC"].dt.year == year) & (df["goes_estimated_mean_class"].str.startswith(("M", "X")))].shape[0]
    results["pct_strong_per_year"][year] = strong_in_year / year_flares * 100 if year_flares > 0 else 0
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
monthly = pd.Series(results['flares_per_month'])
plt.figure(figsize=(12, 6))
months = monthly.index.to_list()
flare_counts = monthly.values
plt.plot(months, flare_counts, marker='o', linestyle='-', color='blue')
plt.title("Monthly Number of Solar Flares (February 2021 to February 2026)")
plt.xlabel("Month")
plt.ylabel("Number of Flares")
plt.xticks(rotation=45, ha='right')
# Show ticks every 6 months
tick_indices = list(range(0, len(months), 6))
tick_labels = [months[i] for i in tick_indices]
plt.xticks(tick_labels, rotation=45, ha='right')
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
plt.figure(figsize=(10, 6))
years = share.index.to_list()
pct_values = share.values
plt.bar(years, pct_values, color='coral', edgecolor='black', width=0.7)
plt.title("Share of Strong Flares by Year (2021–2026)")
plt.xlabel("Year")
plt.ylabel("Percentage of Strong Flares (%)")
plt.ylim(0, 10)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute and plot the correlation between the 4-10 keV and 10-15 keV X-ray counts to understand how t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
correlation = df[["4-10 keV", "10-15 keV"]].corr().iloc[0, 1]
report("correlation_4_10_vs_10_15", correlation)

# Histogram of logarithm of 4-10 keV and 10-15 keV counts
log_4_10 = np.log10(df["4-10 keV"])
log_10_15 = np.log10(df["10-15 keV"])

plt.figure(figsize=(10, 6))
plt.hist([log_4_10, log_10_15], bins=50, alpha=0.7, label=["4-10 keV", "10-15 keV"], color=["blue", "orange"])
plt.title("Logarithmic Distribution of 4-10 keV and 10-15 keV X-ray Counts")
plt.xlabel("Log₁₀(X-ray Counts)")
plt.ylabel("Frequency")
plt.legend()
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/log_energy_band_distribution.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute and plot the distribution of flares by heliographic longitude, grouped by whether they were 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Check if 'hgs_lon' column exists before using it
if 'hgs_lon' not in df.columns:
    pass  # removed: nothing computed in it
else:
    # Filter flares by visibility from Earth
    visible_flares = df[df["visible_from_earth"] == True]
    far_side_flares = df[df["visible_from_earth"] == False]
    
    # Count flares by heliographic longitude for each group
    visible_count_by_lon = visible_flares.groupby('hgs_lon').size()
    far_side_count_by_lon = far_side_flares.groupby('hgs_lon').size()
    
    # Report counts only (no median values for energy bands, as per simpler approach)
    report("visible_flares_count_by_hgs_lon", visible_count_by_lon)
    report("far_side_flares_count_by_hgs_lon", far_side_count_by_lon)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV count for each GOES class to see how flare intensity in the 4-10 keV ban
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute median 4-10 keV count for each GOES class using goes_estimated_mean_flux as the grouping basis
# Group by goes_estimated_mean_class and compute median of 4-10 keV
if 'goes_estimated_mean_class' in df.columns and '4-10 keV' in df.columns:
    # Create a DataFrame with GOES class and median 4-10 keV
    median_4_10_by_class = df.groupby('goes_estimated_mean_class')['4-10 keV'].median()
    report("median_4_10_keV_by_goes_class", median_4_10_by_class)
    
    # Use goes_estimated_mean_flux to create quartiles and compute median of 4-10 keV in each group
    df_quartiles = pd.qcut(df['goes_estimated_mean_flux'], q=4, duplicates='drop', labels=False)
    median_4_10_by_quartile = df.groupby(df_quartiles)['4-10 keV'].median()
    report("median_4_10_keV_by_quartile_of_flux", median_4_10_by_quartile)
    
    # Compute rank correlation between goes_estimated_mean_flux and 4-10 keV
    correlation = rank_correlation(df['goes_estimated_mean_flux'], df['4-10 keV'])
    report("rank_correlation_flux_vs_4_10_keV", correlation)
    
    # Plot scatter with log scale on y-axis
    plt.figure(figsize=(10, 6))
    plt.scatter(df['goes_estimated_mean_flux'], df['4-10 keV'], s=10, alpha=0.6, label="All Flares")
    plt.xscale('log')
    plt.yscale('log')
    plt.title("Flare Intensity (4-10 keV) vs. GOES-Estimated Flux (Log Scale)")
    plt.xlabel("GOES-Estimated Flux (W/m²)")
    plt.ylabel("4-10 keV X-ray Counts (Log Scale)")
    plt.grid(True, which="both", linestyle="--", alpha=0.3)
    plt.tight_layout()
    plt.savefig("/outputs/flux_vs_4_10_keV_log.png")
    plt.close()
else:
    pass  # removed: nothing computed in it
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute and compare the average strength of strong flares (M or X class) across Solar Orbiter's dist
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter strong and other flares based on goes_estimated_mean_class
strong_flares = df[df["goes_estimated_mean_class"].str.startswith(("M", "X"))]
other_flares = df[~df["goes_estimated_mean_class"].str.startswith(("M", "X"))]

# Ensure solo_position_AU_distance is present and numeric
if 'solo_position_AU_distance' not in df.columns:
    pass  # removed: nothing computed in it
else:
    # Group by distance and compute median of 4-10 keV for each group
    strong_median_4_10 = strong_flares.groupby('solo_position_AU_distance')['4-10 keV'].median()
    other_median_4_10 = other_flares.groupby('solo_position_AU_distance')['4-10 keV'].median()
    
    # Count number of flares in each group by distance
    strong_count_by_dist = strong_flares.groupby('solo_position_AU_distance').size()
    other_count_by_dist = other_flares.groupby('solo_position_AU_distance').size()
    
    # Report the series of medians and counts
    report("strong_flares_median_4_10_by_distance", strong_median_4_10)
    report("other_flares_median_4_10_by_distance", other_median_4_10)
    report("strong_flares_count_by_distance", strong_count_by_dist)
    report("other_flares_count_by_distance", other_count_by_dist)
    
    # Plot side-by-side bar charts for medians
    plt.figure(figsize=(14, 8))
    distances = strong_median_4_10.index.union(other_median_4_10.index)
    median_values_strong = [strong_median_4_10.get(dist, np.nan) for dist in distances]
    median_values_other = [other_median_4_10.get(dist, np.nan) for dist in distances]
    
    plt.bar(distances, median_values_strong, width=0.4, label="Strong Flares (M/X)", alpha=0.7, color='blue')
    plt.bar(distances, median_values_other, width=0.4, label="Other Flares", alpha=0.7, color='orange', hatch='//')
    
    plt.title("Median 4-10 keV Intensity by Solar Orbiter Distance from the Sun")
    plt.xlabel("Solar Orbiter Distance (AU)")
    plt.ylabel("Median 4-10 keV X-ray Counts")
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    plt.tight_layout()
    plt.savefig("/outputs/median_4_10_keV_by_distance.png")
    plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
