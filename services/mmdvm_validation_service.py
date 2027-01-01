
"""Configuration validation for MMDVM repeater installations."""

from services.modem_profile_service import load_modem_profile


def valid_integer(value, minimum, maximum):
    """Validate an integer, excluding boolean values."""
    return type(value) is int and minimum <= value <= maximum


def valid_number(value, minimum, maximum):
    """Validate a numeric value, excluding boolean values."""
    return (
        type(value) in (int, float)
        and minimum <= value <= maximum
    )


def valid_udp_port(value):
    return valid_integer(value, 1, 65535)


def valid_address(value):
    return (
        isinstance(value, str)
        and bool(value.strip())
        and not any(char.isspace() for char in value)
    )


def validate_modem_configuration(model):
    errors = []

    modem = model.get("modem", {})
    mmdvm = model.get("mmdvm", {})

    profile_id = modem.get("profile_id")
    profile = None

    if not profile_id:
        errors.append("MMDVM modem profile is required.")
    else:
        try:
            profile = load_modem_profile(profile_id)
        except (ValueError, OSError) as exc:
            errors.append(f"Invalid modem profile: {exc}")

    if modem.get("protocol") != "uart":
        errors.append("MMDVM modem protocol must be UART.")

    device = modem.get("serial_device")

    if (
        not isinstance(device, str)
        or not device.startswith("/dev/")
        or device == "/dev/"
        or any(char.isspace() for char in device)
    ):
        errors.append("A valid modem serial device is required.")

    if not valid_integer(
        modem.get("baudrate"), 1, 4000000
    ):
        errors.append("A valid modem baud rate is required.")

    if profile is not None:
        capabilities = profile["capabilities"]

        for mode in ("fm", "dmr"):
            enabled = mmdvm.get(mode, {}).get("enabled")

            if enabled is True and not capabilities.get(mode):
                errors.append(
                    f"The selected modem does not support {mode.upper()}."
                )

    return errors


def validate_radio_configuration(model):
    errors = []

    mmdvm = model.get("mmdvm", {})
    radio = mmdvm.get("radio", {})

    if mmdvm.get("duplex") is not True:
        errors.append("Duplex repeater operation is required.")

    rx_frequency = mmdvm.get("rx_frequency")
    tx_frequency = mmdvm.get("tx_frequency")

    for label, frequency in (
        ("RX", rx_frequency),
        ("TX", tx_frequency),
    ):
        if not valid_integer(frequency, 1, 4294967295):
            errors.append(
                f"Repeater {label} frequency must be entered in Hz."
            )

    if (
        type(rx_frequency) is int
        and type(tx_frequency) is int
        and rx_frequency == tx_frequency
    ):
        errors.append(
            "Repeater RX and TX frequencies must differ."
        )

    for field in (
        "tx_invert",
        "rx_invert",
        "ptt_invert",
        "use_cos_as_lockout",
    ):
        if type(radio.get(field)) is not bool:
            errors.append(f"Invalid radio setting: {field}.")

    for field in (
        "rx_level",
        "tx_level",
        "rf_level",
        "cw_id_tx_level",
        "dmr_tx_level",
        "fm_tx_level",
    ):
        if not valid_number(radio.get(field), 0, 100):
            errors.append(
                f"{field} must be between 0 and 100 percent."
            )

    return errors


def validate_fm_configuration(model):
    errors = []

    fm = model.get("mmdvm", {}).get("fm", {})

    if fm.get("enabled") is not True:
        return errors

    if fm.get("link_mode") is not True:
        errors.append(
            "MMDVM FM LinkMode must be enabled "
            "for SvxLink integration."
        )

    access_mode = fm.get("access_mode")

    if not valid_integer(access_mode, 0, 3):
        errors.append("Invalid FM access mode.")

    if access_mode in (1, 2, 3):
        if not valid_number(
            fm.get("ctcss_frequency"), 67.0, 254.1
        ):
            errors.append(
                "A valid FM CTCSS frequency is required."
            )

    for field in (
        "ctcss_threshold",
        "ctcss_level",
        "squelch_threshold",
        "max_dev_level",
    ):
        if not valid_number(fm.get(field), 0, 100):
            errors.append(
                f"{field} must be between 0 and 100."
            )

    return errors


