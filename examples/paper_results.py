"""Learn how the paper's saved simulations become its reported results.

Run from the repository with ``python examples/paper_results.py``. The first
run downloads the published study through get_study.py. To use a copy already
on disk, add ``--study PATH_TO_EXTRACTED_STUDY``. This example checks saved
results; it does not launch a new physical simulation.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

REPOSITORY = Path(__file__).resolve().parents[1]
MODEL_NAMES = {
    "table_gross": "Manufacturer map",
    "carnot_one_point_fit": "Nominal-fitted Carnot",
    "manufacturer_map": "Manufacturer map",
    "nominal_fitted_carnot": "Nominal-fitted Carnot",
    "common_training_carnot": "Common-training Carnot",
}


def load_tables(study: Path) -> dict[str, pd.DataFrame]:
    """Choose the exact publication tables; missing files raise an error."""
    baseline = study / "extensions/rigor_revision_v1/results"
    revision = study / "extensions/rigor_revision_v1/output_grid_repair_v1/results"
    paths = {
        "catalog": study / "data/manufacturer/carrier_30XWP1012_gross_25knots.csv",
        "history": baseline / "baseline_case_diagnostics.csv",
        "baseline_pairs": baseline / "baseline_pair_diagnostics.csv",
        "intervals": baseline / "explanatory_pair_intervals.csv",
        "cost": baseline / "cost_decomposition.csv",
        "effects": revision / "paired_effects.csv",
        "sensitivity": revision / "robustness_summary.csv",
    }
    return {name: pd.read_csv(path) for name, path in paths.items()}


def catalog_check(catalog: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fit on 25/35/45 C and check both methods on 30/40 C ratings."""
    ratings = catalog[catalog.evaporator_leaving_C.eq(18)]
    ratings = ratings.set_index("condenser_entering_C").sort_index()
    capacity = ratings.cooling_capacity_kW
    measured_cop = ratings.EER_kW_per_kW
    rated_power = capacity / measured_cop

    # COP is cooling delivered / electricity used. Absolute temperatures are K.
    # The source ratings use a 5 K condenser-water rise. The paper assumes
    # a 2 K water-to-refrigerant approach on each side of the Carnot model.
    evaporator_outlet_c = 18
    condenser_water_rise_k = 5
    evaporator_approach_k = 2
    condenser_approach_k = 2
    celsius_to_kelvin = 273.15

    def ideal_cop(condenser_inlet_c):
        evaporating_k = evaporator_outlet_c + celsius_to_kelvin - evaporator_approach_k
        condensing_k = condenser_inlet_c + condenser_water_rise_k + celsius_to_kelvin + condenser_approach_k
        return evaporating_k / (condensing_k - evaporating_k)

    training = [25, 35, 45]
    ratios = measured_cop.loc[training] / np.array([ideal_cop(t) for t in training])
    # Effectiveness scales ideal COP. Relative input-power error at a rating
    # is ratio/effectiveness - 1. This formula minimizes the sum of its square
    # over the three training ratings; the two withheld ratings are not fitted.
    effectiveness = float((ratios**2).sum() / ratios.sum())

    rows = []
    for temperature in [30, 40]:
        # Interpolate capacity and power separately, then divide them.
        interpolated_cop = np.interp(temperature, training, capacity.loc[training]) / np.interp(
            temperature, training, rated_power.loc[training]
        )
        carnot_cop = effectiveness * ideal_cop(temperature)
        observed = float(measured_cop.loc[temperature])
        rows.append({
            "Condenser inlet (C)": temperature,
            "Catalog COP": observed,
            "Map COP": interpolated_cop,
            "Carnot COP": carnot_cop,
            "Map COP error (%)": 100 * (interpolated_cop / observed - 1),
            "Carnot COP error (%)": 100 * (carnot_cop / observed - 1),
        })
    withheld = pd.DataFrame(rows)
    summary = pd.DataFrame({
        "Method": ["Manufacturer interpolation", "Common-training Carnot"],
        "Mean absolute COP error (%)": [
            withheld["Map COP error (%)"].abs().mean(),
            withheld["Carnot COP error (%)"].abs().mean(),
        ],
    })
    assert np.allclose(summary["Mean absolute COP error (%)"], [2.018033, 8.189511], atol=0.000001)
    return withheld, summary


