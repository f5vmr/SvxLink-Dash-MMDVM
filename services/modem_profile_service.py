
"""MMDVM repeater modem profile discovery and validation."""

import json
from pathlib import Path
from copy import deepcopy


BASE_DIR = Path(__file__).resolve().parent.parent
PROFILE_DIR = BASE_DIR / "config" / "modem_profiles"


def validate_modem_profile(profile):
    """Return a list of modem profile validation errors."""

    errors = []

    if not isinstance(profile, dict):
        return ["Modem profile must be a JSON object."]

    if not profile.get("profile_id"):
        errors.append("Modem profile ID is missing.")

    if not profile.get("name"):
        errors.append("Modem profile name is missing.")

    if profile.get("family") != "mmdvm":
        errors.append("Unsupported modem family.")

    if profile.get("type") != "repeater_modem":
        errors.append("Only repeater modems are supported.")

    capabilities = profile.get("capabilities", {})

    if not isinstance(capabilities, dict):
        errors.append("Invalid modem capabilities.")
    else:
        if capabilities.get("duplex") is not True:
            errors.append("Duplex repeater capability is required.")

        for mode in ("fm", "dmr"):
            if not isinstance(capabilities.get(mode), bool):
                errors.append(f"Invalid {mode.upper()} capability.")

        if not (
            capabilities.get("fm") is True
            or capabilities.get("dmr") is True
        ):
            errors.append("At least one supported radio mode is required.")

    serial = profile.get("serial")

    if not isinstance(serial, dict):
        errors.append("Invalid modem serial configuration.")
    else:
        device = serial.get("device")
        baudrate = serial.get("baudrate")

        if device is not None and (
            not isinstance(device, str)
            or not device.startswith("/dev/")
        ):
            errors.append("Invalid modem serial device.")

        if baudrate is not None and (
            type(baudrate) is not int or baudrate <= 0
        ):
            errors.append("Invalid modem serial baud rate.")

    return errors


def load_modem_profile(profile_id):
    """Load and validate a named MMDVM repeater profile."""

    if not isinstance(profile_id, str) or not profile_id:
        raise ValueError("Modem profile ID is required.")

    if not all(
        char.isascii() and (char.isalnum() or char in "_-")
        for char in profile_id
    ):
        raise ValueError("Invalid modem profile ID.")

    path = PROFILE_DIR / f"{profile_id}.json"

    if not path.is_file():
        raise FileNotFoundError(
            f"Modem profile not found: {profile_id}"
        )

    with path.open("r", encoding="utf-8") as file:
        profile = json.load(file)

    errors = validate_modem_profile(profile)

    if errors:
        raise ValueError(
            f"Invalid modem profile {profile_id}: "
            + "; ".join(errors)
        )

    if profile["profile_id"] != profile_id:
        raise ValueError("Modem profile ID does not match filename.")

    return profile


def list_modem_profiles():
    """Return available validated MMDVM repeater profiles."""

    profiles = []

    if not PROFILE_DIR.exists():
        return profiles

    for path in sorted(PROFILE_DIR.glob("*.json")):
        profiles.append(load_modem_profile(path.stem))

    return profiles


def get_modem_capabilities(profile_id):
    """Return the supported radio capabilities."""

    profile = load_modem_profile(profile_id)

    return deepcopy(profile["capabilities"])


def get_modem_serial_defaults(profile_id):
    """Return the profile's default serial configuration."""

    profile = load_modem_profile(profile_id)

    return deepcopy(profile["serial"])


def modem_supports_mode(profile_id, mode):
    """Determine whether a modem supports a radio mode."""

    if not isinstance(mode, str):
        return False

    mode = mode.strip().lower()

    if mode not in ("fm", "dmr"):
        return False

    capabilities = get_modem_capabilities(profile_id)

    return capabilities.get(mode) is True


def modem_requires_svxbridge(profile_id, fm_enabled):
    """Determine whether the selected FM operation requires SVXBridge."""

    profile = load_modem_profile(profile_id)

    return (
        bool(fm_enabled)
        and profile["capabilities"]["fm"]
        and bool(profile.get("requires_svxbridge", False))
    )
