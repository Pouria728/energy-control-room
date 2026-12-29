# What was wrong with the source data

## One inflated hour every night

A test that compares each hour with the hour a day earlier failed on its first run. The cause was the hour starting 00:00 UTC (01:00 in winter, 02:00 in summer).

| Period | That hour compared with the mean of its two neighbours |
|---|---|
| January to October 2024 | 0.98 to 1.01 |
| November 2024 to November 2026 | typically 1.6, up to 2.7 |
| December 2026 | 0.98 to 1.01 |

Three checks showed that the figure was wrong, not demand:

- The operator's separate five-minute series shows no jump. On 8 November 2024 it gives 23,423 MW where the hourly series gives 45,786.
- The hours on either side are normal.
- The pattern starts on the first day of one month and stops on the last day of another.

The operator's published daily total includes the same error, so it cannot be used as a check for this.

**Correction.** When that hour is more than 1.03 times the mean of its neighbours, it is replaced by 0.99 times that mean. This changed 756 hours and removed 11.3 TWh, or 1.6% of reported demand over three years. The raw table is untouched, and `clean.demand_hourly` keeps the reported value and an `is_corrected` flag.

**Consequence.** Daily demand here is lower than the operator's published daily figure for the affected dates.

## Handled in the clean layer

- **Clock changes.** Rows are keyed by the exact instant, so both 02:00 hours in October are kept. A test checks that each day has 23, 24 or 25 hours as it should.
- **Price resolution.** The spot market moved from hourly to 15-minute prices in October 2025. All prices are averaged to the hour.
- **Future hours.** The API returns values for hours that have not happened yet. Only complete days are loaded.

## Real, not an error

On 28 April 2025 demand fell to 514 MWh in one hour during the Iberian blackout. That day and the next are kept in the data, exempted from the plausibility tests, and left out of model training.
