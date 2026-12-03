// Power Query M template for a local MySQL 8 database.
// Replace host/database values to match the .env DATABASE_URL.
let
    Source = MySQL.Database("localhost:3306", "autoinsight_db", [ReturnSingleDatabase=true]),
    AnalyticsFacts = Source{[Schema="autoinsight_db", Item="analytics_order_facts"]}[Data],
    TypedColumns = Table.TransformColumnTypes(AnalyticsFacts, {
        {"order_value", Currency.Type},
        {"payment_value", Currency.Type},
        {"item_count", Int64.Type},
        {"order_timestamp", type datetime},
        {"source_updated_at", type datetime},
        {"loaded_at", type datetime}
    }),
    SourceLabels = Table.AddColumn(TypedColumns, "Source Label", each
        if [source_id] = "OLIST_HISTORICAL" then "Olist · Historical"
        else if [source_id] = "AUTOINSIGHT_SYNTHETIC" then "AutoInsight · Synthetic"
        else "Other", type text)
in
    SourceLabels
