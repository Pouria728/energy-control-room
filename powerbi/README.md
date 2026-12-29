# Building the dashboard

Target: one page a manager understands without help. `docs/dashboard_preview.png` shows the layout. That
picture is drawn in Python from the same tables; it is not a Power BI screenshot.

1. **Load.** Add the five queries in `queries.m`.
2. **Relate.** In Model view, link `calendar[local_date]` to `local_date` in the other four tables (one to many,
   single direction). Mark `calendar` as the date table. Sort `daily_generation[chart_group]` by `chart_order`.
3. **Measure.** Add the measures in `measures.dax`. Format shares and errors as percentages.
4. **Theme.** View > Themes > Browse, choose `theme.json`.
5. **Lay out the page.**
   - Top: a slicer on `calendar[week_start]`, single select, latest week chosen.
   - Four cards: Renewable Share, Average Price, Peak Demand GW, Forecast Error Yesterday. Put the previous-week
     measure under the first three.
   - Left: line chart, `calendar[local_date]` by Demand GWh and Forecast GWh.
   - Right: stacked columns, `calendar[local_date]` by Generation GWh, legend `chart_group`.
6. **Check.** For the week of 21 December 2026 the cards must read 60.5%, 118.8 EUR/MWh and 36.9 GW.
   Forecast error for 27 December is 2.3%.
7. **Finish.** Save as `powerbi/energy_control_room.pbix`, export to PDF, and replace the preview picture.
