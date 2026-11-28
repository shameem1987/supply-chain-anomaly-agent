# Input data schema

Three CSV files, UTF-8, header row required, dates as `YYYY-MM-DD`, plain numbers (no currency symbols or thousands separators).

## demand.csv: one row per SKU, region and day
| column | type | notes |
|---|---|---|
| date | date | |
| sku | text | |
| region | text | demand region, e.g. `NA` |
| units | number >= 0 | units demanded (true demand if you have it, otherwise shipped units) |

## inventory.csv: end-of-day on-hand per SKU and warehouse
| column | type | notes |
|---|---|---|
| date | date | |
| sku | text | |
| warehouse | text | must correspond to a demand region (default `WH-<REGION>`, or use `--warehouse-map`) |
| on_hand | number >= 0 | |

## shipments.csv: one row per purchase order line
| column | type | notes |
|---|---|---|
| ship_id | text | unique |
| supplier | text | |
| sku | text | |
| warehouse | text | destination |
| order_date | date | |
| promised_date | date | must be on or after order_date |
| received_date | date or **empty** | empty means still open (in transit) |
| qty_ordered | number > 0 | |
| qty_received | number or empty | |
| unit_cost | number > 0 | |

## Validation behaviour
- Missing file or column: stops with a precise error and exit code 2.
- Bad row (unparseable value, negative quantity, impossible dates): skipped **and listed** in the report.
- Duplicate keys: first occurrence kept; the count is reported.
- Missing days: reported; baselines use available days.

## Known modelling assumptions
- Each warehouse serves exactly one demand region.
- On-hand reconciliation assumes `on_hand(t) = on_hand(t-1) - demand(t) + receipts(t)`. Transfers between warehouses, returns and write-offs appear as residuals unless you add them to the data. That is partly the point, but expect some noise if you do not model them.
- Days with zero on-hand are excluded from reconciliation (censored: unmet demand is not recorded).
