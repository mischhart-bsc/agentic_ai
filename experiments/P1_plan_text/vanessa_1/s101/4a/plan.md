1. Load the CSV file `/data/stix_flarelist.csv` into a DataFrame using pandas, and inspect the first few rows to understand the structure and data types of the columns. This step ensures we correctly identify relevant columns such as `start_UTC`, `goes_estimated_mean_class`, and others.

2. Parse the `start_UTC` column (which is in string format like "2021-02-14T01:41:06.670") to extract the date part, converting it into a datetime object. This allows us to group data by month and year for time-based analysis.

3. Create a new column `year_month` by combining the year and month from the parsed datetime, which will be used to group flares by month and analyze the monthly evolution of flare counts.

4. Group the data by `year_month` to compute the total number of flares per month, then aggregate this into a monthly time series from February 2021 to February 2026.

5. Identify which flares are "strong" by filtering rows where `goes_estimated_mean_class` starts with 'M' or 'X'. Then, count the total number of strong flares and compute the percentage of strong flares per year (for years 2022–2025) from the grouped data.

6. Aggregate the strong flare percentage per year (2022–2025) and check whether this percentage increases from year to year. This involves comparing the percentage of strong flares from 2022 to 2025 to determine if it is strictly increasing.

7. Generate a line plot showing the monthly number of flares from February 2021 to February 2026, saving it as a PNG file in the `/outputs/` directory.

8. Generate a bar chart showing the yearly share of strong flares (as a percentage) for the years 2022–2025, saving it as a PNG file in the `/outputs/` directory.

9. Compile the final report as a short, clear narrative summarizing the evolution of flare counts and the trend in strong flares over time.

10. Construct the final `RESULTS_JSON` object with the required fields: number of months, busiest month with count, flares per year, number of strong flares, percentage of strong flares per year, and a boolean indicating whether the share of strong flares increased from year to year. Convert all values to plain Python types and print the JSON on a single line.