
"""Parse and validate MMDVM repeater radio configuration."""

import re
from decimal import Decimal, InvalidOperation

RADIO_INTEGER_FIELDS = {
    "tx_delay": (0, 1000, "TX delay"),
    "rx_offset": (-100000, 100000, "RX frequency offset"),
    "tx_offset": (-100000, 100000, "TX frequency offset"),
    "dmr_delay": (0, 255, "DMR delay"),
    "rx_level": (0, 100, "RX level"),
    "tx_level": (0, 100, "TX level"),
    "rx_dc_offset": (-128, 127, "RX DC offset"),
    "tx_dc_offset": (-128, 127, "TX DC offset"),
    "rf_level": (0, 100, "RF level"),
    "cw_id_tx_level": (0, 100, "CW identification level"),
    "dmr_tx_level": (0, 100, "DMR TX level"),
    "fm_tx_level": (0, 100, "FM TX level"),
}


RADIO_BOOLEAN_FIELDS = (
    "tx_invert",
    "rx_invert",
    "ptt_invert",
    "use_cos_as_lockout",
)


def frequency_to_mhz(value):
    """
    Convert an integer frequency in Hz to a decimal MHz
    string displayed to four decimal places.
    """

    if value is None:
        return ""

    return format(
        Decimal(value) / Decimal("1000000"),
        ".4f",
    )


def parse_frequency_mhz(value):
    """
    Convert decimal MHz to integer Hz.

    Accept up to four decimal places, providing
    a frequency resolution of 100 Hz.
    """

    text = str(value or "").strip()

    if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,4})?", text):
        raise ValueError(
            "Enter a frequency in MHz with up to "
            "four decimal places."
        )

    try:
        frequency = Decimal(text) * Decimal("1000000")

    except InvalidOperation as exc:
        raise ValueError(
            "Invalid frequency."
        ) from exc

    if not Decimal("1") <= frequency <= Decimal("4294967295"):
        raise ValueError(
            "Frequency is outside the supported range."
        )

    return int(frequency)


def calculate_repeater_offset_khz(rx_frequency, tx_frequency):
    """
    Calculate the repeater shift from the accessing station's
    perspective, using frequencies stored in integer Hz.
    """
    if rx_frequency is None or tx_frequency is None:
        return None

    return (
        Decimal(rx_frequency) - Decimal(tx_frequency)
    ) / Decimal("1000")


def parse_modem_radio_form(form, existing_radio):
    """Return parsed radio configuration and validation errors."""

    errors = []
    radio = dict(existing_radio)
    frequencies = {}

    for field, label in (
        ("rx_frequency", "Receive frequency"),
        ("tx_frequency", "Transmit frequency"),
    ):
        try:
            frequencies[field] = parse_frequency_mhz(
                form.get(field, "")
            )
        except ValueError as exc:
            errors.append(f"{label}: {exc}")

    if len(frequencies) == 2:
        if frequencies["rx_frequency"] == frequencies["tx_frequency"]:
            errors.append(
                "Receive and transmit frequencies must "
                "be different for duplex operation."
            )

    for field, settings in RADIO_INTEGER_FIELDS.items():
        minimum, maximum, label = settings

        try:
            value = int(form.get(field, ""))

            if not minimum <= value <= maximum:
                raise ValueError

            radio[field] = value

        except (ValueError, TypeError):
            errors.append(
                f"{label} must be between "
                f"{minimum} and {maximum}."
            )

    for field in RADIO_BOOLEAN_FIELDS:
        radio[field] = form.get(field) == "1"

    return frequencies, radio, errors