def validate_dmr_configuration(model):
    errors = []

    mmdvm = model.get("mmdvm", {})
    dmr = mmdvm.get("dmr", {})

    if dmr.get("enabled") is not True:
        return errors

    if not valid_integer(
        mmdvm.get("dmr_id"), 1, 16777215
    ):
        errors.append("A valid DMR ID is required.")

    if not valid_integer(dmr.get("color_code"), 0, 15):
        errors.append("DMR colour code must be between 0 and 15.")

    for slot in ("slot1", "slot2"):
        if type(dmr.get(slot)) is not bool:
            errors.append(f"Invalid DMR {slot} setting.")

    if not (
        dmr.get("slot1") is True
        or dmr.get("slot2") is True
    ):
        errors.append("At least one DMR timeslot must be enabled.")

    return errors


def validate_dmrgateway_configuration(model):
    errors = []

    dmr = model.get("mmdvm", {}).get("dmr", {})
    gateway = model.get("dmrgateway", {})

    if dmr.get("enabled") is not True:
        return errors

    if gateway.get("enabled") is not True:
        errors.append("DMRGateway must be enabled for DMR operation.")
        return errors

    for field in ("host_address", "local_address"):
        if not valid_address(gateway.get(field)):
            errors.append(f"Invalid DMRGateway {field}.")

    for field in ("host_port", "local_port"):
        if not valid_udp_port(gateway.get(field)):
            errors.append(f"Invalid DMRGateway {field}.")

    networks = gateway.get("networks", [])

    if not isinstance(networks, list):
        errors.append("Invalid DMRGateway network configuration.")
        return errors

    enabled_networks = 0

    for index, network in enumerate(networks, start=1):
        if not isinstance(network, dict):
            errors.append(f"Invalid DMR network {index}.")
            continue

        if network.get("enabled") is not True:
            continue

        enabled_networks += 1

        if not network.get("name"):
            errors.append(f"DMR network {index} requires a name.")

        if not valid_address(network.get("address")):
            errors.append(f"DMR network {index} requires an address.")

        if not valid_udp_port(network.get("port")):
            errors.append(f"DMR network {index} has an invalid port.")

    if enabled_networks == 0:
        errors.append("At least one DMR network must be enabled.")

    return errors


def validate_svxbridge_configuration(model):
    errors = []

    fm = model.get("mmdvm", {}).get("fm", {})
    bridge = model.get("svxbridge", {})

    if fm.get("enabled") is not True:
        return errors

    for field in (
        "mmdvm_address",
        "local_address",
        "svxlink_address",
        "local_svxlink_address",
    ):
        if not valid_address(bridge.get(field)):
            errors.append(f"Invalid SVXBridge {field}.")

    for field in (
        "mmdvm_port",
        "local_port",
        "svxlink_port",
        "local_svxlink_port",
    ):
        if not valid_udp_port(bridge.get(field)):
            errors.append(f"Invalid SVXBridge {field}.")

    for field in ("sql_pty", "ptt_pty"):
        path = bridge.get(field)

        if (
            not isinstance(path, str)
            or not path.startswith("/dev/shm/")
            or path == "/dev/shm/"
            or any(char.isspace() for char in path)
        ):
            errors.append(f"Invalid SVXBridge {field} path.")

    if bridge.get("sql_pty") == bridge.get("ptt_pty"):
        errors.append("SQL and PTT must use different PTY paths.")

    return errors


def validate_mmdvm_configuration(model):
    """Validate the complete MMDVM repeater configuration."""

    errors = []

    mmdvm = model.get("mmdvm", {})
    fm_enabled = mmdvm.get("fm", {}).get("enabled")
    dmr_enabled = mmdvm.get("dmr", {}).get("enabled")

    if type(fm_enabled) is not bool:
        errors.append("Invalid FM enable setting.")

    if type(dmr_enabled) is not bool:
        errors.append("Invalid DMR enable setting.")

    if fm_enabled is not True and dmr_enabled is not True:
        errors.append("At least one radio mode must be enabled.")

    errors.extend(validate_modem_configuration(model))
    errors.extend(validate_radio_configuration(model))
    errors.extend(validate_fm_configuration(model))
    errors.extend(validate_dmr_configuration(model))
    errors.extend(validate_dmrgateway_configuration(model))
    errors.extend(validate_svxbridge_configuration(model))

    return errors
