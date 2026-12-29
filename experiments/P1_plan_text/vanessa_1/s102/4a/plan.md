1. Load the CSV file `/data/stix_flarelist.csv` into a pandas DataFrame, using `pd.read_csv()` with appropriate encoding and parsing options. This step reads all 33,076 rows and 40 columns, including the timestamp and GOES-related columns.

2. Parse the `start_UTC` column (string in format "YYYY-MM-DDTHH:MM:SS.SSS") into a datetime object using `pd.to_datetime()`, to enable time-based filtering and grouping by month. This allows for extracting monthly flare counts.

3. Extract the year and month from the `start_UTC` datetime column to create a new column `year_month` (e.g., "2021-02") for grouping. This will be used to aggregate flare counts by month and by year.

4. Group the data by `year_month` to count the total number of flares per month, and then aggregate by year to compute the number of flares per year (2021–2026). This will allow analysis of the monthly evolution and yearly trends.

5. Identify "strong" flares by filtering rows where `goes_estimated_mean_class` starts with 'M' or 'X' (using string slicing: `str.startswith('M') or str.startswith('X')`). Count the total number of strong flares and compute the percentage of strong flares per year by dividing the strong count by the total flares per year.

6. Check if the yearly percentage of strong flares increases from year to year (2022 to 2025) by comparing each year's percentage with the next. This involves iterating over the years and checking whether each year’s share is strictly greater than the previous.

7. Generate a line plot showing the number of flares per month from February 2021 to February 2026, using `matplotlib`. Save this plot as a PNG file in `/outputs/flare_monthly_trend.png`.

8. Generate a bar chart showing the yearly share of strong flares (as percentage) from 2022 to 2025, using `matplotlib`. Save this as `/outputs/strong_flare_share_yearly.png`.

9. Prepare a short report in stdout summarizing the key findings: total flare evolution, trend in monthly counts, and whether the share of strong flares increased over the years.

10. Construct the final `RESULTS_JSON` object with the required keys: number of months, busiest month and its count, flares per year, total strong flares, strong share per year, and a boolean indicating whether the share increased from 2022 to 2025. Ensure all values are plain Python types (e.g., int, float, str, bool) before conversion to JSON. Print the JSON on a single line.