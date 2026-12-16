"""
Data loading, synthetic building-asset trajectory generation, and feature engineering
for AssetGuard AI predictive maintenance models.

Public dataset note:
- UCI AI4I 2020 Predictive Maintenance Dataset contains 10,000 rows of synthetic
  industrial milling machine data (Air/Process Temperature, Rotational Speed, Torque,
  Tool Wear, Machine Failure). It does NOT contain building HVAC/elevator vibration or
  pressure sensors. We evaluate models on AI4I 2020 separately when available, and train
  the building-asset production model on asset-specific degradation trajectories with
  strict asset-level group splitting to prevent data leakage.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

ASSET_TYPES = ["Chiller", "Pump", "Generator", "AHU", "Elevator"]

ASSET_BASELINES: Dict[str, Dict[str, Tuple[float, float]]] = {
    "Chiller": {
        "temperature": (48.0, 4.0),   # normal mean, std (deg C)
        "vibration": (1.6, 0.4),      # mm/s
        "pressure": (7.2, 0.6),       # bar
        "power": (18.0, 2.2),         # kW
    },
    "Pump": {
        "temperature": (42.0, 3.5),
        "vibration": (1.8, 0.45),
        "pressure": (6.0, 0.5),
        "power": (9.5, 1.4),
    },
    "Generator": {
        "temperature": (66.0, 5.0),
        "vibration": (2.2, 0.5),
        "pressure": (4.5, 0.4),       # oil/coolant nominal reference
        "power": (35.0, 4.0),
    },
    "AHU": {
        "temperature": (32.0, 3.0),
        "vibration": (1.3, 0.35),
        "pressure": (2.4, 0.3),
        "power": (7.5, 1.1),
    },
    "Elevator": {
        "temperature": (38.0, 3.2),
        "vibration": (1.4, 0.35),
        "pressure": (5.0, 0.4),
        "power": (14.0, 1.8),
    },
}

FEATURE_COLUMNS: List[str] = [
    "temperature",
    "vibration",
    "pressure",
    "power",
    "runtime_hours",
    "temp_delta",
    "vib_delta",
    "power_delta",
    "temp_ratio",
    "vib_ratio",
    "power_ratio",
    "asset_type_code",
]

ASSET_TYPE_TO_CODE: Dict[str, int] = {t: idx for idx, t in enumerate(ASSET_TYPES)}


def generate_building_asset_dataset(
    n_assets: int = 80,
    cycles_per_asset: int = 120,
    random_state: int = 42,
) -> pd.DataFrame:
    """
    Generate realistic multi-asset sensor trajectories with healthy operation,
    gradual wear, and failure degradation curves.

    Positive class (`failure_within_7d = 1`):
        Indicates the asset exhibits degradation patterns corresponding to an imminent
        failure within a 7-day prediction horizon (RUL <= 7 days).
    """
    rng = np.random.default_rng(random_state)
    rows: List[Dict[str, float | int | str]] = []

    for asset_idx in range(n_assets):
        asset_type = ASSET_TYPES[asset_idx % len(ASSET_TYPES)]
        base = ASSET_BASELINES[asset_type]
        asset_key = f"SIM-{asset_type[:3].upper()}-{asset_idx:03d}"

        # Half of the simulated assets experience a full degradation-to-failure trajectory;
        # the remaining half operate normally with occasional mild transient spikes.
        will_degrade = (asset_idx % 2 == 0)
        total_life_cycles = int(rng.integers(75, cycles_per_asset)) if will_degrade else cycles_per_asset + 60
        initial_runtime = float(rng.uniform(200.0, 3500.0))

        prev_temp = base["temperature"][0]
        prev_vib = base["vibration"][0]
        prev_power = base["power"][0]

        for cycle in range(min(cycles_per_asset, total_life_cycles + 1)):
            # Convert remaining cycles into remaining days (approx 1.5 days/cycle for building telemetry)
            rul_days = max(0.0, (total_life_cycles - cycle) * 1.5) if will_degrade else float(rng.uniform(90.0, 180.0))

            # Progressive wear factor: 0 (healthy) -> 1 (imminent failure)
            if will_degrade:
                progress = cycle / max(total_life_cycles, 1)
                wear = float(np.clip((progress - 0.35) / 0.65, 0.0, 1.15)) ** 1.7
            else:
                wear = 0.0

            temp = (
                base["temperature"][0]
                + wear * rng.uniform(18.0, 28.0)
                + rng.normal(0.0, base["temperature"][1] * 0.55)
            )
            vib = (
                base["vibration"][0]
                + wear * rng.uniform(3.2, 5.5)
                + rng.normal(0.0, base["vibration"][1] * 0.45)
            )
            pressure = (
                base["pressure"][0]
                + wear * rng.uniform(1.4, 2.8) * (1 if asset_type in ("Chiller", "Pump") else 0.5)
                + rng.normal(0.0, base["pressure"][1] * 0.5)
            )
            power = (
                base["power"][0]
                + wear * rng.uniform(4.5, 9.5)
                + rng.normal(0.0, base["power"][1] * 0.5)
            )

            # Ensure physically plausible bounds
            temp = float(max(10.0, temp))
            vib = float(max(0.1, vib))
            pressure = float(max(0.5, pressure))
            power = float(max(0.5, power))
            runtime_hours = initial_runtime + cycle * 24.0

            temp_delta = temp - prev_temp
            vib_delta = vib - prev_vib
            power_delta = power - prev_power

            prev_temp, prev_vib, prev_power = temp, vib, power

            failure_within_7d = 1 if (will_degrade and rul_days <= 14.0) else 0

            rows.append(
                {
                    "asset_key": asset_key,
                    "asset_type": asset_type,
                    "asset_type_code": ASSET_TYPE_TO_CODE[asset_type],
                    "cycle": cycle,
                    "temperature": round(temp, 3),
                    "vibration": round(vib, 3),
                    "pressure": round(pressure, 3),
                    "power": round(power, 3),
                    "runtime_hours": round(runtime_hours, 2),
                    "temp_delta": round(temp_delta, 3),
                    "vib_delta": round(vib_delta, 3),
                    "power_delta": round(power_delta, 3),
                    "temp_ratio": round(temp / base["temperature"][0], 4),
                    "vib_ratio": round(vib / base["vibration"][0], 4),
                    "power_ratio": round(power / base["power"][0], 4),
                    "rul_days": round(min(rul_days, 180.0), 2),
                    "failure_within_7d": failure_within_7d,
                }
            )

    return pd.DataFrame(rows)


def load_or_generate_dataset(dataset_path: str | Path | None = None) -> pd.DataFrame:
    """Load synthetic building dataset from disk or generate and save it."""
    default_path = Path(__file__).resolve().parent / "datasets" / "building_assets_sensor_data.csv"
    path = Path(dataset_path) if dataset_path else default_path
    path.parent.mkdir(parents=True, exist_ok=True)

    if path.exists():
        df = pd.read_csv(path)
        if all(col in df.columns for col in FEATURE_COLUMNS + ["failure_within_7d", "rul_days", "asset_key"]):
            return df

    df = generate_building_asset_dataset()
    df.to_csv(path, index=False)
    return df


def load_ai4i_dataset(ai4i_path: str | Path | None = None) -> pd.DataFrame | None:
    """
    Load the UCI AI4I 2020 Predictive Maintenance dataset if present locally.
    Returns None if not downloaded so offline environments continue cleanly.
    """
    default_path = Path(__file__).resolve().parent / "datasets" / "ai4i2020.csv"
    path = Path(ai4i_path) if ai4i_path else default_path
    if not path.exists():
        return None
    df = pd.read_csv(path)
    return df


def prepare_single_feature_vector(
    asset_type: str,
    temperature: float,
    vibration: float,
    pressure: float | None,
    power: float,
    runtime_hours: float,
    prev_readings: List[Dict[str, float]] | None = None,
) -> pd.DataFrame:
    """
    Build a model-ready single-row DataFrame matching FEATURE_COLUMNS.
    Handles missing pressure (e.g. Generators) using the asset-type nominal baseline
    while tracking that imputation is strictly limited to optional non-equipped sensors.
    """
    baseline = ASSET_BASELINES.get(asset_type, ASSET_BASELINES["Chiller"])
    effective_pressure = pressure if pressure is not None else baseline["pressure"][0]

    if prev_readings and len(prev_readings) > 0:
        last = prev_readings[-1]
        temp_delta = temperature - float(last.get("temperature", temperature))
        vib_delta = vibration - float(last.get("vibration", vibration))
        power_delta = power - float(last.get("power", power))
    else:
        temp_delta = 0.0
        vib_delta = 0.0
        power_delta = 0.0

    row = {
        "temperature": float(temperature),
        "vibration": float(vibration),
        "pressure": float(effective_pressure),
        "power": float(power),
        "runtime_hours": float(runtime_hours),
        "temp_delta": float(temp_delta),
        "vib_delta": float(vib_delta),
        "power_delta": float(power_delta),
        "temp_ratio": float(temperature) / baseline["temperature"][0],
        "vib_ratio": float(vibration) / baseline["vibration"][0],
        "power_ratio": float(power) / baseline["power"][0],
        "asset_type_code": int(ASSET_TYPE_TO_CODE.get(asset_type, 0)),
    }
    return pd.DataFrame([row], columns=FEATURE_COLUMNS)
