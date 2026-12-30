# FarmFleet Telematics — Agricultural ELD, Route Optimization & Compliance Analytics

**Author:** Jennifer Ellen Jones, M.S. (South Carolina Class A CDL)  
**Stack:** Python (`pandas`, `numpy`) · ELD / Telematics Schema · DOT / FMCSA & Poultry Biosecurity Auditing

## Overview

`farmfleet-telematics` audits Electronic Logging Device (ELD) and engine-bus (J1939) trip records across **54 heavy agricultural transport units**—including bulk poultry-feed tankers, grain hopper-bottom tractors, refrigerated poultry vans, and Class A lowboy equipment haulers.

Unlike generic over-the-road trucking dashboards, agricultural fleet analytics must separate **productive PTO (Power Take-Off) stationary engine hours** (e.g., running hydraulic feed augers at grower bins) from **unscheduled non-PTO idling**, account for the **49 CFR § 395.1(k) 150 air-mile agricultural commodity Hours-of-Service exemption**, and enforce **live-haul / feed-delivery biosecurity washout intervals** between contract farms.

---

## Core Operational Metrics

1. **PTO-Adjusted Idle Fuel Audit:** Isolates non-PTO idle minutes above a 5-minute staging threshold ($\approx 0.85\text{ gal/hr}$ diesel burn) so drivers are not penalized for legitimate auger/hydraulic unloading cycles.
2. **Haversine Route Circuity Ratio:** Compares actual odometer miles against great-circle Haversine distance ($R_{\text{circuity}} = d_{\text{odometer}} / d_{\text{Haversine}}$) to flag rural bridge-weight detours and backhaul consolidation opportunities.
3. **FMCSA HOS & 150 Air-Mile Agricultural Exemption Screening:** Flags 11-hour driving / 14-hour on-duty window exceptions outside the 150 nautical air-mile ($172.6$ statute mile) source radius.
4. **Biosecurity Washout Verification:** Flags poultry-complex and feed-mill dispatches lacking a verified sanitation log prior to entering contract farm perimeters.

---

## Quick Start

```bash
git clone [https://github.com/jenniferellenjones/farmfleet-telematics.git](https://github.com/jenniferellenjones/farmfleet-telematics.git)
cd farmfleet-telematics
pip install -r requirements.txt
python fleet_telematics_analyzer.py
```

### Generated Reports (`./output/`)
- `vehicle_efficiency_scorecard.csv` — Per-tractor mileage, realized MPG, unscheduled idle gallons wasted, route circuity, and biosecurity hold counts across 54 units.
- `fleet_telematics_kpi_summary.csv` — Fleet-wide baseline diesel consumption, recoverable idle + route optimization fuel savings ($\%$), and compliance exception totals.
