"""Maintenance recommendation engine using local Ollama LLM with deterministic fallback."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.config import get_settings

ASSET_SPECIFIC_GUIDANCE = {
    "Chiller": {
        "vibration": "Inspect compressor motor bearings, shaft alignment, and mounting isolators.",
        "temperature": "Check condenser/evaporator heat transfer, refrigerant charge, and cooling water flow.",
        "pressure": "Verify expansion valve operation, refrigerant loop pressure, and strainer cleanliness.",
        "power": "Inspect compressor amp draw, VFD harmonics, and fouling on condenser tubes.",
    },
    "Pump": {
        "vibration": "Inspect impeller balance, mechanical seal wear, and pump-motor coupling alignment.",
        "temperature": "Check bearing lubrication and verify adequate suction flow to prevent cavitation.",
        "pressure": "Inspect check valves, suction strainer blockage, and discharge header pressure.",
        "power": "Evaluate motor current draw against pump curve and check for binding.",
    },
    "Generator": {
        "vibration": "Inspect engine mounts, alternator coupling, and cylinder misfire indicators.",
        "temperature": "Check radiator coolant level, thermostat operation, and exhaust thermal load.",
        "pressure": "Verify lubrication oil pressure and fuel rail integrity.",
        "power": "Inspect alternator windings, voltage regulator stability, and load bank balance.",
    },
    "AHU": {
        "vibration": "Check supply/return fan belt tension, blower wheel balance, and pillow-block bearings.",
        "temperature": "Inspect fan motor thermal load, damper actuators, and heating/cooling coil valves.",
        "pressure": "Inspect air filters for differential pressure buildup and ductwork restrictions.",
        "power": "Evaluate VFD fan drive current and motor winding resistance.",
    },
    "Elevator": {
        "vibration": "Inspect hoistway guide shoes, traction sheave grooves, and counterweight rollers.",
        "temperature": "Check traction motor ventilation, brake coil heat, and machine-room cooling.",
        "pressure": "Verify hydraulic buffer/valve assembly pressure if applicable.",
        "power": "Inspect regenerative drive current draw, brake release timing, and hoist motor load.",
    },
}


def build_deterministic_recommendation(context: Dict[str, Any]) -> str:
    """Generate an asset-specific, safety-aware fallback recommendation without an LLM."""
    asset_type = context.get("asset_type", "Equipment")
    asset_code = context.get("asset_code", "Asset")
    risk = context.get("risk_category", "WATCH")
    prob_pct = round(float(context.get("failure_probability") or 0.0) * 100, 1)
    rul_days = context.get("rul_days")
    shap_factors: List[Dict[str, Any]] = context.get("shap_factors") or []

    risk_drivers = [f for f in shap_factors if f.get("impact") == "increased_risk"][:3]
    guidance_map = ASSET_SPECIFIC_GUIDANCE.get(asset_type, ASSET_SPECIFIC_GUIDANCE["Chiller"])

    action_items: List[str] = []
    for drv in risk_drivers:
        feat = drv.get("feature", "")
        for key, advice in guidance_map.items():
            if key in feat and advice not in action_items:
                action_items.append(advice)

    if not action_items:
        action_items.append(
            f"Perform a standard preventive inspection of {asset_type.lower()} mechanical and electrical subsystems."
        )

    rul_note = f" Estimated remaining useful life is approximately {rul_days} days (model-based estimate)." if rul_days else ""
    urgency = (
        "Schedule corrective inspection promptly and prepare a maintenance work order."
        if risk == "CRITICAL"
        else ("Monitor closely and plan preventive maintenance during the next service window." if risk == "WATCH" else "Continue routine monitoring schedule.")
    )

    drivers_text = ", ".join(f.get("label", f.get("feature", "")) for f in risk_drivers) or "baseline operating telemetry"

    return (
        f"Advisory for {asset_code} ({asset_type} — {risk}, {prob_pct}% predicted 7-day failure risk):{rul_note} "
        f"Primary risk contributors identified by the model: {drivers_text}. "
        f"Recommended checks: {' '.join(action_items)} {urgency} "
        f"Safety notice: Follow lockout/tagout (LOTO) and PPE procedures before physical inspection; "
        f"this automated advisory supports engineering review and is not a confirmed diagnosis."
    )


def generate_maintenance_recommendation(context: Dict[str, Any]) -> Tuple[str, str]:
    """
    Generate maintenance recommendation using local Ollama when available,
    returning (recommendation_text, source) where source is 'ollama' or 'fallback'.
    """
    settings = get_settings()
    fallback_text = build_deterministic_recommendation(context)

    prompt = (
        "You are a reliability engineering assistant. Based ONLY on the structured telemetry and "
        "model outputs below, write a concise (3-4 sentences) plain-language maintenance recommendation. "
        "Do NOT invent maintenance history, include a safety reminder (LOTO), and do NOT present the "
        "recommendation as a confirmed diagnosis.\n\n"
        f"Context JSON:\n{json.dumps(context, default=str)}"
    )

    try:
        with httpx.Client(timeout=httpx.Timeout(2.5, connect=0.3)) as client:
            resp = client.post(
                f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/generate",
                json={
                    "model": settings.OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False,
                },
            )
            if resp.status_code == 200:
                data = resp.json()
                text = (data.get("response") or "").strip()
                if len(text) >= 25:
                    return text, "ollama"
    except Exception:
        pass

    return fallback_text, "fallback"
