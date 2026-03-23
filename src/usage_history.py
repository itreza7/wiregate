import json
import os
from datetime import datetime

from .constants import BASE_DIR

_HISTORY_FILE = os.path.join(BASE_DIR, "usage_history.json")


def _load_history():
    try:
        with open(_HISTORY_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_history(data):
    with open(_HISTORY_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)


def record_usage(config_name, rx_bytes, tx_bytes):
    """Record cumulative bandwidth for a config at the current day and hour.

    Called when a session ends (disconnect / app close).
    Adds the given byte counts to the existing totals.
    """
    if rx_bytes <= 0 and tx_bytes <= 0:
        return

    now = datetime.now()
    day_key = now.strftime('%Y-%m-%d')
    hour_key = str(now.hour)

    history = _load_history()
    cfg = history.setdefault(config_name, {})
    day = cfg.setdefault(day_key, {})
    hour = day.setdefault(hour_key, {'rx': 0, 'tx': 0})
    hour['rx'] += rx_bytes
    hour['tx'] += tx_bytes
    _save_history(history)


def get_usage_summary():
    """Return the full usage history dict.

    Structure: {config_name: {date: {hour: {rx, tx}}}}
    """
    return _load_history()


def get_config_usage(config_name):
    """Return usage history for a specific config."""
    return _load_history().get(config_name, {})
