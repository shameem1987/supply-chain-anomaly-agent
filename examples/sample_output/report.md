# Supply-chain anomaly report

**Period:** 2026-01-01 to 2026-04-30  
**Rows analysed:** demand 2880, inventory 2880, shipments 120

## Executive summary

Reviewed 2026-01-01 to 2026-04-30: 20 anomalies detected (2 high, 7 medium, 11 low severity). Incident A002: SUP-B deliveries are running 6.2 days late vs -0.1 baseline (since 2026-04-09). It is linked to 10 downstream stockout risk(s). 22 action(s) proposed; 17 need human approval.

## Incidents (root cause + downstream effects)

- **A002** (supplier_degradation): SUP-B deliveries are running 6.2 days late vs -0.1 baseline (since 2026-04-09). Downstream: A004, A006, A007, A008, A010, A011, A012, A013, A014, A017. Combined value at risk: 84,787.

## Findings

| ID | Type | Severity | Entity | Window | Value at risk |
|---|---|---|---|---|---|
| A001 | inventory_residual | high | sku=SKU-003, warehouse=WH-APAC | 2026-04-06 to 2026-04-06 | 39,891 |
| A002 | supplier_degradation | high | supplier=SUP-B | 2026-04-09 to 2026-04-29 | 30,166 |
| A003 | price_spike | medium | sku=SKU-006 | 2026-04-18 to 2026-04-19 | 21,769 |
| A004 | stockout_risk | medium | sku=SKU-005, warehouse=WH-APAC | 2026-04-04 to 2026-04-09 | 18,256 |
| A005 | demand_spike | medium | sku=SKU-002, region=NA | 2026-03-12 to 2026-03-15 | 9,050 |
| A006 | stockout_risk | medium | sku=SKU-004, warehouse=WH-EU | 2026-04-04 to 2026-04-08 | 6,301 |
| A007 | stockout_risk | medium | sku=SKU-005, warehouse=WH-NA | 2026-04-04 to 2026-04-07 | 5,793 |
| A008 | stockout_risk | medium | sku=SKU-006, warehouse=WH-NA | 2026-04-04 to 2026-04-08 | 5,743 |
| A009 | demand_drop | medium | sku=SKU-005, region=EU | 2026-03-27 to 2026-03-30 | 5,212 |
| A010 | stockout_risk | low | sku=SKU-006, warehouse=WH-APAC | 2026-04-04 to 2026-04-08 | 4,327 |
| A011 | stockout_risk | low | sku=SKU-004, warehouse=WH-APAC | 2026-04-04 to 2026-04-08 | 4,030 |
| A012 | stockout_risk | low | sku=SKU-004, warehouse=WH-NA | 2026-04-04 to 2026-04-09 | 3,473 |
| A013 | stockout_risk | low | sku=SKU-006, warehouse=WH-EU | 2026-04-04 to 2026-04-08 | 2,956 |
| A014 | stockout_risk | low | sku=SKU-005, warehouse=WH-EU | 2026-04-07 to 2026-04-08 | 2,552 |
| A015 | stockout_risk | low | sku=SKU-005, warehouse=WH-NA | 2026-04-30 to 2026-04-30 | 1,405 |
| A016 | stockout_risk | low | sku=SKU-004, warehouse=WH-EU | 2026-04-30 to 2026-04-30 | 1,242 |
| A017 | stockout_risk | low | sku=SKU-006, warehouse=WH-EU | 2026-04-29 to 2026-04-30 | 1,190 |
| A018 | stockout_risk | low | sku=SKU-006, warehouse=WH-NA | 2026-04-30 to 2026-04-30 | 1,137 |
| A019 | stockout_risk | low | sku=SKU-006, warehouse=WH-APAC | 2026-04-30 to 2026-04-30 | 856 |
| A020 | stockout_risk | low | sku=SKU-004, warehouse=WH-APAC | 2026-04-30 to 2026-04-30 | 808 |

### A001: inventory residual (high)

SKU-003 at WH-APAC: on-hand differs from book by 1200 units on 2026-04-06 (loss/shrinkage). 1200 units are unaccounted for (loss/shrinkage); demand and receipts do not explain the change. Suggested next steps: cycle count (low risk).

**Evidence gathered by the agent:**

