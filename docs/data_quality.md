# What we saw in the source data

## One hour of the night looks too high

A test that compares each hour with the hour a day earlier failed on its first run. The values behind it were in the hour starting 00:00 UTC (01:00 in winter, 02:00 in summer).

| Period | That hour compared with the mean of its two neighbours |
|---|---|
| January to October 2024 | 0.98 to 1.01 |
| November 2024 to November 2026 | typically 1.6, up to 2.7 |
| December 2026 | 0.98 to 1.01 |

Three pieces of evidence suggest that the published figure is off, rather than that demand really jumped:

1. **Another series disagrees.** The operator's five-minute demand series, where we compared it, shows no jump. On 8 November 2024 it gives 23,423 MW where the hourly series gives 45,786.
2. **The neighbours are normal.** The hours just before and after sit at their usual level, so demand would have had to surge and vanish within an hour, night after night.
3. **The dates are tidy.** The pattern starts on the first day of one month and stops on the last day of another, which looks more like a change in processing than in consumption.

**What we do not know.** We have not asked the operator, and we do not know the cause. There may be an explanation we have missed, such as a different definition of that hour. This describes what the public API returned when we downloaded it, and it may be revised.

**What we did.** When that hour is more than 1.03 times the mean of its neighbours, we replace it with 0.99 times that mean. This is an estimate, not a measurement. It changed 756 hours and lowered total demand by 11.3 TWh, or 1.6% over three years. The raw table is untouched, and `clean.demand_hourly` keeps the reported value and an `is_corrected` flag, so the adjustment can be undone.

**What follows.** The operator's published daily total appears to include the same values, so it does not settle the question, and daily demand here is lower than that total on the affected dates.

## Handled in the clean layer

- **Clock changes.** Rows are keyed by the exact instant, so both 02:00 hours in October are kept. A test checks that each day has 23, 24 or 25 hours as it should.
- **Price resolution.** The spot market moved from hourly to 15-minute prices in October 2025. All prices are averaged to the hour.
- **Future hours.** The API returns values for hours that have not happened yet. Only complete days are loaded.

## Unusual, and kept

On 28 April 2025 demand fell to 514 MWh in one hour during the Iberian blackout. That day and the next are kept in the data, exempted from the plausibility tests, and left out of model training.
