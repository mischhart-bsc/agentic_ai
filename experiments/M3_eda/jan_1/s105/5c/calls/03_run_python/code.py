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


def _plain_result(o):
    return o.to_dict() if isinstance(o, (pd.Series, pd.DataFrame)) else o.tolist() if hasattr(o, "tolist") else str(o)


DATA = load_data("/data/stix_flarelist.csv", typed=True)
results = {}


# ---- Extract the list of unique months from the start_UTC column to determine the total number of months 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC column
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
df['start_month'] = df['start_UTC'].dt.to_period('M')
unique_months = df['start_month'].unique()

# Count total number of months
n_months = len(unique_months)

# Store in results
results["n_months"] = n_months

# Print the number of months
print(f"Total number of months from February 2021 to February 2026: {n_months}")
results = json.loads(json.dumps(results, default=_plain_result))


# ---- Count the total number of flares per month and identify the busiest month by flare count
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the year and month from peak_UTC to create a monthly bin
df['year_month'] = df['peak_UTC'].dt.to_period('M')

# Count flares per month
monthly_counts = df['year_month'].value_counts().to_dict()

# Find the busiest month
busiest_month = max(monthly_counts, key=monthly_counts.get)
busiest_month_count = monthly_counts[busiest_month]

# Group by year to get flares per year
flares_per_year = {}
for month in monthly_counts.keys():
    year = month.year
    flares_per_year[year] = flares_per_year.get(year, 0) + monthly_counts[month]

# Store results
results["busiest_month"] = str(busiest_month)
results["busiest_month_count"] = busiest_month_count
results["flares_per_year"] = flares_per_year

# Save plot
plt.figure(figsize=(10, 6))
months = list(monthly_counts.keys())
counts = list(monthly_counts.values())
plt.bar(months, counts, color='skyblue')
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Month (YYYY-MM)')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("/outputs/monthly_flare_count.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result))


print("@@RESULTS@@" + json.dumps(results))
