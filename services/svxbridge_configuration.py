
"""Parse and validate SVXBridge configuration."""

import ipaddress
import re


BRIDGE_ADDRESS_FIELDS = {
    "mmdvm_address": "MMDVMHost address",
    "local_address": "Local MMDVM interface address",
    "svxlink_address": "SvxLink address",
    "local_svxlink_address": "Local SvxLink interface address",
}


BRIDGE_PORT_FIELDS = {
    "mmdvm_port": "MMDVMHost UDP port",
    "local_port": "Local MMDVM interface UDP port",
    "svxlink_port": "SvxLink UDP port",
    "local_svxlink_port": "Local SvxLink interface UDP port",
}


BRIDGE_GAIN_FIELDS = {
    "rx_gain": (0, 200, "Receive audio gain"),
    "tx_gain": (0, 200, "Transmit audio gain"),
}


BRIDGE_PTY_FIELDS = {
    "sql_pty": "SQL pseudo-terminal",
    "ptt_pty": "PTT pseudo-terminal",
}


def parse_svxbridge_form(form, existing_bridge):
    """Return parsed SVXBridge configuration and errors."""

    bridge = dict(existing_bridge)
    errors = []

    for field, label in BRIDGE_ADDRESS_FIELDS.items():
        value = form.get(field, "").strip()

        try:
            address = ipaddress.IPv4Address(value)

            if not address.is_loopback:
                raise ValueError

            bridge[field] = str(address)

        except ValueError:
            errors.append(
                f"{label} must be a valid IPv4 loopback address."
            )

    valid_ports = {}

    for field, label in BRIDGE_PORT_FIELDS.items():

        try:
            value = int(form.get(field, ""))

            if not 1 <= value <= 65535:
                raise ValueError

            bridge[field] = value
            valid_ports[field] = value

        except (ValueError, TypeError):
            errors.append(
                f"{label} must be between 1 and 65535."
            )

    if len(valid_ports) == len(BRIDGE_PORT_FIELDS):
        if len(set(valid_ports.values())) != len(valid_ports):
            errors.append(
                "The four SVXBridge communications ports "
                "must be different for local operation."
            )

    for field, settings in BRIDGE_GAIN_FIELDS.items():
        minimum, maximum, label = settings

        try:
            value = int(form.get(field, ""))

            if not minimum <= value <= maximum:
                raise ValueError

            bridge[field] = value

        except (ValueError, TypeError):
            errors.append(
                f"{label} must be between "
                f"{minimum} and {maximum}."
            )

    for field, label in BRIDGE_PTY_FIELDS.items():
        value = form.get(field, "").strip()

        if not re.fullmatch(
            r"/dev/shm/[A-Za-z0-9_-]+",
            value,
        ):
            errors.append(
                f"{label} must be a valid path "
                "within /dev/shm."
            )

        else:
            bridge[field] = value

    if bridge.get("sql_pty") == bridge.get("ptt_pty"):
        errors.append(
            "The SQL and PTT pseudo-terminals "
            "must have different paths."
        )

    return bridge, errors
