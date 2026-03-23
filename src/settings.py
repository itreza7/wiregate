import json

from .constants import DEFAULT_SETTINGS, SETTINGS_FILE


def load_settings(filepath=SETTINGS_FILE):
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return {**DEFAULT_SETTINGS, **json.load(f)}
    except (FileNotFoundError, json.JSONDecodeError):
        return dict(DEFAULT_SETTINGS)


def save_settings(data, filepath=SETTINGS_FILE):
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
