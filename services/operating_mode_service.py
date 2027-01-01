"""Operating mode registry for SvxLink-Dash-MMDVM."""

from copy import deepcopy


OPERATING_MODES = {
    "fm": {
        "name": "FM / SvxLink",
        "description": (
            "Analogue FM repeater with SvxLink, "
            "SvxReflector and associated facilities."
        ),
        "default_enabled": True,
        "implemented": False,
        "configuration_endpoint": "mmdvm_fm_page",
        "requires_svxlink": True,
    },

    "dmr": {
        "name": "DMR",
        "description": "Digital Mobile Radio.",
        "default_enabled": False,
        "implemented": False,
        "configuration_endpoint": "mmdvm_dmr_page",
        "requires_svxlink": False,
    },

    "ysf": {
        "name": "System Fusion (YSF)",
        "description": "System Fusion digital voice.",
        "default_enabled": False,
        "implemented": False,
        "configuration_endpoint": "mmdvm_ysf_page",
        "requires_svxlink": False,
    },

    "dstar": {
        "name": "D-Star",
        "description": "D-Star digital voice.",
        "default_enabled": False,
        "implemented": False,
        "configuration_endpoint": "mmdvm_dstar_page",
        "requires_svxlink": False,
    },

    "p25": {
        "name": "P25",
        "description": "Project 25 Phase 1 digital voice.",
        "default_enabled": False,
        "implemented": False,
        "configuration_endpoint": "mmdvm_p25_page",
        "requires_svxlink": False,
    },

    "nxdn": {
        "name": "NXDN",
        "description": "NXDN digital voice.",
        "default_enabled": False,
        "implemented": False,
        "configuration_endpoint": "mmdvm_nxdn_page",
        "requires_svxlink": False,
    },

    "pocsag": {
        "name": "POCSAG",
        "description": "Digital paging facilities.",
        "default_enabled": False,
        "implemented": False,
        "configuration_endpoint": "mmdvm_pocsag_page",
        "requires_svxlink": False,
    },
}


def list_operating_modes():
    """Return all registered modes in configuration order."""

    return [
        {"mode_id": mode_id, **deepcopy(configuration)}
        for mode_id, configuration in OPERATING_MODES.items()
    ]


def get_operating_mode(mode_id):
    """Return the definition of an individual operating mode."""

    if mode_id not in OPERATING_MODES:
        raise ValueError(f"Unknown operating mode: {mode_id}")

    return {
        "mode_id": mode_id,
        **deepcopy(OPERATING_MODES[mode_id]),
    }


def get_default_operating_modes():
    """Return the default operating mode selection."""

    return [
        mode_id
        for mode_id, configuration in OPERATING_MODES.items()
        if configuration["default_enabled"]
    ]


def get_implemented_operating_modes():
    """Return modes with completed dashboard implementations."""

    return [
        mode_id
        for mode_id, configuration in OPERATING_MODES.items()
        if configuration["implemented"]
    ]


def get_enabled_operating_modes(model):
    """Return enabled modes from the configuration model."""

    mmdvm = model.get("mmdvm", {})

    return [
        mode_id
        for mode_id in OPERATING_MODES
        if mmdvm.get(mode_id, {}).get("enabled") is True
    ]


def operating_mode_enabled(model, mode_id):
    """Determine whether an individual mode is enabled."""

    if mode_id not in OPERATING_MODES:
        return False

    return (
        model.get("mmdvm", {})
        .get(mode_id, {})
        .get("enabled") is True
    )


def requires_svxlink(model):
    """Determine whether the installation requires SvxLink."""

    return any(
        OPERATING_MODES[mode_id]["requires_svxlink"]
        for mode_id in get_enabled_operating_modes(model)
    )