- SKU-003 at WH-APAC: on-hand differs from book by 1200 units on 2026-04-06 (loss/shrinkage).
- SKU-003 at WH-APAC on 2026-04-06: opening 3126, demand 126, receipts 0, expected closing 3000, actual 1800

**Proposed actions (require human decision):**

- `ACT-001` cycle_count {'sku': 'SKU-003', 'warehouse': 'WH-APAC'} - Reconcile physical stock and check for unrecorded transfers, damage or theft. (risk: low)

### A002: supplier degradation (high)

SUP-B deliveries are running 6.2 days late vs -0.1 baseline (since 2026-04-09). SUP-B lead times have lengthened by about 7 days. Suggested next steps: escalate supplier (low risk); adjust safety stock (low risk); qualify alternate supplier (medium risk).

**Evidence gathered by the agent:**

- SUP-B deliveries are running 6.2 days late vs -0.1 baseline (since 2026-04-09).
- SUP-B: last 21 days mean lateness 6.4 days over 8 receipts; baseline 0.2 days over 19 receipts
- SUP-B has 9 open PO(s) worth 312470; 1 already past their promised date

**Proposed actions (require human decision):**

- `ACT-002` escalate_supplier {'supplier': 'SUP-B', 'days_late': 6.2} - Raise with the supplier and request a recovery plan. (risk: low)
- `ACT-003` adjust_safety_stock {'supplier': 'SUP-B', 'add_days_cover': 7} - Offset longer lead times until performance recovers. (risk: low)
- `ACT-004` qualify_alternate_supplier {'supplier': 'SUP-B'} - 9 open POs are exposed; reduce single-source risk. (risk: medium)

### A003: price spike (medium)

SKU-006 unit cost rose 34.4% (12.0 to 16.12) on orders from 2026-04-18. Unit cost increased about 34.4%; check for a contract change, surcharge or invoice error. Suggested next steps: review contract price (low risk).

**Evidence gathered by the agent:**

- SKU-006 unit cost rose 34.4% (12.0 to 16.12) on orders from 2026-04-18.
- Recent unit costs for SKU-006: 11.95 (2026-02-26), 12.1 (2026-02-26), 12.01 (2026-03-24), 11.98 (2026-03-24), 11.96 (2026-03-24), 16.04 (2026-04-18), 16.09 (2026-04-19), 16.22 (2026-04-19)

**Proposed actions (require human decision):**

- `ACT-005` review_contract_price {'sku': 'SKU-006'} - Compare PO price with the contract and recent invoices. (risk: low)

### A004: stockout risk (medium)

SKU-005 at WH-APAC fell to 0.0 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-09). Likely caused by SUP-B delivery degradation (A002). Suggested next steps: expedite po (medium risk).

*Suspected root cause: A002*

**Evidence gathered by the agent:**

- SKU-005 at WH-APAC fell to 0.0 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-09).
- SKU-005 at WH-APAC on 2026-04-04: on-hand 341 units, avg demand 90.8/day, cover 3.8 days
- PO-00085: 2375 units promised 2026-04-03, 1 days overdue
- SUP-B: not enough receipts to compare performance on 2026-04-04
- SKU-005 at WH-NA: 4.0 days of cover (175 units)
- SKU-005 at WH-EU: 7.4 days of cover (281 units)

**Proposed actions (require human decision):**

- `ACT-006` expedite_po {'sku': 'SKU-005', 'warehouse': 'WH-APAC'} - Cover is below threshold with no reliable supply. (risk: medium)

### A005: demand spike (medium)

Demand for SKU-002 in NA ran 151.2% above the weekday baseline (2026-03-12 to 2026-03-15). Demand surge is localized to NA. Suggested next steps: reallocate stock (medium risk).

**Evidence gathered by the agent:**

- Demand for SKU-002 in NA ran 151.2% above the weekday baseline (2026-03-12 to 2026-03-15).
- SKU-002 NA: avg demand 106.8/day in window vs 45.2/day prior 4 weeks (+136.1)%
- SKU-002 EU: avg demand 44.5/day in window vs 47.5/day prior 4 weeks (-6.3)%
- SKU-002 APAC: avg demand 96.5/day in window vs 105.8/day prior 4 weeks (-8.7)%
- SKU-002 at WH-NA on 2026-03-15: on-hand 765 units, avg demand 64.6/day, cover 11.8 days
- No open inbound shipments for SKU-002 at WH-NA on 2026-03-15
- SKU-002 at WH-EU: 23.7 days of cover (1153 units)
- SKU-002 at WH-APAC: 23.9 days of cover (2486 units)
- SUP-A: last 21 days mean lateness -0.1 days over 9 receipts; baseline 0.2 days over 18 receipts

