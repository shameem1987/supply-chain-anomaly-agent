# Tuning guide

All thresholds live in `sc_agent/config.py` and can be overridden with `--config config.json`.

| Symptom | Knob | Direction |
|---|---|---|
| Too many demand spikes/drops | `demand_min_rel_change` | raise (0.30 to 0.40+) |
| Demand alerts on small, noisy SKUs | `demand_z` | raise (3.5 to 4.5) |
| Missing real but modest demand shifts | `demand_min_rel_change` | lower (to 0.20) and accept more noise |
| Stockout risk too frequent / too late | `min_cover_days` | match it to your real lead times and service targets |
| Inventory mismatches too sensitive | `residual_min_rel_on_hand`, `residual_min_abs_days_of_demand` | raise |
| Supplier alert too slow | `supplier_recent_days`, `supplier_min_recent` | lower (faster, noisier) |
| Supplier alert noisy | `supplier_z`, `supplier_min_delay_increase_days` | raise |
| Price changes you care about are missed | `price_min_rel_change` | lower (0.15 to 0.08) |
| Severity labels not meaningful | `high_impact`, `medium_impact` | set to values that fit your currency and business size |
| Report too long | `max_investigated` | lower |

## Method
1. Run `evaluate --hard` to see the trade-off on synthetic data.
2. Run on your data, review the first week of alerts with a planner, and note which were useful.
3. Adjust one knob at a time. Keep a record of what you changed and why.

There is a real trade-off between sensitivity and false alarms. In the hard benchmark, the default price threshold (15%) misses a +12% price rise by design.
