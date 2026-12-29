# The Power BI report

`energy_control_room.pbip` is a Power BI project: the data model (TMDL) and the report page (PBIR) are text files, so every change shows up in Git. The data itself is not stored here.

1. Fill the local `EnergyControlRoom` database first; see the main README.
2. Open `energy_control_room.pbip` in Power BI Desktop and press **Refresh now**.
3. When asked for credentials, keep **Windows** and **Use my current credentials**. SQL Server on your own computer usually has no trusted certificate, so Power BI then offers an unencrypted connection. That is acceptable for `localhost` only.
4. Choose a week in the top right corner.

To check a refresh: the week of 21 December 2026 shows 60.5% renewable, 119 €/MWh, 36.9 GW and a forecast error of 4.7%.

The picture in the main README, `docs/dashboard.png`, is a capture of this page in Power BI Desktop. After changing the page or the week, replace it.

| What | Where |
|---|---|
| Measures (DAX) | `energy_control_room.SemanticModel/definition/tables/` |
| Queries (Power Query) | the `partition` at the end of each table file |
| Page and charts | `energy_control_room.Report/definition/pages/overview/` |
| Colours | `energy_control_room.Report/StaticResources/RegisteredResources/theme.json` |
