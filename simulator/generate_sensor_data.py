"""
Realistic IoT Sensor Simulator for AssetGuard AI.

Streams asset-specific telemetry to POST /api/readings/ingest through the live
FastAPI backend so validation, ML predictions, SHAP, RUL, alerts, and WebSocket
dashboard updates execute end-to-end.

Supports:
- Healthy operational variation
- Gradual degradation mode (increasing temperature, vibration, power draw)
- Abnormal/failure-pattern spikes
- Configurable assets, interval, reading count, selected asset, and simulation speed
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np
import requests

ASSET_PROFILES: Dict[str, Dict[str, tuple[float, float]]] = {
    "Chiller": {"temperature": (48.0, 1.6), "vibration": (1.6, 0.2), "pressure": (7.2, 0.3), "power": (18.0, 0.9)},
    "Pump": {"temperature": (42.0, 1.4), "vibration": (1.8, 0.2), "pressure": (6.0, 0.25), "power": (9.5, 0.6)},
    "Generator": {"temperature": (66.0, 2.0), "vibration": (2.2, 0.25), "pressure": (0.0, 0.0), "power": (35.0, 1.5)},
    "AHU": {"temperature": (32.0, 1.2), "vibration": (1.3, 0.15), "pressure": (2.4, 0.15), "power": (7.5, 0.5)},
    "Elevator": {"temperature": (38.0, 1.3), "vibration": (1.4, 0.15), "pressure": (5.0, 0.2), "power": (14.0, 0.7)},
}


def authenticate(base_url: str, email: str, password: str) -> str:
    resp = requests.post(
        f"{base_url.rstrip('/')}/api/auth/login",
        json={"email": email, "password": password},
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def fetch_assets(base_url: str, token: str) -> List[Dict[str, Any]]:
    resp = requests.get(
        f"{base_url.rstrip('/')}/api/assets",
        headers={"Authorization": f"Bearer {token}"},
        timeout=10,
    )
    resp.raise_for_status()
    return [a for a in resp.json() if a.get("operational_status") != "INACTIVE"]


def generate_reading_payload(
    asset: Dict[str, Any],
    step: int,
    total_steps: int,
    degrade: bool,
    rng: np.random.Generator,
    runtime_offset: float,
) -> Dict[str, Any]:
    atype = asset["asset_type"]
    profile = ASSET_PROFILES.get(atype, ASSET_PROFILES["Chiller"])
    wear = ((step / max(total_steps - 1, 1)) ** 1.4) if degrade else 0.0

    temp = profile["temperature"][0] + wear * 28.0 + rng.normal(0.0, profile["temperature"][1])
    vib = profile["vibration"][0] + wear * 4.4 + rng.normal(0.0, profile["vibration"][1])
    power = profile["power"][0] + wear * 9.5 + rng.normal(0.0, profile["power"][1])

    pressure: Optional[float]
    if atype == "Generator":
        pressure = None
    else:
        pressure = round(float(max(0.5, profile["pressure"][0] + wear * 2.1 + rng.normal(0.0, profile["pressure"][1]))), 2)

    return {
        "asset_id": asset["id"],
        "temperature": round(float(max(5.0, temp)), 2),
        "vibration": round(float(max(0.1, vib)), 2),
        "pressure": pressure,
        "power": round(float(max(1.0, power)), 2),
        "runtime_hours": round(float(runtime_offset + step * 2.0), 1),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "simulator",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="AssetGuard AI Live Sensor Simulator")
    parser.add_argument("--api-url", default=os.getenv("API_URL", "http://localhost:8000"))
    parser.add_argument("--email", default=os.getenv("DEMO_ADMIN_EMAIL", "admin@assetguard.local"))
    parser.add_argument("--password", default=os.getenv("DEMO_ADMIN_PASSWORD", "Admin@AssetGuard2026!"))
    parser.add_argument("--num-assets", type=int, default=5, help="Max assets to simulate")
    parser.add_argument("--asset-code", default=None, help="Target a specific asset_code (e.g. CH-001)")
    parser.add_argument("--readings", type=int, default=10, help="Number of cycles per asset")
    parser.add_argument("--interval", type=float, default=2.0, help="Base seconds between cycles")
    parser.add_argument("--speed", type=float, default=1.0, help="Simulation speed multiplier (e.g. 2.0 = 2x faster)")
    parser.add_argument("--degrade", action="store_true", help="Enable gradual degradation mode")
    parser.add_argument("--degrade-asset", default="CH-001", help="Asset code to degrade progressively")
    args = parser.parse_args()

    rng = np.random.default_rng(42)
    print(f"Connecting to AssetGuard AI backend at {args.api_url}...")
    token = authenticate(args.api_url, args.email, args.password)
    assets = fetch_assets(args.api_url, token)

    if args.asset_code:
        assets = [a for a in assets if a["asset_code"].upper() == args.asset_code.upper()]
    else:
        assets = assets[: args.num_assets]

    if not assets:
        print("No matching active assets found.")
        sys.exit(1)

    headers = {"Authorization": f"Bearer {token}"}
    sleep_secs = max(0.2, args.interval / max(args.speed, 0.1))

    print(f"Simulating {len(assets)} asset(s) for {args.readings} cycle(s) (interval={sleep_secs:.2f}s)...")
    for step in range(args.readings):
        for asset in assets:
            is_degrading = args.degrade or (asset["asset_code"].upper() == args.degrade_asset.upper())
            payload = generate_reading_payload(
                asset=asset,
                step=step,
                total_steps=args.readings,
                degrade=is_degrading,
                rng=rng,
                runtime_offset=2000.0 + asset["id"] * 150.0,
            )
            resp = requests.post(
                f"{args.api_url.rstrip('/')}/api/readings/ingest",
                json=payload,
                headers=headers,
                timeout=10,
            )
            if resp.status_code in (200, 201):
                data = resp.json()
                pred = data.get("prediction") or {}
                print(
                    f"[Step {step + 1}/{args.readings}] {asset['asset_code']} | "
                    f"T={payload['temperature']}°C V={payload['vibration']}mm/s | "
                    f"Health={pred.get('health_score')} ({pred.get('risk_category')}) | "
                    f"Alerts={len(data.get('alerts_triggered', []))}"
                )
            else:
                print(f"[Step {step + 1}] {asset['asset_code']} rejected ({resp.status_code}): {resp.text}")
        if step < args.readings - 1:
            time.sleep(sleep_secs)


if __name__ == "__main__":
    main()
