"""
FarmFleet Telematics — Agricultural ELD, Idle-Fuel, DOT/FMCSA HOS & Biosecurity Route Auditor
Author: Jennifer Ellen Jones, M.S. (SC Class A CDL)

Analyzes 54 agricultural heavy-duty vehicles (bulk poultry feed tankers, hopper-bottom grain trailers,
and Class A lowboy equipment transports) across South Carolina & Southeast corridors to quantify:
1. Non-PTO excessive idling fuel waste vs. active PTO auger/unloading duty.
2. Haversine crow-flies vs. actual odometer detour factors and fuel efficiency (MPG).
3. DOT/FMCSA 49 CFR Part 395 Hours-of-Service (11-hr driving / 14-hr on-duty) compliance flags
   (accounting for 150 air-mile agricultural commodity exemption eligibility).
4. Poultry & livestock biosecurity trailer-washout verification before cross-farm dispatches.
"""

import math
from pathlib import Path
import numpy as np
import pandas as pd


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r_miles = 3958.7613
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * (math.sin(dlon / 2.0) ** 2)
    return 2.0 * r_miles * math.asin(math.sqrt(a))


def generate_eld_trip_logs(n_vehicles: int = 54, trips_per_unit: int = 8, seed: int = 2024) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    equipment_types = [
        ("Bulk_Feed_Tandem", 5.8, True),
        ("Grain_Hopper_Tractor", 6.1, False),
        ("ClassA_Lowboy_Equipment", 5.1, False),
        ("Refrigerated_Poultry_Van", 6.0, True),
    ]
    hubs = [
        ("Batesburg_Feed_Mill", 33.907, -81.547),
        ("Columbia_Ag_Depot", 33.978, -81.018),
        ("Orangeburg_Grain_Terminal", 33.491, -80.855),
        ("Sumter_Grower_Cluster", 33.920, -80.341),
        ("Newberry_Poultry_Complex", 34.274, -81.618),
        ("Florence_Coop_Hub", 34.195, -79.762),
    ]

    records = []
    for v in range(1, n_vehicles + 1):
        eq_type, base_mpg, biosec_sensitive = equipment_types[v % len(equipment_types)]
        unit_id = f"SC-AG-{v:03d}"

        for t in range(1, trips_per_unit + 1):
            orig, dest = rng.choice(len(hubs), size=2, replace=False)
            o_name, o_lat, o_lon = hubs[orig]
            d_name, d_lat, d_lon = hubs[dest]

            straight_mi = haversine_miles(o_lat, o_lon, d_lat, d_lon)
            road_circuity = float(rng.uniform(1.16, 1.48))
            actual_miles = round(max(18.0, straight_mi * road_circuity), 1)

            drive_hrs = round(actual_miles / float(rng.uniform(41.0, 54.0)), 2)
            pto_unload_idle_min = round(float(rng.uniform(18.0, 42.0)) if "Feed" in eq_type else float(rng.uniform(0.0, 10.0)), 1)
            unscheduled_idle_min = round(float(rng.exponential(24.0)), 1)
            on_duty_hrs = round(drive_hrs + (pto_unload_idle_min + unscheduled_idle_min) / 60.0 + float(rng.uniform(0.6, 1.8)), 2)

            # Heavy diesel idle burn ~0.85 gal/hr
            moving_fuel_gal = actual_miles / float(rng.normal(base_mpg, 0.35))
            idle_fuel_waste_gal = (unscheduled_idle_min / 60.0) * 0.85
            pto_fuel_gal = (pto_unload_idle_min / 60.0) * 1.05
            total_fuel_gal = round(max(2.5, moving_fuel_gal + idle_fuel_waste_gal + pto_fuel_gal), 2)

            within_150_air_miles = straight_mi <= 172.6  # 150 nautical air-miles = 172.6 statute miles
            hos_alert = (drive_hrs > 11.0 or on_duty_hrs > 14.0) and (not within_150_air_miles)
            washout_verified = True if not biosec_sensitive else bool(rng.random() > 0.03)

            records.append(
                {
                    "trip_id": f"{unit_id}-T{t:02d}",
                    "vehicle_id": unit_id,
                    "equipment_class": eq_type,
                    "origin": o_name,
                    "destination": d_name,
                    "crow_flies_miles": round(straight_mi, 1),
                    "odometer_miles": actual_miles,
                    "route_circuity_ratio": round(actual_miles / max(straight_mi, 1.0), 3),
                    "drive_hours": drive_hrs,
                    "on_duty_hours": on_duty_hrs,
                    "pto_active_idle_min": pto_unload_idle_min,
                    "unscheduled_idle_min": unscheduled_idle_min,
                    "total_diesel_gal": total_fuel_gal,
                    "unscheduled_idle_fuel_gal": round(idle_fuel_waste_gal, 2),
                    "ag_150_airmile_exempt": within_150_air_miles,
                    "fmcsa_hos_exception": hos_alert,
                    "biosecurity_washout_ok": washout_verified,
                }
            )
    return pd.DataFrame(records)


