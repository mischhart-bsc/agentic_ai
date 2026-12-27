1. Load the CSV file `/data/stix_flarelist.csv` into a pandas DataFrame, using `pd.read_csv` with the correct path. This step reads all 33,076 rows and 40 columns, including all the specified columns such as `start_UTC`, `goes_estimated_mean_class`, and others.

2. Parse the `start_UTC` column (which is in ISO format) into a datetime type, extracting the date part to group flares by month. This enables time-based aggregation and filtering for monthly evolution.

3. Create a new column `year_month` by extracting the year and month from the `start_UTC` datetime, which will be used to group flares by month and calculate the monthly count of flares.

4. Group the data by `year_month` to compute the total number of flares per month, and then aggregate these into a monthly time series to visualize and analyze the trend from February 2021 to February 2026.

5. Identify strong flares by filtering rows where `goes_estimated_mean_class` starts with 'M' or 'X' (using string slicing or `str.startswith`), and count how many such flares exist per year and per month.

6. Aggregate the strong flare counts per year (2022–2025) and compute the percentage of strong flares per year relative to total flares in that year.

7. Create a line plot showing the monthly flare count from February 2021 to February 2026, saving it as a PNG file in `/outputs/` using `matplotlib`. This will visualize the overall evolution of flares over time.

8. Create a second plot showing the yearly percentage of strong flares (from 2022 to 2025), saving it as a PNG in `/outputs/`. This will help assess whether the share of strong flares is increasing over time.

9. Compile the findings into a short report (5–10 sentences) summarizing the observed trend in flare frequency and the change in the share of strong flares over the years.

10. Finalize the JSON output with the required keys: `n_months`, `busiest_month`, `busiest_month_count`, `flares_per_year`, `n_strong`, `pct_strong_per_year`, and `strong_share_increasing`, ensuring all values are plain Python types (int, float, str, bool) before serializing to JSON. Save this as a single line ending with `RESULTS_JSON: {...}`.