**Proposed actions (require human decision):**

- `ACT-007` reallocate_stock {'sku': 'SKU-002', 'from': 'WH-APAC', 'to': 'WH-NA', 'qty': 257} - Local surge; WH-APAC holds 23.9 days of cover. (risk: medium)

### A006: stockout risk (medium)

SKU-004 at WH-EU fell to 0.0 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-08). Likely caused by SUP-B delivery degradation (A002). Suggested next steps: expedite po (medium risk).

*Suspected root cause: A002*

**Evidence gathered by the agent:**

- SKU-004 at WH-EU fell to 0.0 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-08).
- SKU-004 at WH-EU on 2026-04-04: on-hand 369 units, avg demand 101.1/day, cover 3.7 days
- PO-00082: 2600 units promised 2026-04-03, 1 days overdue
- SUP-B: not enough receipts to compare performance on 2026-04-04
- SKU-004 at WH-NA: 3.4 days of cover (158 units)
- SKU-004 at WH-APAC: 3.6 days of cover (234 units)

**Proposed actions (require human decision):**

- `ACT-008` expedite_po {'sku': 'SKU-004', 'warehouse': 'WH-EU'} - Cover is below threshold with no reliable supply. (risk: medium)

### A007: stockout risk (medium)

SKU-005 at WH-NA fell to 1.1 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-07). Likely caused by SUP-B delivery degradation (A002). Suggested next steps: expedite po (medium risk).

*Suspected root cause: A002*

**Evidence gathered by the agent:**

- SKU-005 at WH-NA fell to 1.1 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-07).
- SKU-005 at WH-NA on 2026-04-04: on-hand 175 units, avg demand 43.2/day, cover 4.0 days
- PO-00084: 1100 units promised 2026-04-03, 1 days overdue
- SUP-B: not enough receipts to compare performance on 2026-04-04
- SKU-005 at WH-EU: 7.4 days of cover (281 units)
- SKU-005 at WH-APAC: 3.8 days of cover (341 units)

**Proposed actions (require human decision):**

- `ACT-009` expedite_po {'sku': 'SKU-005', 'warehouse': 'WH-NA'} - Cover is below threshold with no reliable supply. (risk: medium)

### A008: stockout risk (medium)

SKU-006 at WH-NA fell to 0.3 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-08). Likely caused by SUP-B delivery degradation (A002). Suggested next steps: expedite po (medium risk).

*Suspected root cause: A002*

**Evidence gathered by the agent:**

- SKU-006 at WH-NA fell to 0.3 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-08).
- SKU-006 at WH-NA on 2026-04-04: on-hand 390 units, avg demand 89.5/day, cover 4.4 days
- PO-00086: 2325 units promised 2026-04-03, 1 days overdue
- SUP-B: not enough receipts to compare performance on 2026-04-04
- SKU-006 at WH-EU: 3.8 days of cover (175 units)
- SKU-006 at WH-APAC: 3.9 days of cover (266 units)

**Proposed actions (require human decision):**

- `ACT-010` expedite_po {'sku': 'SKU-006', 'warehouse': 'WH-NA'} - Cover is below threshold with no reliable supply. (risk: medium)

### A009: demand drop (medium)

Demand for SKU-005 in EU ran 80.4% below the weekday baseline (2026-03-27 to 2026-03-30). Demand fell sharply versus the weekday baseline; possible stock-out upstream, promotion end, or data feed issue. Suggested next steps: adjust forecast (low risk).

**Evidence gathered by the agent:**

