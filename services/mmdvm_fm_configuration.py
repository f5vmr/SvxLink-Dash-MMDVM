
"""Parse and validate MMDVM FM configuration."""

import math


FM_INTEGER_FIELDS = {
    "ctcss_threshold": (0, 100, "CTCSS detection threshold"),
    "ctcss_level": (0, 100, "CTCSS transmit level"),
    "squelch_threshold": (0, 100, "Noise squelch threshold"),
    "hang_time": (0, 255, "FM hang time"),
    "rf_audio_boost": (1, 10, "RF audio boost"),
    "max_dev_level": (0, 100, "Maximum deviation level"),
    "ext_audio_boost": (1, 10, "External audio boost"),
}


FM_FLOAT_FIELDS = {
    "tx_audio_gain": (0.01, 10.0, "Network TX audio gain"),
    "rx_audio_gain": (0.01, 10.0, "Network RX audio gain"),
}


FM_BOOLEAN_FIELDS = (
    "cos_invert",
    "noise_squelch",
    "pre_emphasis",
    "de_emphasis",
)


def parse_mmdvm_fm_form(form, existing_fm, ctcss_tones):
    """Return parsed FM configuration and validation errors."""

    fm = dict(existing_fm)
    errors = []

    fm["enabled"] = True
    fm["link_mode"] = True

    try:
        access_mode = int(form.get("access_mode", ""))

        if access_mode not in (0, 1, 2, 3):
            raise ValueError

        fm["access_mode"] = access_mode

    except (ValueError, TypeError):
        access_mode = None
        errors.append("Please select a valid FM access mode.")

    ctcss_value = form.get("ctcss_frequency", "").strip()

    if ctcss_value:
        try:
            ctcss_frequency = float(ctcss_value)

            valid_tones = {
                float(tone) for tone in ctcss_tones
            }

            if (
                not math.isfinite(ctcss_frequency)
                or ctcss_frequency not in valid_tones
            ):
                raise ValueError

            fm["ctcss_frequency"] = ctcss_frequency

        except (ValueError, TypeError):
            errors.append("Please select a valid CTCSS frequency.")

    elif access_mode in (1, 2, 3):
        errors.append(
            "A CTCSS frequency is required "
            "for the selected access mode."
        )

    else:
        fm["ctcss_frequency"] = None

    for field, settings in FM_INTEGER_FIELDS.items():
        minimum, maximum, label = settings

        try:
            value = int(form.get(field, ""))

            if not minimum <= value <= maximum:
                raise ValueError

            fm[field] = value

        except (ValueError, TypeError):
            errors.append(
                f"{label} must be between "
                f"{minimum} and {maximum}."
            )

    for field, settings in FM_FLOAT_FIELDS.items():
        minimum, maximum, label = settings

        try:
            value = float(form.get(field, ""))

            if (
                not math.isfinite(value)
                or not minimum <= value <= maximum
            ):
                raise ValueError

            fm[field] = value

        except (ValueError, TypeError):
            errors.append(
                f"{label} must be between "
                f"{minimum} and {maximum}."
            )

    for field in FM_BOOLEAN_FIELDS:
        fm[field] = form.get(field) == "1"

    return fm, errors
