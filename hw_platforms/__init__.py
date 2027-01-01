
#!/usr/bin/env python3

"""
Platform detection and profile selection for SvxLink-Dash-MMDVM.

Platform profiles identify the host computer.
Radio hardware capabilities are defined by MMDVM modem profiles.
"""

from pathlib import Path
from copy import deepcopy
import platform as py_platform


def create_platform_profile(platform_id, name, notes):
    """Create a standard MMDVM platform profile."""

    return {
        "id": platform_id,
        "name": name,
        "supported": True,
        "allowed_node_types": ["repeater"],
        "allowed_interface_modes": ["mmdvm"],
        "default_interface_mode": "mmdvm",
        "notes": notes,
    }


SUPPORTED_PROFILES = {
    "linux_server": create_platform_profile(
        "linux_server",
        "Generic Linux Server",
        [
            "Supports MMDVM modem communication via serial devices.",
            "Suitable for development and compatible installations.",
        ],
    ),

    "nanopi_neo": create_platform_profile(
        "nanopi_neo",
        "NanoPi NEO",
        [
            "Supports USB serial and native UART modem connections.",
            "Native UART availability depends on OS configuration.",
        ],
    ),

    "raspberry_pi": create_platform_profile(
        "raspberry_pi",
        "Raspberry Pi",
        [
            "Supports USB serial and native UART modem connections.",
            "Native UART availability depends on OS configuration.",
        ],
    ),
}


def detect_platform_id():
    """Detect the current host computer platform."""

    model_text = ""

    try:
        model_text = Path("/proc/device-tree/model").read_text(
            encoding="utf-8",
            errors="ignore",
        ).strip("\x00 \r\n").lower()
    except OSError:
        pass

    if "raspberry pi" in model_text:
        return "raspberry_pi"

    if "nanopi neo" in model_text:
        return "nanopi_neo"

    if py_platform.system().lower() == "linux":
        return "linux_server"

    return "unknown"


def get_platform_profile(platform_id=None):
    """Return a platform profile, auto-detecting when required."""

    if platform_id is None:
        platform_id = detect_platform_id()

    if platform_id in SUPPORTED_PROFILES:
        return deepcopy(SUPPORTED_PROFILES[platform_id])

    return {
        "id": "unknown",
        "name": py_platform.machine(),
        "supported": False,
        "allowed_node_types": [],
        "allowed_interface_modes": [],
        "default_interface_mode": None,
        "notes": [
            "Unsupported or unknown platform.",
        ],
    }


def validate_platform_model(model):
    """Validate the host platform and MMDVM repeater architecture."""

    errors = []

    platform_id = model.get("platform", {}).get("id")
    profile = get_platform_profile(platform_id)

    if not profile.get("supported"):
        errors.append("Unsupported platform.")
        return errors

    node_type = model.get("node", {}).get("type")
    interface_mode = model.get("interface", {}).get("mode")

    if node_type != "repeater":
        errors.append(
            "Only repeater operation is supported."
        )

    if interface_mode != "mmdvm":
        errors.append(
            "Only the MMDVM radio interface is supported."
        )

    return errors