- Demand for SKU-005 in EU ran 80.4% below the weekday baseline (2026-03-27 to 2026-03-30).
- SKU-005 NA: avg demand 43.2/day in window vs 42.8/day prior 4 weeks (+1.2)%
- SKU-005 EU: avg demand 9.5/day in window vs 49.0/day prior 4 weeks (-80.6)%
- SKU-005 APAC: avg demand 86.2/day in window vs 91.5/day prior 4 weeks (-5.7)%
- SKU-005 at WH-EU on 2026-03-30: on-hand 538 units, avg demand 36.6/day, cover 14.7 days
- PO-00080: 1275 units promised 2026-04-02, on schedule
- SKU-005 at WH-NA: 9.2 days of cover (397 units)
- SKU-005 at WH-APAC: 9.1 days of cover (810 units)
- SUP-B: last 21 days mean lateness 1 days over 1 receipts; baseline -0.1 days over 26 receipts

**Proposed actions (require human decision):**

- `ACT-011` adjust_forecast {'sku': 'SKU-005', 'region': 'EU', 'note': 'validate the drop before reducing replenishment'} - Confirm whether the drop is real before acting on it. (risk: low)

### A010: stockout risk (low)

SKU-006 at WH-APAC fell to 0.0 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-08). Likely caused by SUP-B delivery degradation (A002). Suggested next steps: expedite po (medium risk).

*Suspected root cause: A002*

**Evidence gathered by the agent:**

- SKU-006 at WH-APAC fell to 0.0 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-08).
- SKU-006 at WH-APAC on 2026-04-04: on-hand 266 units, avg demand 67.4/day, cover 3.9 days
- PO-00088: 1750 units promised 2026-04-03, 1 days overdue
- SUP-B: not enough receipts to compare performance on 2026-04-04
- SKU-006 at WH-NA: 4.4 days of cover (390 units)
- SKU-006 at WH-EU: 3.8 days of cover (175 units)

**Proposed actions (require human decision):**

- `ACT-012` expedite_po {'sku': 'SKU-006', 'warehouse': 'WH-APAC'} - Cover is below threshold with no reliable supply. (risk: medium)

### A011: stockout risk (low)

SKU-004 at WH-APAC fell to 0.0 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-08). Likely caused by SUP-B delivery degradation (A002). Suggested next steps: expedite po (medium risk).

*Suspected root cause: A002*

**Evidence gathered by the agent:**

- SKU-004 at WH-APAC fell to 0.0 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-08).
- SKU-004 at WH-APAC on 2026-04-04: on-hand 234 units, avg demand 64.6/day, cover 3.6 days
- PO-00083: 1675 units promised 2026-04-03, 1 days overdue
- SUP-B: not enough receipts to compare performance on 2026-04-04
- SKU-004 at WH-NA: 3.4 days of cover (158 units)
- SKU-004 at WH-EU: 3.7 days of cover (369 units)

**Proposed actions (require human decision):**

- `ACT-013` expedite_po {'sku': 'SKU-004', 'warehouse': 'WH-APAC'} - Cover is below threshold with no reliable supply. (risk: medium)

### A012: stockout risk (low)

SKU-004 at WH-NA fell to 0.0 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-09). Likely caused by SUP-B delivery degradation (A002). Suggested next steps: expedite po (medium risk).

*Suspected root cause: A002*

**Evidence gathered by the agent:**

- SKU-004 at WH-NA fell to 0.0 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-09).
- SKU-004 at WH-NA on 2026-04-04: on-hand 158 units, avg demand 46.4/day, cover 3.4 days
- PO-00081: 1175 units promised 2026-04-03, 1 days overdue
- SUP-B: not enough receipts to compare performance on 2026-04-04
- SKU-004 at WH-EU: 3.7 days of cover (369 units)
- SKU-004 at WH-APAC: 3.6 days of cover (234 units)

**Proposed actions (require human decision):**

- `ACT-014` expedite_po {'sku': 'SKU-004', 'warehouse': 'WH-NA'} - Cover is below threshold with no reliable supply. (risk: medium)

### A013: stockout risk (low)

SKU-006 at WH-EU fell to 0.0 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-08). Likely caused by SUP-B delivery degradation (A002). Suggested next steps: expedite po (medium risk).

*Suspected root cause: A002*

**Evidence gathered by the agent:**

- SKU-006 at WH-EU fell to 0.0 days of cover with no on-time inbound supply (2026-04-04 to 2026-04-08).
- SKU-006 at WH-EU on 2026-04-04: on-hand 175 units, avg demand 46.1/day, cover 3.8 days
- PO-00087: 1200 units promised 2026-04-03, 1 days overdue
- SUP-B: not enough receipts to compare performance on 2026-04-04
- SKU-006 at WH-NA: 4.4 days of cover (390 units)
- SKU-006 at WH-APAC: 3.9 days of cover (266 units)