def historical_effects(history: pd.DataFrame, stored_pairs: pd.DataFrame) -> pd.DataFrame:
    """Average separate historical runs before calculating the percentage."""
    full_period = history[history.excluded_initial_hours.eq(0)]
    rows = []
    for (model, event, city), case in full_period.groupby(["model", "event", "location"]):
        event_total = float(case[case.reference_type.eq("actual")].cooling_MWh.iloc[0])
        historical_runs = case[case.reference_type.eq("historical_reference")]
        reference_total = float(historical_runs.cooling_MWh.mean())
        change = 100 * (event_total - reference_total) / reference_total

        stored = stored_pairs[
            stored_pairs.model.eq(model) & stored_pairs.event.eq(event)
            & stored_pairs.location.eq(city) & stored_pairs.excluded_initial_hours.eq(0)
        ].iloc[0]
        assert abs(change - stored.cooling_MWh_difference_pct) < 1e-9
        rows.append({
            "Model": MODEL_NAMES[model], "Event": event, "City": city,
            "Historical years": len(historical_runs),
            "Event electricity (MWh)": event_total,
            "Mean historical electricity (MWh)": reference_total,
            "Electricity change (%)": change,
        })
    return pd.DataFrame(rows)


def water_accounting(history: pd.DataFrame) -> pd.DataFrame:
    """Separate supplied makeup water from losses and stored basin water."""
    selected = history[
        history.excluded_initial_hours.eq(0) & history.event.eq("2019_aug")
        & history.location.eq("Dallas")
    ].copy()
    # Basin mass is kg. Dividing its change by 997 kg/m3 gives inventory m3.
    selected["losses"] = selected.makeup_m3 - (
        selected.final_basin_mass_kg - selected.initial_basin_mass_kg
    ) / 997
    assert np.allclose(selected.losses, selected.inventory_adjusted_losses_m3, atol=1e-8, rtol=0)
    rows = []
    for model, case in selected.groupby("model"):
        event = case[case.reference_type.eq("actual")].iloc[0]
        historical = case[case.reference_type.eq("historical_reference")]
        reference = float(historical.makeup_m3.mean())
        difference = float(event.makeup_m3 - reference)
        rows.append({
            "Model": MODEL_NAMES[model],
            "Event withdrawal (m3)": float(event.makeup_m3),
            "Mean historical withdrawal (m3)": reference,
            "Withdrawal difference (m3)": difference,
            "Withdrawal change (%)": 100 * difference / reference,
            "Inventory-adjusted loss difference (m3)": float(event.losses - historical.losses.mean()),
        })
    return pd.DataFrame(rows)


def price_timing(intervals: pd.DataFrame, stored_cost: pd.DataFrame) -> pd.DataFrame:
    """Use the recorded 15-minute prices to rebuild Houston 2019 cost."""
    selected = intervals[
        intervals.model.eq("table_gross") & intervals.event.eq("2019_aug")
        & intervals.location.eq("Houston")
    ]
    price = selected.price_usd_per_mwh.to_numpy()
    energy_change = selected.cooling_MWh_difference.to_numpy()
    assert len(selected) == 480
    amount = float(price.mean() * energy_change.sum())
    timing = float(np.dot(price - price.mean(), energy_change))
    total = float(np.dot(price, energy_change))
    assert abs(amount + timing - total) < 1e-6
    stored = stored_cost[
        stored_cost.model.eq("table_gross") & stored_cost.event.eq("2019_aug")
        & stored_cost.location.eq("Houston") & stored_cost.excluded_initial_hours.eq(0)
    ].iloc[0]
    assert abs(total - stored.incremental_cost_usd) < 1e-6
    return pd.DataFrame([{
        "Extra electricity (MWh)": float(energy_change.sum()),
        "Extra electricity at mean price (USD)": amount,
        "Price timing contribution (USD)": timing,
        "Net cost difference (USD)": total,
    }])


