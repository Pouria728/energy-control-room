// Home > Transform data > New source > Blank query > Advanced editor.
// Make one query per block and give it the name in the comment. Use Import mode.

// calendar
let
    Source = Sql.Database("localhost", "EnergyControlRoom"),
    Table = Source{[Schema = "report", Item = "calendar"]}[Data],
    Typed = Table.TransformColumnTypes(Table, {{"local_date", type date}, {"week_start", type date}, {"month_start", type date}})
in
    Typed

// daily_summary
let
    Source = Sql.Database("localhost", "EnergyControlRoom"),
    Table = Source{[Schema = "report", Item = "daily_summary"]}[Data],
    Typed = Table.TransformColumnTypes(Table, {{"local_date", type date}})
in
    Typed

// hourly_market
let
    Source = Sql.Database("localhost", "EnergyControlRoom"),
    Table = Source{[Schema = "report", Item = "hourly_market"]}[Data],
    Typed = Table.TransformColumnTypes(Table, {{"local_date", type date}})
in
    Typed

// hourly_forecast
let
    Source = Sql.Database("localhost", "EnergyControlRoom"),
    Table = Source{[Schema = "report", Item = "hourly_forecast"]}[Data],
    Typed = Table.TransformColumnTypes(Table, {{"local_date", type date}})
in
    Typed

// daily_generation: small sources are folded into "Other" so the chart has six colours, not fourteen
let
    Source = Sql.Database("localhost", "EnergyControlRoom"),
    Table = Source{[Schema = "report", Item = "daily_generation"]}[Data],
    Typed = Table.TransformColumnTypes(Table, {{"local_date", type date}}),
    Grouped = Table.AddColumn(Typed, "chart_group", each
        if List.Contains({"Wind", "Solar", "Hydro", "Nuclear", "Gas"}, [source_group]) then [source_group] else "Other",
        type text),
    Ordered = Table.AddColumn(Grouped, "chart_order", each
        List.PositionOf({"Wind", "Solar", "Hydro", "Nuclear", "Gas", "Other"}, [chart_group]), Int64.Type)
in
    Ordered