def summarize_fleet_optimization(logs: pd.DataFrame, diesel_price_usd: float = 3.65) -> tuple[pd.DataFrame, dict]:
    by_unit = (
        logs.groupby(["vehicle_id", "equipment_class"])
        .agg(
            trips=("trip_id", "count"),
            total_miles=("odometer_miles", "sum"),
            total_diesel_gal=("total_diesel_gal", "sum"),
            unscheduled_idle_min=("unscheduled_idle_min", "sum"),
            idle_waste_gal=("unscheduled_idle_fuel_gal", "sum"),
            mean_circuity=("route_circuity_ratio", "mean"),
            biosecurity_holds=("biosecurity_washout_ok", lambda s: int((~s).sum())),
        )
        .reset_index()
    )
    by_unit["realized_mpg"] = (by_unit["total_miles"] / by_unit["total_diesel_gal"]).round(2)

    # Savings from capping unscheduled non-PTO idle at 5 min/trip + trimming high-circuity (>1.32) detours to 1.24
    capped_idle_saved_gal = (
        np.maximum(0.0, logs["unscheduled_idle_min"] - 5.0) / 60.0 * 0.85
    ).sum()
    excess_route_miles = np.maximum(0.0, logs["odometer_miles"] - logs["crow_flies_miles"] * 1.24).sum()
    route_saved_gal = excess_route_miles / 5.75
    total_saved_gal = float(capped_idle_saved_gal + route_saved_gal)
    total_fuel = float(logs["total_diesel_gal"].sum())

    kpis = {
        "Vehicles_Analyzed": int(logs["vehicle_id"].nunique()),
        "Total_Trips_Audited": len(logs),
        "Total_Fleet_Miles": round(float(logs["odometer_miles"].sum()), 1),
        "Baseline_Diesel_Gallons": round(total_fuel, 1),
        "Recoverable_Diesel_Gallons": round(total_saved_gal, 1),
        "Projected_Fuel_Reduction_Pct": round((total_saved_gal / total_fuel) * 100.0, 2),
        "Projected_Cost_Savings_USD": round(total_saved_gal * diesel_price_usd, 2),
        "FMCSA_HOS_Alerts": int(logs["fmcsa_hos_exception"].sum()),
        "Biosecurity_Washout_Flags": int((~logs["biosecurity_washout_ok"]).sum()),
    }
    return by_unit.round(2), kpis


def main() -> None:
    out_dir = Path("output")
    out_dir.mkdir(exist_ok=True)

    logs = generate_eld_trip_logs()
    by_unit, kpis = summarize_fleet_optimization(logs)

    by_unit.to_csv(out_dir / "vehicle_efficiency_scorecard.csv", index=False)
    pd.DataFrame([kpis]).to_csv(out_dir / "fleet_telematics_kpi_summary.csv", index=False)

    print("=== FarmFleet ELD Telematics & Compliance Summary ===")
    for k, v in kpis.items():
        print(f"  {k}: {v}")
    print("\nTop 6 Highest Idle-Waste Units:")
    print(by_unit.sort_values("idle_waste_gal", ascending=False).head(6).to_string(index=False))


if __name__ == "__main__":
    main()
