"""Asset-category specific sensor operating ranges and validation defaults."""

from __future__ import annotations

from typing import Dict, List

DEFAULT_SENSOR_CONFIGS: Dict[str, List[Dict]] = {
    "Chiller": [
        {"sensor_type": "temperature", "min_valid": 2.0, "max_valid": 130.0, "warning_threshold": 65.0, "critical_threshold": 75.0, "staleness_minutes": 60, "unit": "°C"},
        {"sensor_type": "vibration", "min_valid": 0.0, "max_valid": 25.0, "warning_threshold": 3.5, "critical_threshold": 5.0, "staleness_minutes": 60, "unit": "mm/s"},
        {"sensor_type": "pressure", "min_valid": 0.5, "max_valid": 30.0, "warning_threshold": 9.0, "critical_threshold": 11.0, "staleness_minutes": 60, "unit": "bar"},
        {"sensor_type": "power", "min_valid": 0.0, "max_valid": 150.0, "warning_threshold": 24.0, "critical_threshold": 29.0, "staleness_minutes": 60, "unit": "kW"},
        {"sensor_type": "runtime_hours", "min_valid": 0.0, "max_valid": 200000.0, "warning_threshold": 40000.0, "critical_threshold": 60000.0, "staleness_minutes": 60, "unit": "hrs"},
    ],
    "Pump": [
        {"sensor_type": "temperature", "min_valid": 2.0, "max_valid": 120.0, "warning_threshold": 60.0, "critical_threshold": 72.0, "staleness_minutes": 60, "unit": "°C"},
        {"sensor_type": "vibration", "min_valid": 0.0, "max_valid": 25.0, "warning_threshold": 3.8, "critical_threshold": 5.5, "staleness_minutes": 60, "unit": "mm/s"},
        {"sensor_type": "pressure", "min_valid": 0.2, "max_valid": 25.0, "warning_threshold": 8.0, "critical_threshold": 10.0, "staleness_minutes": 60, "unit": "bar"},
        {"sensor_type": "power", "min_valid": 0.0, "max_valid": 80.0, "warning_threshold": 14.0, "critical_threshold": 18.0, "staleness_minutes": 60, "unit": "kW"},
        {"sensor_type": "runtime_hours", "min_valid": 0.0, "max_valid": 200000.0, "warning_threshold": 35000.0, "critical_threshold": 55000.0, "staleness_minutes": 60, "unit": "hrs"},
    ],
    "Generator": [
        {"sensor_type": "temperature", "min_valid": 5.0, "max_valid": 150.0, "warning_threshold": 85.0, "critical_threshold": 98.0, "staleness_minutes": 60, "unit": "°C"},
        {"sensor_type": "vibration", "min_valid": 0.0, "max_valid": 30.0, "warning_threshold": 4.2, "critical_threshold": 6.0, "staleness_minutes": 60, "unit": "mm/s"},
        {"sensor_type": "pressure", "min_valid": 0.2, "max_valid": 20.0, "warning_threshold": 6.5, "critical_threshold": 8.0, "staleness_minutes": 60, "unit": "bar"},
        {"sensor_type": "power", "min_valid": 0.0, "max_valid": 500.0, "warning_threshold": 44.0, "critical_threshold": 52.0, "staleness_minutes": 60, "unit": "kW"},
        {"sensor_type": "runtime_hours", "min_valid": 0.0, "max_valid": 200000.0, "warning_threshold": 25000.0, "critical_threshold": 40000.0, "staleness_minutes": 60, "unit": "hrs"},
    ],
    "AHU": [
        {"sensor_type": "temperature", "min_valid": 0.0, "max_valid": 95.0, "warning_threshold": 48.0, "critical_threshold": 58.0, "staleness_minutes": 60, "unit": "°C"},
        {"sensor_type": "vibration", "min_valid": 0.0, "max_valid": 20.0, "warning_threshold": 3.0, "critical_threshold": 4.5, "staleness_minutes": 60, "unit": "mm/s"},
        {"sensor_type": "pressure", "min_valid": 0.1, "max_valid": 15.0, "warning_threshold": 4.0, "critical_threshold": 5.2, "staleness_minutes": 60, "unit": "bar"},
        {"sensor_type": "power", "min_valid": 0.0, "max_valid": 60.0, "warning_threshold": 11.5, "critical_threshold": 15.0, "staleness_minutes": 60, "unit": "kW"},
        {"sensor_type": "runtime_hours", "min_valid": 0.0, "max_valid": 200000.0, "warning_threshold": 45000.0, "critical_threshold": 65000.0, "staleness_minutes": 60, "unit": "hrs"},
    ],
    "Elevator": [
        {"sensor_type": "temperature", "min_valid": 0.0, "max_valid": 110.0, "warning_threshold": 54.0, "critical_threshold": 66.0, "staleness_minutes": 60, "unit": "°C"},
        {"sensor_type": "vibration", "min_valid": 0.0, "max_valid": 20.0, "warning_threshold": 3.2, "critical_threshold": 4.8, "staleness_minutes": 60, "unit": "mm/s"},
        {"sensor_type": "pressure", "min_valid": 0.2, "max_valid": 25.0, "warning_threshold": 6.8, "critical_threshold": 8.5, "staleness_minutes": 60, "unit": "bar"},
        {"sensor_type": "power", "min_valid": 0.0, "max_valid": 120.0, "warning_threshold": 20.0, "critical_threshold": 25.0, "staleness_minutes": 60, "unit": "kW"},
        {"sensor_type": "runtime_hours", "min_valid": 0.0, "max_valid": 200000.0, "warning_threshold": 40000.0, "critical_threshold": 60000.0, "staleness_minutes": 60, "unit": "hrs"},
    ],
}

# Generator does not require a pressure sensor; other categories require core sensors.
REQUIRED_SENSORS_BY_TYPE: Dict[str, List[str]] = {
    "Chiller": ["temperature", "vibration", "pressure", "power", "runtime_hours"],
    "Pump": ["temperature", "vibration", "pressure", "power", "runtime_hours"],
    "Generator": ["temperature", "vibration", "power", "runtime_hours"],
    "AHU": ["temperature", "vibration", "power", "runtime_hours"],
    "Elevator": ["temperature", "vibration", "power", "runtime_hours"],
}