**Proposed actions (require human decision):**

- `ACT-015` expedite_po {'sku': 'SKU-006', 'warehouse': 'WH-EU'} - Cover is below threshold with no reliable supply. (risk: medium)

### A014: stockout risk (low)

SKU-005 at WH-EU fell to 2.3 days of cover with no on-time inbound supply (2026-04-07 to 2026-04-08). Likely caused by SUP-B delivery degradation (A002). Suggested next steps: expedite po (medium risk).

*Suspected root cause: A002*

**Evidence gathered by the agent:**

- SKU-005 at WH-EU fell to 2.3 days of cover with no on-time inbound supply (2026-04-07 to 2026-04-08).
- SKU-005 at WH-EU on 2026-04-07: on-hand 138 units, avg demand 38.1/day, cover 3.6 days
- PO-00080: 1275 units promised 2026-04-02, 5 days overdue
- SUP-B: not enough receipts to compare performance on 2026-04-07
- SKU-005 at WH-NA: 1.1 days of cover (47 units)
- SKU-005 at WH-APAC: 0.6 days of cover (59 units)

**Proposed actions (require human decision):**

- `ACT-016` expedite_po {'sku': 'SKU-005', 'warehouse': 'WH-EU'} - Cover is below threshold with no reliable supply. (risk: medium)

### A015: stockout risk (low)

SKU-005 at WH-NA fell to 4.0 days of cover with no on-time inbound supply (2026-04-30 to 2026-04-30). No on-time inbound supply covers the remaining stock. Supply is overdue. Suggested next steps: expedite po (medium risk).

**Evidence gathered by the agent:**

- SKU-005 at WH-NA fell to 4.0 days of cover with no on-time inbound supply (2026-04-30 to 2026-04-30).
- SKU-005 at WH-NA on 2026-04-30: on-hand 167 units, avg demand 41.9/day, cover 4.0 days
- PO-00108: 1100 units promised 2026-04-29, 1 days overdue
- SUP-B: last 21 days mean lateness 7 days over 2 receipts; baseline 1.6 days over 25 receipts
- SKU-005 at WH-EU: 5.7 days of cover (279 units)
- SKU-005 at WH-APAC: 4.5 days of cover (423 units)

**Proposed actions (require human decision):**

- `ACT-017` expedite_po {'sku': 'SKU-005', 'warehouse': 'WH-NA'} - Cover is below threshold with no reliable supply. (risk: medium)

### A016: stockout risk (low)

SKU-004 at WH-EU fell to 3.7 days of cover with no on-time inbound supply (2026-04-30 to 2026-04-30). No on-time inbound supply covers the remaining stock. Supply is overdue. Suggested next steps: expedite po (medium risk).

**Evidence gathered by the agent:**

- SKU-004 at WH-EU fell to 3.7 days of cover with no on-time inbound supply (2026-04-30 to 2026-04-30).
- SKU-004 at WH-EU on 2026-04-30: on-hand 367 units, avg demand 99.6/day, cover 3.7 days
- PO-00106: 2600 units promised 2026-04-29, 1 days overdue
- SUP-B: last 21 days mean lateness 7 days over 2 receipts; baseline 1.6 days over 25 receipts
- SKU-004 at WH-NA: 4.2 days of cover (196 units)
- SKU-004 at WH-APAC: 4.0 days of cover (256 units)

**Proposed actions (require human decision):**

- `ACT-018` expedite_po {'sku': 'SKU-004', 'warehouse': 'WH-EU'} - Cover is below threshold with no reliable supply. (risk: medium)

### A017: stockout risk (low)

SKU-006 at WH-EU fell to 3.7 days of cover with no on-time inbound supply (2026-04-29 to 2026-04-30). Likely caused by SUP-B delivery degradation (A002). Suggested next steps: expedite po (medium risk).

*Suspected root cause: A002*

**Evidence gathered by the agent:**