def calibration_comparison(effects: pd.DataFrame) -> pd.DataFrame:
    """Keep absolute electricity changes distinct from paired-effect shifts."""
    selected = effects[effects.config.eq("baseline") & effects.excluded_initial_hours.eq(0)]
    rows = []
    for (event, city), case in selected.groupby(["event", "location"]):
        nominal = case[case.model.eq("nominal_fitted_carnot")].iloc[0]
        common = case[case.model.eq("common_training_carnot")].iloc[0]
        event_change = 100 * (common.cooling_MWh_actual / nominal.cooling_MWh_actual - 1)
        # Each calibration uses its OWN historical-reference electricity.
        nominal_effect = 100 * (nominal.cooling_MWh_actual / nominal.cooling_MWh_reference_mean - 1)
        common_effect = 100 * (common.cooling_MWh_actual / common.cooling_MWh_reference_mean - 1)
        rows.append({
            "Event": event, "City": city,
            "Event electricity change (%)": event_change,
            "Paired-effect shift (percentage points)": common_effect - nominal_effect,
        })
    assert len(rows) == 4
    return pd.DataFrame(rows)


def sensitivity_and_stop(effects: pd.DataFrame, study: Path) -> tuple[pd.DataFrame, dict]:
    """Keep a failed historical year visible instead of silently dropping it."""
    selected = effects[
        effects.model.eq("manufacturer_map") & effects.excluded_initial_hours.eq(0)
    ]
    view = selected[["event", "location", "config", "status", "cooling_MWh_difference_pct"]].copy()
    view.columns = ["Event", "City", "Setting", "Status", "Electricity change (%)"]
    view["Setting"] = view.Setting.replace({
        "baseline": "Baseline", "fan_lower": "Fan coefficient 1.8 MW",
        "fan_higher": "Fan coefficient 3.0 MW", "floor_lower": "Minimum target 25.5 C",
        "floor_higher": "Minimum target 27 C",
    })
    failures = json.loads((study / "extensions/rigor_revision_v1/results/failure_diagnostics.json").read_text())
    original = failures["original"]
    stop = {
        "city": original["location"], "event": original["event"],
        "historical_year": original["source_year"],
        "controller_target_C": original["last_target_C"],
        "actual_condenser_inlet_C": original["last_condenser_inlet_C"],
        "table_lower_boundary_C": original["source_lower_bound_C"],
    }
    assert not view.Status.eq("success").all()
    return view, stop


def show(title: str, table: pd.DataFrame) -> None:
    print("\n" + title)
    print(table.to_string(index=False, float_format=lambda x: f"{x:,.3f}", na_rep="not available"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, help="Use a previously extracted complete study")
    parser.add_argument("--output", type=Path, help="Save the calculated tables as readable JSON")
    args = parser.parse_args()
    if args.study:
        study = args.study.resolve()
    else:
        sys.path.insert(0, str(REPOSITORY))
        from get_study import get_study_root
        study = get_study_root()
    tables = load_tables(study)
    print("This walkthrough calculates from published outputs; it runs no new simulations.")
    _, summary = catalog_check(tables["catalog"])
    show("1. Check two withheld manufacturer ratings", summary)
    effects = historical_effects(tables["history"], tables["baseline_pairs"])
    show("2. Rebuild the primary historical comparison", effects)
    water = water_accounting(tables["history"])
    cost = price_timing(tables["intervals"], tables["cost"])
    calibration = calibration_comparison(tables["effects"])
    show("3. Account for basin water (Dallas August 2019)", water)
    show("4. Rebuild interval-price timing (Houston August 2019)", cost)
    show("5. Compare two Carnot calibrations", calibration)
    settings, stop = sensitivity_and_stop(tables["effects"], study)
    show("6. Keep incomplete sensitivity comparisons visible", settings)
    print("Unfinished case: Dallas September 2023, historical year 2010.")
    print(f"Controller target: {stop['controller_target_C']:.1f} C; "
          f"actual condenser inlet: {stop['actual_condenser_inlet_C']:.6f} C; "
          f"table starts at {stop['table_lower_boundary_C']:.1f} C.")
    if args.output:
        # DataFrame JSON converts the incomplete setting's NaN to JSON null.
        records = lambda frame: json.loads(frame.to_json(orient="records", double_precision=15))
        report = {
            "all_passed": True, "new_simulations": 0,
            "scope": "Calculations from the published study outputs",
            "catalog_errors": records(summary), "historical_comparisons": records(effects),
            "water_accounting": records(water), "price_timing": records(cost),
            "calibration_comparison": records(calibration), "sensitivity_settings": records(settings),
            "table_boundary_stop": stop,
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        print("Saved result tables:", args.output.name)
    print("\nAll calculation checks passed. These checks do not establish field accuracy.")


if __name__ == "__main__":
    main()
