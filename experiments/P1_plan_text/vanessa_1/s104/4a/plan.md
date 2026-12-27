1. Load the CSV file `/data/stix_flarelist.csv` into a pandas DataFrame, using `pd.read_csv()` to read the data. This step reads all 33,076 rows and 40 columns, including all relevant columns such as `start_UTC`, `goes_estimated_mean_class`, and others.

2. Parse the `start_UTC` column (which is in ISO format like "2021-02-14T01:41:06.670") into a datetime object using `pd.to_datetime()`, to enable time-based analysis. This allows extracting the month and year from each flare's start time.

3. Extract the year and month from the parsed `start_UTC` datetime column to create a new column `year_month` (e.g., "2021-02") for grouping data by month. This will be used to count flares per month and per year.

4. Create a new column `is_strong` by checking whether the `goes_estimated_mean_class` starts with "M" or "X", using string slicing and boolean logic. This defines which flares are considered "strong" per the research question.

5. Group the data by year and month to compute the total number of flares per month and the count of strong flares per month. Then aggregate to get the total number of flares and strong flares per year (2021–2026), which will be used to answer the research question.

6. Compute the percentage of strong flares per year by dividing the count of strong flares by total flares per year, multiplied by 100. Store this in a dictionary with year keys.

7. Identify the busiest month (highest count of flares) over the period 2021–2026 by iterating through the monthly counts and finding the month with the maximum value.

8. Create a line plot showing the monthly count of flares from 2021 to 2026, saving it as a PNG file in `/outputs/` using `matplotlib`. This visualizes the evolution of flare frequency over time.

9. Create a second line plot showing the yearly percentage of strong flares from 2021 to 2026, also saving it as a PNG in `/outputs/`. This helps assess whether the share of strong flares increased annually.

10. Determine whether the yearly percentage of strong flares is increasing from year to year (2021 → 2022 → 2023 → 2024 → 2025) by comparing each consecutive pair of years in the `pct_strong_per_year` dictionary. This value is used to set the `strong_share_increasing` boolean.

11. Compile a structured report (5–10 sentences) describing trends observed: total flare count over time, the busiest month, and whether the share of strong flares increased annually.

12. Construct a JSON object with the required keys: `n_months`, `busiest_month`, `busiest_month_count`, `flares_per_year`, `n_strong`, `pct_strong_per_year`, and `strong_share_increasing`, using plain Python types (int, float, str, bool).

13. Output the JSON object as a single line starting with `RESULTS_JSON:`, using `json.dumps()` with proper formatting and no extra characters or newlines.