- SKU-006 at WH-EU fell to 3.7 days of cover with no on-time inbound supply (2026-04-29 to 2026-04-30).
- SKU-006 at WH-EU on 2026-04-29: on-hand 210 units, avg demand 46.4/day, cover 4.5 days
- PO-00105: 1200 units promised 2026-04-28, 1 days overdue
- SUP-B: last 21 days mean lateness 6.4 days over 8 receipts; baseline 0.2 days over 19 receipts
- SKU-006 at WH-NA: 5.4 days of cover (478 units)
- SKU-006 at WH-APAC: 5.0 days of cover (337 units)

**Proposed actions (require human decision):**

- `ACT-019` expedite_po {'sku': 'SKU-006', 'warehouse': 'WH-EU'} - Cover is below threshold with no reliable supply. (risk: medium)

### A018: stockout risk (low)

SKU-006 at WH-NA fell to 4.3 days of cover with no on-time inbound supply (2026-04-30 to 2026-04-30). No on-time inbound supply covers the remaining stock. Supply is overdue. Suggested next steps: expedite po (medium risk).

**Evidence gathered by the agent:**

- SKU-006 at WH-NA fell to 4.3 days of cover with no on-time inbound supply (2026-04-30 to 2026-04-30).
- SKU-006 at WH-NA on 2026-04-30: on-hand 381 units, avg demand 88.6/day, cover 4.3 days
- PO-00109: 2325 units promised 2026-04-29, 1 days overdue
- SUP-B: last 21 days mean lateness 7 days over 2 receipts; baseline 1.6 days over 25 receipts
- SKU-006 at WH-EU: 3.7 days of cover (168 units)
- SKU-006 at WH-APAC: 4.1 days of cover (272 units)

**Proposed actions (require human decision):**

- `ACT-020` expedite_po {'sku': 'SKU-006', 'warehouse': 'WH-NA'} - Cover is below threshold with no reliable supply. (risk: medium)

### A019: stockout risk (low)

SKU-006 at WH-APAC fell to 4.1 days of cover with no on-time inbound supply (2026-04-30 to 2026-04-30). No on-time inbound supply covers the remaining stock. Supply is overdue. Suggested next steps: expedite po (medium risk).

**Evidence gathered by the agent:**

- SKU-006 at WH-APAC fell to 4.1 days of cover with no on-time inbound supply (2026-04-30 to 2026-04-30).
- SKU-006 at WH-APAC on 2026-04-30: on-hand 272 units, avg demand 66.7/day, cover 4.1 days
- PO-00110: 1750 units promised 2026-04-29, 1 days overdue
- SUP-B: last 21 days mean lateness 7 days over 2 receipts; baseline 1.6 days over 25 receipts
- SKU-006 at WH-NA: 4.3 days of cover (381 units)
- SKU-006 at WH-EU: 3.7 days of cover (168 units)

**Proposed actions (require human decision):**

- `ACT-021` expedite_po {'sku': 'SKU-006', 'warehouse': 'WH-APAC'} - Cover is below threshold with no reliable supply. (risk: medium)

### A020: stockout risk (low)

SKU-004 at WH-APAC fell to 4.0 days of cover with no on-time inbound supply (2026-04-30 to 2026-04-30). No on-time inbound supply covers the remaining stock. Supply is overdue. Suggested next steps: expedite po (medium risk).

**Evidence gathered by the agent:**

- SKU-004 at WH-APAC fell to 4.0 days of cover with no on-time inbound supply (2026-04-30 to 2026-04-30).
- SKU-004 at WH-APAC on 2026-04-30: on-hand 256 units, avg demand 64.8/day, cover 4.0 days
- PO-00107: 1675 units promised 2026-04-29, 1 days overdue
- SUP-B: last 21 days mean lateness 7 days over 2 receipts; baseline 1.6 days over 25 receipts
- SKU-004 at WH-NA: 4.2 days of cover (196 units)
- SKU-004 at WH-EU: 3.7 days of cover (367 units)

**Proposed actions (require human decision):**

- `ACT-022` expedite_po {'sku': 'SKU-004', 'warehouse': 'WH-APAC'} - Cover is below threshold with no reliable supply. (risk: medium)

## Method and limits

- Detectors are statistical (robust z-scores, reconciliation, windowed lateness tests). Thresholds are in `config.py`.
- Confidence scores are ordinal heuristics, not probabilities.
- Value at risk is an estimate from average unit cost; overlapping findings can double count.
- The agent proposes actions only. Nothing is executed without human approval.
