#!/usr/bin/env python3

from platform import node
from pyexpat import model

from flask import (
    Flask,
    Response,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from pathlib import Path
import shutil
import datetime
import json
import urllib.error
import urllib.request
from datetime import timedelta
from werkzeug.security import generate_password_hash, check_password_hash
                                                                                       
from services.sound_discovery import (
    discover_sound_cards,
    discover_default_audio_dev,
    apply_safe_baseline,
    set_slider_control,
)
from services.ident_audio_service import save_ident_upload
from services.svxlink_config_discovery import (
    DEFAULT_SVXLINK_CONFIG,
    discover_audio_sections,
)
from services.sound_calibration import (
    get_svxlink_service_state,
    stop_svxlink_for_calibration,
    restart_svxlink_after_calibration,
    start_devcal_session,
    stop_devcal_session,
    get_devcal_output,
    devcal_is_running,
    get_devcal_mode,
    get_devcal_tx_state,
    toggle_devcal_tx,
)
from services.hardware_profile_service import (
    list_hardware_profiles,
    load_hardware_profile,
)
from services.modem_profile_service import (
    list_modem_profiles,
    load_modem_profile,
    get_modem_capabilities,
    get_modem_serial_defaults,
)
from services.modem_radio_configuration import (
    RADIO_INTEGER_FIELDS,
    RADIO_BOOLEAN_FIELDS,
    frequency_to_mhz,
    parse_modem_radio_form,
    calculate_repeater_offset_khz,
)
from services.mmdvm_fm_configuration import (
    FM_INTEGER_FIELDS,
    FM_FLOAT_FIELDS,
    FM_BOOLEAN_FIELDS,
    parse_mmdvm_fm_form,
)
from services.svxbridge_configuration import (
    BRIDGE_ADDRESS_FIELDS,
    BRIDGE_PORT_FIELDS,
    BRIDGE_GAIN_FIELDS,
    BRIDGE_PTY_FIELDS,
    parse_svxbridge_form,
)
from services.dual_usb_service import (
    inspect_dual_usb_hardware,
)
from services.model_store import (
    load_node_model,
    save_node_model,
    CTCSS_TONES,
    normalise_ctcss_tone,
)
from services.squelch_configuration import (
    parse_squelch_form,
)
from services.build_svxlink import (
    build_svxlink_configuration,
    validate_build,
)

from models.node_model import (
    ctcss_talkgroup_selection_available,
    get_installation_tones,
    validate_ctcss_talkgroup_configuration,
)
## Wifi
from services.wifi_service import (
    wifi_scan,
    connection_list,
    wifi_status,
    wifi_on,
    connect_wifi,
    switch_wifi,
    delete_wifi,
    hotspot_status,
    start_hotspot,
    stop_hotspot,
)

from services.talkgroup_service import load_talkgroups, save_talkgroups
from services.macro_service import (
    classify_macro_command,
    build_macro_command,
)
from services.dtmf_service import send_dtmf
from services.status_service import get_runtime_status
from services.activity_service import get_reflector_activity
from services.hardware_service import get_system_info
from services.ics_prepare_service import (
    build_ics_status,
    configure_audio_runtime,
    configure_audio_boot,
    get_ics_profiles,
    set_overlay,
    enable_i2c,
)
from services.nanopi_prepare_service import (
    build_nanopi_status,
    configure_boot,
)
from services.service_account_prepare_service import (
    prepare_service_account,
)
from services.log_service import get_svxlink_log_path
from services.metar_validation import (
    MetarVerificationUnavailable,
    find_unavailable_metar_airports,
    is_valid_icao_format,
)
from services.gpio_service import (
    flatten_gpio_lines,
    prepare_gpio_lines,
    update_model_gpiod_discovery,
)
from services.node_info_service import (
    get_primary_port_id,
)
from services.node_info_validation import (
    validate_node_information,
)
from services.topology_ports import (
    get_topology_memberships,
    get_topology_ports,
)
from services.topology_validation import (
    get_incomplete_topology_ports,
    validate_local_link_name,
    validate_topology,
)
from services.transmitter_configuration import (
    parse_tx_delay,
)
from renderers.svxlink_renderer import (
    get_primary_callsign,
)
from services.version_service import get_version_info

import subprocess
import hw_platforms
from services.system_service import (
    restart_services,
    reboot_device,
    shutdown_device,
    schedule_reboot,
)
from data.metar_airports import METAR_REGIONS
from data.timezones import TIMEZONES


# =========================================================
# Core paths
# =========================================================

APP_ROOT = Path(__file__).resolve().parent
TEMPLATE_DIR = APP_ROOT / "templates"
STATIC_DIR = APP_ROOT / "static"

CONFIG_DIR = APP_ROOT / "config"
MODEL_FILE = CONFIG_DIR / "node_model.json"
MODEL_BACKUP_DIR = CONFIG_DIR / "backups"
# =========================================================
# Supported CTCSS frequencies
# =========================================================
CTCSS_FREQUENCIES = [
    ("", "None / disabled"),
    ("67.0", "67.0 Hz"),
    ("69.3", "69.3 Hz"),
    ("71.9", "71.9 Hz"),
    ("74.4", "74.4 Hz"),
    ("77.0", "77.0 Hz"),
    ("79.7", "79.7 Hz"),
    ("82.5", "82.5 Hz"),
    ("85.4", "85.4 Hz"),
    ("88.5", "88.5 Hz"),
    ("91.5", "91.5 Hz"),
    ("94.8", "94.8 Hz"),
    ("97.4", "97.4 Hz"),
    ("100.0", "100.0 Hz"),
    ("103.5", "103.5 Hz"),
    ("107.2", "107.2 Hz"),
    ("110.9", "110.9 Hz"),
    ("114.8", "114.8 Hz"),
    ("118.8", "118.8 Hz"),
    ("123.0", "123.0 Hz"),
    ("127.3", "127.3 Hz"),
    ("131.8", "131.8 Hz"),
    ("136.5", "136.5 Hz"),
    ("141.3", "141.3 Hz"),
    ("146.2", "146.2 Hz"),
    ("151.4", "151.4 Hz"),
    ("156.7", "156.7 Hz"),
    ("159.8", "159.8 Hz"),
    ("162.2", "162.2 Hz"),
    ("165.5", "165.5 Hz"),
    ("167.9", "167.9 Hz"),
    ("171.3", "171.3 Hz"),
    ("173.8", "173.8 Hz"),
    ("177.3", "177.3 Hz"),
    ("179.9", "179.9 Hz"),
    ("183.5", "183.5 Hz"),
    ("186.2", "186.2 Hz"),
    ("189.9", "189.9 Hz"),
    ("192.8", "192.8 Hz"),
    ("196.6", "196.6 Hz"),
    ("199.5", "199.5 Hz"),
    ("203.5", "203.5 Hz"),
    ("206.5", "206.5 Hz"),
    ("210.7", "210.7 Hz"),
    ("218.1", "218.1 Hz"),
    ("225.7", "225.7 Hz"),
    ("229.1", "229.1 Hz"),
    ("233.6", "233.6 Hz"),
    ("241.8", "241.8 Hz"),
    ("250.3", "250.3 Hz"),
    ("254.1", "254.1 Hz"),
]
# =========================================================
# Macro Limit
# =========================================================
MACRO_LIMIT = 16
# =========================================================
# SvxLink paths
# =========================================================

SVXLINK_CONF = Path("/etc/svxlink/svxlink.conf")

EVENT_FILES = ['Logic.tcl', 'RepeaterLogicType.tcl', 'CW.tcl']
# =========================================================
# Flask app
# =========================================================

app = Flask(
    __name__,
    template_folder=str(TEMPLATE_DIR),
    static_folder=str(STATIC_DIR),
    static_url_path="/static"
)
app.permanent_session_lifetime = timedelta(hours=8)
app.secret_key = "change-this-dashboard-secret"

app.permanent_session_lifetime = datetime.timedelta(minutes=15)

# =========================================================
# Authorisation and protection
# =========================================================


def dashboard_auth_exists():
    """
    Return True only when dashboard credentials exist and are parseable.
    Fail closed if the model cannot be read safely.
    """

    try:
        model = load_node_model()
        auth = model.get("dashboard_auth", {})

        username = auth.get("username", "").strip()
        password_hash = auth.get("password_hash", "").strip()

        return bool(username and password_hash)

    except Exception:
        return False


@app.before_request
def require_dashboard_auth():
    """
    Protect all dashboard configuration/control routes.

    Public:
      - static assets
      - /status
      - /api/status
      - /authorise
      - /logout
      - /setup-auth only when no credentials exist yet

    Everything else requires session["authorised"].
    """

    public_paths = {
        "/status",
        "/api/status",
        "/stream/live.mp3",
        "/wifi",
    }

    auth_paths = {
        "/authorise",
        "/logout",
    }

    setup_auth_path = "/setup-auth"

    if request.endpoint == "static":
        return None

    path = request.path.rstrip("/") or "/"

    if path in public_paths:
        return None

    auth_exists = dashboard_auth_exists()

    if not auth_exists:
        if path == setup_auth_path:
            return None

        session.pop("authorised", None)
        return redirect(url_for("setup_auth_page"))

    if path in auth_paths:
        return None

    if path == setup_auth_path:
        if session.get("authorised"):
            return None

        return redirect(url_for("authorise_page", next=request.path))

    if not session.get("authorised"):
        return redirect(url_for("authorise_page", next=request.path))

    return None
# ========================================================
# Context processors
# ========================================================


@app.context_processor
def inject_versions():
    return {
        "version_info": get_version_info()
    }


# =========================================================
# Platform detection
# =========================================================

def detect_platform():
    """
    Return the centrally detected platform profile.
    """
    return hw_platforms.get_platform_profile()

# =========================================================
# Model persistence
# =========================================================

def ensure_dirs():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)


# =========================================================
# SvxLink service wrapper
# =========================================================

def svxlink_status():
    result = subprocess.run(
        ["systemctl", "is-active", "svxlink.service"],
        text=True,
        capture_output=True
    )

    return result.stdout.strip()

# =========================================================
# Wizard routes
# =========================================================


@app.route("/", methods=["GET"])
def index():
    return redirect(url_for("start"))


@app.route("/start", methods=["GET", "POST"])
def start():
    model = load_node_model()

    if request.method == "POST":
        build = model.setdefault("build", {})
        build["intent"] = "single_channel"
        build.pop("resume_after_reboot", None)

        save_node_model(model)

        return redirect(url_for("platform_page"))

    return render_template("start.html", model=model)


@app.route("/platform", methods=["GET", "POST"])
def platform_page():
    model = load_node_model()
    error = None

    model["platform"] = detect_platform()

    if request.method == "POST":
        if not model["platform"].get("supported", False):
            error = "This platform is not supported."
        else:
            save_node_model(model)
            return redirect(url_for("modem_page"))

    return render_template(
        "platform.html",
        model=model,
        error=error,
    )


@app.route("/modem", methods=["GET", "POST"])
def modem_page():
    model = load_node_model()
    error = None
    profiles = []

    try:
        profiles = list_modem_profiles()
    except (OSError, ValueError) as exc:
        error = f"Unable to load modem profiles: {exc}"

    if request.method == "POST" and error is None:
        profile_id = request.form.get(
            "modem_profile_id", ""
        ).strip()

        available_profiles = {
            profile["profile_id"]: profile
            for profile in profiles
        }

        if profile_id not in available_profiles:
            error = "Please select a valid MMDVM modem."

        else:
            profile = available_profiles[profile_id]
            modem = model.setdefault("modem", {})

            previous_profile = modem.get("profile_id")

            modem["profile_id"] = profile_id
            modem["protocol"] = "uart"

            if previous_profile != profile_id:
                modem["serial_device"] = (
                    profile["serial"].get("device")
                )
                modem["baudrate"] = (
                    profile["serial"].get("baudrate")
                )

            mmdvm = model.setdefault("mmdvm", {})
            mmdvm["duplex"] = True

            capabilities = profile["capabilities"]

            for mode in ("fm", "dmr"):
                mode_config = mmdvm.setdefault(mode, {})

                if not capabilities[mode]:
                    mode_config["enabled"] = False

            if not (
                mmdvm["fm"].get("enabled")
                or mmdvm["dmr"].get("enabled")
            ):
                for mode in ("fm", "dmr"):
                    mmdvm[mode]["enabled"] = capabilities[mode]

            save_node_model(model)

            return redirect(url_for("modem_serial_page"))

    return render_template(
        "modem.html",
        model=model,
        profiles=profiles,
        error=error,
    )


@app.route("/modem-serial", methods=["GET", "POST"])
def modem_serial_page():
    model = load_node_model()
    modem = model.setdefault("modem", {})
    error = None

    profile_id = modem.get("profile_id")

    if not profile_id:
        return redirect(url_for("modem_page"))

    try:
        profile = load_modem_profile(profile_id)
    except (OSError, ValueError):
        return redirect(url_for("modem_page"))

    serial_device = modem.get("serial_device") or ""
    baudrate = modem.get("baudrate") or ""

    if request.method == "POST":
        serial_device = request.form.get(
            "serial_device", ""
        ).strip()

        baudrate = request.form.get(
            "baudrate", ""
        ).strip()

        if (
            not serial_device.startswith("/dev/")
            or serial_device == "/dev/"
            or any(
                char.isspace() or not char.isprintable()
                for char in serial_device
            )
            or ".." in serial_device.split("/")
        ):
            error = "Please enter a valid serial device path."

        else:
            try:
                baudrate = int(baudrate)

                if not 1 <= baudrate <= 4000000:
                    raise ValueError

            except (ValueError, TypeError):
                error = "Please enter a valid serial baud rate."

        if error is None:
            modem["protocol"] = "uart"
            modem["serial_device"] = serial_device
            modem["baudrate"] = baudrate

            save_node_model(model)

            return redirect(url_for("environment_page"))

    return render_template(
        "modem_serial.html",
        model=model,
        profile=profile,
        serial_device=serial_device,
        baudrate=baudrate,
        error=error,
    )


@app.route("/environment", methods=["GET", "POST"])
def environment_page():
    model = load_node_model()
    error = None

    if "environment" not in model:
        model["environment"] = {}

    if request.method == "POST":

        environment = request.form.get("environment", "").strip()

        if not environment:
            error = "Please select an operating environment."

        else:

            if environment == "north_america":
                language = "en_US"
                metar_region = "north_america"

            elif environment == "australia_nz":
                language = "en_AU"
                metar_region = "australia"

            else:
                environment = "british_isles"
                language = "en_GB"
                metar_region = "ukwide"

            model["environment"] = {
                "region": environment,
            }

            model["language"] = {
                "default": language,
            }
            model.setdefault("metar", {})
            model["metar"]["region"] = metar_region

            save_node_model(model)
            if request.form.get("reconfigure") == "1":
                return redirect(url_for("build_page"))

            return redirect(url_for("timezone_page"))

    return render_template(
        "environment.html",
        model=model,
        error=error,
    )


@app.route("/timezone", methods=["GET", "POST"])
def timezone_page():
    model = load_node_model()
    error = None

    if "timezone" not in model:
        model["timezone"] = {}

    environment = (
        model.get("environment", {})
        .get("region", "british_isles")
    )

    timezones = TIMEZONES.get(environment, {})

    if request.method == "POST":

        timezone = request.form.get("timezone", "").strip()

        if not timezone:
            error = "Please select a time zone."

        elif timezone not in timezones:
            error = "Invalid time zone selection."

        else:
            model["timezone"] = {
                "name": timezone,
            }

            save_node_model(model)

            if request.form.get("reconfigure") == "1":
                return redirect(url_for("build_page"))

            return redirect(next_after_timezone(model))

    return render_template(
        "timezone.html",
        model=model,
        timezones=timezones,
        error=error,
    )


def is_multiport_build(model):
    enabled_ports = model.get("ports", {}).get("enabled", [])
    hardware = model.get("hardware", {})
    profile_id = (
        model.get("hardware_profile_id")
        or hardware.get("profile")
        or hardware.get("profile_id")
        or ""
    )

    return (
        profile_id in ("ics_1x","ics_2x", "ics_4x", "ics_8x")
        or len(enabled_ports) > 1
    )


def next_after_timezone(model):
    return url_for("node_page")


def next_after_reflector(model):
    if model.get("mmdvm", {}).get("dmr", {}).get("enabled", False):
        return url_for("mmdvm_dmr_page")

    return url_for("node_info_page")


@app.route("/node", methods=["GET", "POST"])
def node_page():
    model = load_node_model()
    error = None

    callsign = model.get("node", {}).get("callsign") or ""

    if request.method == "POST":
        callsign = request.form.get(
            "callsign", ""
        ).strip().upper()

        if not callsign:
            error = "Please enter the repeater callsign."

        elif not all(
            char.isascii() and char.isalnum()
            for char in callsign
        ):
            error = (
                "The repeater callsign must contain "
                "only letters and numbers."
            )

        else:
            model["node"]["type"] = "repeater"
            model["node"]["callsign"] = callsign

            save_node_model(model)

            if request.form.get("reconfigure") == "1":
                return redirect(url_for("build_page"))

            return redirect(url_for("operating_modes_page"))

    return render_template(
        "node.html",
        model=model,
        callsign=callsign,
        error=error,
    )


@app.route("/operating-modes", methods=["GET", "POST"])
def operating_modes_page():
    model = load_node_model()
    error = None

    profile_id = model.get("modem", {}).get("profile_id")

    if not profile_id:
        return redirect(url_for("modem_page"))

    try:
        capabilities = get_modem_capabilities(profile_id)
    except (OSError, ValueError):
        return redirect(url_for("modem_page"))

    mmdvm = model.setdefault("mmdvm", {})
    fm = mmdvm.setdefault("fm", {})
    dmr = mmdvm.setdefault("dmr", {})

    fm_enabled = fm.get("enabled", False)
    dmr_enabled = dmr.get("enabled", False)

    if fm_enabled and dmr_enabled:
        operating_mode = "fm_dmr"
    elif fm_enabled:
        operating_mode = "fm"
    elif dmr_enabled:
        operating_mode = "dmr"
    else:
        operating_mode = ""

    if request.method == "POST":
        operating_mode = request.form.get(
            "operating_mode", ""
        ).strip()

        if operating_mode not in ("fm", "dmr", "fm_dmr"):
            error = "Please select an operating mode."

        else:
            fm_enabled = operating_mode in ("fm", "fm_dmr")
            dmr_enabled = operating_mode in ("dmr", "fm_dmr")

            if fm_enabled and not capabilities.get("fm"):
                error = "The selected modem does not support FM."

            elif dmr_enabled and not capabilities.get("dmr"):
                error = "The selected modem does not support DMR."

            else:
                fm["enabled"] = fm_enabled
                dmr["enabled"] = dmr_enabled

                mmdvm["duplex"] = True

                model.setdefault("dmrgateway", {})
                model["dmrgateway"]["enabled"] = dmr_enabled

                save_node_model(model)

                if request.form.get("reconfigure") == "1":
                    return redirect(
                        url_for(
                            "modem_radio_page",
                            reconfigure="1",
                        )
                    )

                return redirect(url_for("modem_radio_page"))

    return render_template(
        "operating_modes.html",
        model=model,
        capabilities=capabilities,
        operating_mode=operating_mode,
        error=error,
    )



@app.route("/modem-radio", methods=["GET", "POST"])
def modem_radio_page():
    model = load_node_model()
    errors = []

    mmdvm = model.setdefault("mmdvm", {})
    radio = mmdvm.setdefault("radio", {})

    fm_enabled = mmdvm.get("fm", {}).get("enabled", False)
    dmr_enabled = mmdvm.get("dmr", {}).get("enabled", False)

    if not fm_enabled and not dmr_enabled:
        return redirect(url_for("operating_modes_page"))

    values = dict(radio)

    values["rx_frequency"] = frequency_to_mhz(
        mmdvm.get("rx_frequency")
    )

    values["tx_frequency"] = frequency_to_mhz(
        mmdvm.get("tx_frequency")
    )

    if request.method == "POST":

        frequencies, updated_radio, errors = (
            parse_modem_radio_form(
                request.form,
                radio,
            )
        )

        if not errors:
            mmdvm.update(frequencies)
            mmdvm["radio"] = updated_radio
            mmdvm["duplex"] = True

            save_node_model(model)

            route_arguments = {}

            if request.form.get("reconfigure") == "1":
                route_arguments["reconfigure"] = "1"

            if fm_enabled:
                return redirect(
                    url_for(
                        "mmdvm_fm_page",
                        **route_arguments,
                    )
                )

            return redirect(
                url_for(
                    "mmdvm_dmr_page",
                    **route_arguments,
                )
            )

        values.update(request.form.to_dict())

        for field in RADIO_BOOLEAN_FIELDS:
            values[field] = request.form.get(field) == "1"

    return render_template(
        "modem_radio.html",
        model=model,
        values=values,
        radio_integer_fields=RADIO_INTEGER_FIELDS,
        errors=errors,
    )


@app.route("/mmdvm-fm", methods=["GET", "POST"])
def mmdvm_fm_page():
    model = load_node_model()
    errors = []

    mmdvm = model.setdefault("mmdvm", {})
    fm = mmdvm.setdefault("fm", {})
    dmr = mmdvm.setdefault("dmr", {})

    route_arguments = {}

    if request.values.get("reconfigure") == "1":
        route_arguments["reconfigure"] = "1"

    if not fm.get("enabled", False):

        if dmr.get("enabled", False):
            return redirect(
                url_for(
                    "mmdvm_dmr_page",
                    **route_arguments,
                )
            )

        return redirect(
            url_for(
                "operating_modes_page",
                **route_arguments,
            )
        )

    values = dict(fm)

    if request.method == "POST":

        updated_fm, errors = parse_mmdvm_fm_form(
            request.form,
            fm,
            CTCSS_TONES,
        )

        if not errors:
            mmdvm["fm"] = updated_fm

            save_node_model(model)

            return redirect(
                url_for(
                    "svxbridge_page",
                    **route_arguments,
                )
            )

        values.update(request.form.to_dict())

        for field in FM_BOOLEAN_FIELDS:
            values[field] = request.form.get(field) == "1"

    return render_template(
        "mmdvm_fm.html",
        model=model,
        values=values,
        ctcss_tones=CTCSS_TONES,
        fm_integer_fields=FM_INTEGER_FIELDS,
        fm_float_fields=FM_FLOAT_FIELDS,
        errors=errors,
    )


@app.route("/svxbridge", methods=["GET", "POST"])
def svxbridge_page():
    model = load_node_model()
    errors = []

    mmdvm = model.setdefault("mmdvm", {})
    fm = mmdvm.setdefault("fm", {})
    dmr = mmdvm.setdefault("dmr", {})

    route_arguments = {}

    if request.values.get("reconfigure") == "1":
        route_arguments["reconfigure"] = "1"

    if not fm.get("enabled", False):

        if dmr.get("enabled", False):
            return redirect(
                url_for(
                    "mmdvm_dmr_page",
                    **route_arguments,
                )
            )

        return redirect(
            url_for(
                "operating_modes_page",
                **route_arguments,
            )
        )

    bridge = model.setdefault("svxbridge", {})
    values = dict(bridge)

    if request.method == "POST":

        updated_bridge, errors = parse_svxbridge_form(
            request.form,
            bridge,
        )

        if not errors:
            model["svxbridge"] = updated_bridge

            save_node_model(model)

            return redirect(
                url_for(
                    "ident_page",
                    **route_arguments,
                )
            )

        values.update(request.form.to_dict())

    return render_template(
        "svxbridge.html",
        model=model,
        values=values,
        bridge_address_fields=BRIDGE_ADDRESS_FIELDS,
        bridge_port_fields=BRIDGE_PORT_FIELDS,
        bridge_gain_fields=BRIDGE_GAIN_FIELDS,
        bridge_pty_fields=BRIDGE_PTY_FIELDS,
        errors=errors,
    )


@app.route("/reconfigure/reset", methods=["GET", "POST"])
def reconfigure_reset_page():
    if request.method == "POST":
        confirmation = request.form.get("confirmation", "").strip()

        if confirmation != "RESET":
            return render_template(
                "reconfigure_reset.html",
                error="Type RESET to confirm the full reset.",
            )

        MODEL_BACKUP_DIR.mkdir(parents=True, exist_ok=True)

        if MODEL_FILE.exists():
            timestamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            backup_path = MODEL_BACKUP_DIR / f"node_model.json.bak-{timestamp}"
            shutil.copy2(MODEL_FILE, backup_path)
            MODEL_FILE.unlink()

        return redirect(url_for("start"))

    return render_template(
        "reconfigure_reset.html",
        error=None,
    )


@app.route("/ident", methods=["GET", "POST"])
def ident_page():
    model = load_node_model()
    error = None
    if not model.get("mmdvm", {}).get("fm", {}).get("enabled", False):
        return redirect(
            url_for(
                "operating_modes_page",
                **(
                    {"reconfigure": "1"}
                    if request.values.get("reconfigure") == "1"
                    else {}
                ),
            )
        )
    model.setdefault("ident", {})
    model["ident"].setdefault("short", {})
    model["ident"].setdefault("long", {})

    short_ident = model["ident"]["short"]
    long_ident = model["ident"]["long"]

    if request.method == "POST":
        try:
            short_ident["mode"] = request.form.get("short_ident_mode")
            short_ident["interval"] = int(
                request.form.get("short_ident_interval", "15")
            )

            long_ident["mode"] = request.form.get("long_ident_mode")
            long_ident["interval"] = int(
                request.form.get("long_ident_interval", "60")
            )

            short_ident["announce_enable"] = (
                request.form.get("short_announce_enable") == "1"
            )

            long_ident["announce_enable"] = (
                request.form.get("long_announce_enable") == "1"
            )

            short_upload = request.files.get("short_announce_file")
            long_upload = request.files.get("long_announce_file")

            short_file = save_ident_upload(
                short_upload,
                "single_short_ident",
            )

            long_file = save_ident_upload(
                long_upload,
                "single_long_ident",
            )

            if short_file:
                short_ident["announce_file"] = short_file
            else:
                short_ident["announce_file"] = short_ident.get(
                    "announce_file",
                    "",
                )

            if long_file:
                long_ident["announce_file"] = long_file
            else:
                long_ident["announce_file"] = long_ident.get(
                    "announce_file",
                    "",
                )

            save_node_model(model)
            if request.form.get("reconfigure") == "1":
                return redirect(url_for("build_page"))
            return redirect(url_for("cw_page"))

        except ValueError:
            error = "Identification intervals must be numeric."

        except Exception as exc:
            error = f"Announcement file upload failed: {exc}"

    return render_template(
        "ident.html",
        model=model,
        error=error,
        version_info=get_version_info(),
    )


@app.route("/cw", methods=["GET", "POST"])
def cw_page():
    model = load_node_model()
    error = None

    if not model.get("mmdvm", {}).get("fm", {}).get("enabled", False):
        return redirect(
            url_for(
                "operating_modes_page",
                **(
                    {"reconfigure": "1"}
                    if request.values.get("reconfigure") == "1"
                    else {}
                ),
            )
        )

    if "cw" not in model:
        model["cw"] = {
            "amp": -10,
            "pitch": 650,
            "cpm": 95,
        }

    if request.method == "POST":
        try:
            cw_amp = int(request.form.get("cw_amp", "-10"))
            cw_pitch = int(request.form.get("cw_pitch", "650"))
            cw_cpm = int(request.form.get("cw_cpm", "95"))
        except ValueError:
            error = "CW settings must be numeric."
        else:
            if cw_amp > -10 or cw_amp < -30:
                error = "CW amplitude must be between -10 and -30 dB."
            elif cw_pitch < 400 or cw_pitch > 1000:
                error = "CW pitch must be between 400 and 1000 Hz."
            elif cw_cpm < 60 or cw_cpm > 160:
                error = "CW speed must be between 60 and 160 CPM."
            else:
                model["cw"] = {
                    "amp": cw_amp,
                    "pitch": cw_pitch,
                    "cpm": cw_cpm,
                }

                save_node_model(model)
                if request.form.get("reconfigure") == "1":
                    return redirect(url_for("build_page"))
                return redirect(url_for("courtesy_page"))

    return render_template(
        "cw.html",
        model=model,
        error=error,
    )
    

@app.route("/courtesy", methods=["GET", "POST"])
def courtesy_page():
    model = load_node_model()
    error = None
    reconfigure = request.values.get("reconfigure") == "1"

    if not model.get("mmdvm", {}).get("fm", {}).get("enabled", False):
        return redirect(
            url_for(
                "operating_modes_page",
                **({"reconfigure": "1"} if reconfigure else {}),
            )
        )

    tones = get_installation_tones(model)

    if request.method == "POST":
        courtesy_mode = request.form.get(
            "courtesy_mode", ""
        ).strip()

        idle_mode = request.form.get(
            "idle_mode", ""
        ).strip()

        closedown_mode = request.form.get(
            "closedown_mode", ""
        ).strip()

        if courtesy_mode not in (
            "none",
            "A",
            "D",
            "E",
            "I",
            "K",
            "M",
            "N",
            "R",
            "S",
            "T",
            "U",
            "X",
        ):
            error = "Please select a valid courtesy tone."

        elif idle_mode not in (
            "chime",
            "pip",
            "silence",
        ):
            error = "Please select a valid idle tone."

        elif closedown_mode not in (
            "none",
            "biboop",
            "va",
        ):
            error = "Please select a valid closedown tone."

        else:
            model["tones"] = {
                "courtesy_mode": courtesy_mode,
                "courtesy_frequency": tones.get(
                    "courtesy_frequency", 800
                ),
                "idle_mode": idle_mode,
                "closedown_mode": closedown_mode,
            }

            model.setdefault("build", {})
            model["build"]["tones_configured"] = True

            save_node_model(model)

            if reconfigure:
                return redirect(url_for("build_page"))

            return redirect(url_for("online_control_page"))

    return render_template(
        "courtesy.html",
        model=model,
        tones=tones,
        error=error,
        version_info=get_version_info(),
    )


@app.route("/online-control", methods=["GET", "POST"])
def online_control_page():
    model = load_node_model()
    reconfigure = request.values.get("reconfigure") == "1"
    error = None

    if not model.get("mmdvm", {}).get("fm", {}).get("enabled", False):
        return redirect(
            url_for(
                "operating_modes_page",
                **({"reconfigure": "1"} if reconfigure else {}),
            )
        )

    configuration = model.get("online_control", {})

    control = {
        "key": "single",
        "label": model.get("node", {}).get("callsign") or "FM repeater",
        "enabled": configuration.get("enabled", False),
        "command": configuration.get("command", ""),
    }

    if request.method == "POST":
        control["enabled"] = (
            request.form.get("single_enabled") == "1"
        )

        control["command"] = request.form.get(
            "single_command", ""
        ).strip()

        command = control["command"]

        if control["enabled"] and (
            len(command) != 6
            or any(
                character not in "0123456789"
                for character in command
            )
        ):
            error = (
                "Enter exactly six digits for the private command."
            )

        if error is None:
            model["online_control"] = {
                "enabled": control["enabled"],
                "command": control["command"],
            }

            save_node_model(model)

            if reconfigure:
                return redirect(url_for("build_page"))

            return redirect(url_for("repeater_page"))

    return render_template(
        "online_control.html",
        controls=[control],
        reconfigure=reconfigure,
        error=error,
        version_info=get_version_info(),
    )


@app.route("/repeater", methods=["GET", "POST"])
def repeater_page():
    model = load_node_model()
    error = None
    reconfigure = request.values.get("reconfigure") == "1"

    if not model.get("mmdvm", {}).get("fm", {}).get("enabled", False):
        return redirect(
            url_for(
                "operating_modes_page",
                **({"reconfigure": "1"} if reconfigure else {}),
            )
        )

    if "repeater" not in model:
        model["repeater"] = {
            "idle_timeout": 10,
            "sql_timeout": 180,
            "idle_tone": "chime",
            "down_tone": "biboop",
        }

    if request.method == "POST":
        try:
            idle_timeout = int(request.form.get("idle_timeout", "10"))
            sql_timeout = int(request.form.get("sql_timeout", "180"))
        except ValueError:
            error = "Timeout values must be numeric."
        else:

            if idle_timeout < 0 or idle_timeout > 10:
                error = (
                    "Idle timeout must be between 0 and "
                    "10 seconds."
                )

            elif sql_timeout < 120 or sql_timeout > 300:
                error = "SQL timeout must be between 120 and 300 seconds."

            else:
                repeater = model.setdefault("repeater", {})
                repeater["idle_timeout"] = idle_timeout
                repeater["sql_timeout"] = sql_timeout
                model["repeater"] = repeater

                save_node_model(model)
                if reconfigure:
                    return redirect(url_for("build_page"))
                return redirect(url_for("modules_page"))

    return render_template(
        "repeater.html",
        model=model,
        error=error,
        reconfigure=reconfigure,
    )
    

@app.route("/modules", methods=["GET", "POST"])
def modules_page():

    model = load_node_model()

    reconfigure = (
        request.values.get("reconfigure") == "1"
    )

    if not model.get("mmdvm", {}).get("fm", {}).get("enabled", False):
        return redirect(
            url_for(
                "operating_modes_page",
                **({"reconfigure": "1"} if reconfigure else {}),
            )
        )

    if request.method == "POST":

        modules = [
            "ModuleHelp",
            "ModuleParrot",
        ]

        echolink_enabled = (
            request.form.get("module_echolink") == "yes"
        )

        metar_enabled = (
            request.form.get("module_metar") == "yes"
        )

        if echolink_enabled:
            modules.append("ModuleEchoLink")

        if metar_enabled:
            modules.append("ModuleMetarInfo")

        model["modules"]["enabled"] = modules
        model["echolink"]["enabled"] = echolink_enabled
        model["metar"]["enabled"] = metar_enabled

        save_node_model(model)

        if echolink_enabled:
            route_arguments = {}

            if reconfigure:
                route_arguments["return_to"] = "build"

            return redirect(
                url_for(
                    "echolink_page",
                    **route_arguments,
                )
            )

        if metar_enabled:
            route_arguments = {}

            if reconfigure:
                route_arguments["return_to"] = "build"

            return redirect(
                url_for(
                    "metar_default_page",
                    **route_arguments,
                )
            )

        if reconfigure:
            return redirect(url_for("build_page"))

        return redirect(url_for("reflector_page"))

    return render_template(
        "modules.html",
        model=model,
        reconfigure=reconfigure,
    )


@app.route("/echolink", methods=["GET", "POST"])
def echolink_page():

    model = load_node_model()
    error = None

    return_to = str(
        request.values.get("return_to") or ""
    ).strip()

    if return_to not in {
        "",
        "build",
    }:
        return_to = ""

    if not model.get("mmdvm", {}).get("fm", {}).get("enabled", False):
        return redirect(
            url_for(
                "operating_modes_page",
                **(
                    {"reconfigure": "1"}
                    if return_to == "build"
                    else {}
                ),
            )
        )

    if not model.get("echolink", {}).get("enabled", False):
        return redirect(
            url_for(
                "modules_page",
                **(
                    {"reconfigure": "1"}
                    if return_to == "build"
                    else {}
                ),
            )
        )

    location_text = str(
        model.get(
            "echolink",
            {},
        ).get("location") or ""
    ).strip()

    if location_text.lower().startswith("[svx]"):
        location_text = location_text[5:].lstrip()

    if request.method == "POST":

        callsign = request.form.get(
            "echolink_callsign",
            "",
        ).strip().upper()

        password = request.form.get(
            "echolink_password",
            "",
        ).strip()

        sysopname = request.form.get(
            "echolink_sysopname",
            "",
        ).strip()

        location_text = request.form.get(
            "echolink_location",
            "",
        ).strip()

        location = f"[Svx] {location_text}"

        if not callsign.endswith(("-L", "-R")):
            error = "EchoLink callsign must end in -L or -R."

        elif not password:
            error = "EchoLink password is required."

        elif not sysopname:
            error = "EchoLink sysop name is required."

        elif not location_text:
            error = "EchoLink location is required."

        elif len(location_text) > 12:
            error = (
                "EchoLink location must be 12 characters or "
                "fewer after [Svx]."
            )

        else:
            model["echolink"] = {
                "enabled": True,
                "callsign": callsign,
                "password": password,
                "sysopname": sysopname,
                "location": location,
            }

            save_node_model(model)

            if model["metar"]["enabled"]:
                route_arguments = {}

                if return_to:
                    route_arguments["return_to"] = return_to

                return redirect(
                    url_for(
                        "metar_default_page",
                        **route_arguments,
                    )
                )

            if return_to == "build":
                return redirect(url_for("build_page"))

            return redirect(url_for("reflector_page"))

    return render_template(
        "echolink.html",
        model=model,
        location_text=location_text,
        return_to=return_to,
        error=error,
    )


@app.route("/metar-default", methods=["GET", "POST"])
def metar_default_page():
    model = load_node_model()
    error = None
    return_to = str(
        request.values.get("return_to") or ""
    ).strip()

    if return_to not in {
        "",
        "build",
    }:
        return_to = ""

    if not model.get("mmdvm", {}).get("fm", {}).get("enabled", False):
        return redirect(
            url_for(
                "operating_modes_page",
                **(
                    {"reconfigure": "1"}
                    if return_to == "build"
                    else {}
                ),
            )
        )

    if not model.get("metar", {}).get("enabled", False):
        return redirect(
            url_for(
                "modules_page",
                **(
                    {"reconfigure": "1"}
                    if return_to == "build"
                    else {}
                ),
            )
        )
        return_to = ""
    if "metar" not in model:
        model["metar"] = {}

    region = model["metar"].get("region") or "ukwide"

    if region not in METAR_REGIONS:
        region = "ukwide"
        model["metar"]["region"] = region
        save_node_model(model)

    airports = METAR_REGIONS[region]

    if request.method == "POST":
        startdefault = request.form.get("startdefault", "").strip().upper()

        if not startdefault:
            error = "Please select a default airport."
        elif startdefault not in airports:
            error = "Selected airport is not valid for this region."
        else:
            model["metar"]["startdefault"] = startdefault
            save_node_model(model)
            route_arguments = {}

            if return_to:
                route_arguments["return_to"] = return_to

            return redirect(
                url_for(
                    "metar_airports_page",
                    **route_arguments,
                )
            )

    return render_template(
        "metar_default.html",
        model=model,
        airports=airports,
        return_to=return_to,
        error=error,
        version_info=get_version_info(),
    )


@app.route("/metar-airports", methods=["GET", "POST"])
def metar_airports_page():
    model = load_node_model()
    error = None
    return_to = str(
        request.values.get("return_to") or ""
    ).strip()

    if return_to not in {
        "",
        "build",
    }:
        return_to = ""

    if not model.get("mmdvm", {}).get("fm", {}).get("enabled", False):
        return redirect(
            url_for(
                "operating_modes_page",
                **(
                    {"reconfigure": "1"}
                    if return_to == "build"
                    else {}
                ),
            )
        )

    if not model.get("metar", {}).get("enabled", False):
        return redirect(
            url_for(
                "modules_page",
                **(
                    {"reconfigure": "1"}
                    if return_to == "build"
                    else {}
                ),
            )
        )
    region = model["metar"].get("region", "ukwide")
    airports = METAR_REGIONS.get(region, {})

    startdefault = model["metar"].get("startdefault", "")

    if request.method == "POST":
        selected_airports = request.form.getlist("airports")

        if len(selected_airports) > 6:
            error = "Please select no more than 6 additional airports."

        elif any(
            airport not in airports
            for airport in selected_airports
        ):
            error = "One or more selected airports are invalid for this region."

        elif len(selected_airports) != len(set(selected_airports)):
            error = "Duplicate airports are not permitted."
        elif startdefault in selected_airports:
            error = (
                "The default airport cannot also be selected "
                "as an additional airport."
            )
        else:
            model["metar"]["airports"] = selected_airports
            save_node_model(model)

            if return_to == "build":
                return redirect(url_for("build_page"))

            return redirect(url_for("reflector_page"))
    return render_template(
        "metar_airports.html",
        model=model,
        airports=airports,
        startdefault=startdefault,
        error=error,
        return_to=return_to,
        version_info=get_version_info(),
    )


FEDERATION_REFLECTORS = {
    "north_america": {
        "name": "North America",
        "host": "north.america.svxlink.net",
        "port": 35300,
        "url": "https://north.america.svxlink.net",
        "suggested_monitor_tgs": [310],
    },
    "ukwide": {
        "name": "UKWide",
        "host": "uk.wide.svxlink.uk",
        "port": 35300,
        "url": "https://ukwide.svxlink.net",
        "suggested_monitor_tgs": [235],
    },
    "australia_nz": {
        "name": "Australia / New Zealand",
        "host": "australia.svxlink.net",
        "port": 35300,
        "url": "https://au.svxlink.net",
        "suggested_monitor_tgs": [505],
    },
    "yorkshire": {
        "name": "YorkshireNet Reflector",
        "host": "yorkshire.svxlink.uk",
        "port": 5310,
        "url": "https://svxlink.qsos.uk/",
        "suggested_monitor_tgs": [23450],
    },
}


@app.route("/reflector", methods=["GET", "POST"])
def reflector_page():
    model = load_node_model()
    error = None

    reflector = model.setdefault("reflector", {})

    valid_routes = {
        "none",
        "federation",
        "v2",
        "v3",
    }

    selected_route = str(
        reflector.get("route") or "none"
    ).strip().lower()

    if selected_route not in valid_routes:
        selected_route = "none"

    if request.method == "POST":
        requested_route = str(
            request.form.get("reflector_route") or ""
        ).strip().lower()

        if requested_route not in valid_routes:
            error = "Please select a valid reflector access route."

        elif requested_route == "none":
            reflector["enabled"] = False
            reflector["route"] = "none"
            model["reflector"] = reflector

            save_node_model(model)

            if request.form.get("reconfigure") == "1":
                return redirect(url_for("build_page"))

            return redirect(next_after_reflector(model))

        else:
            previous_route = str(
                reflector.get("route") or "none"
            ).strip().lower()

            reflector["route"] = requested_route

            if previous_route != requested_route:
                reflector["enabled"] = False

            model["reflector"] = reflector
            save_node_model(model)

            route_endpoints = {
                "federation": "reflector_federation_page",
                "v2": "reflector_v2_page",
                "v3": "reflector_v3_page",
            }

            route_arguments = {}

            if request.form.get("reconfigure") == "1":
                route_arguments["reconfigure"] = "1"

            return redirect(
                url_for(
                    route_endpoints[requested_route],
                    **route_arguments,
                )
            )

    return render_template(
        "reflector.html",
        model=model,
        selected_route=selected_route,
        primary_callsign=model.get("node", {}).get("callsign"),
        error=error,
        version_info=get_version_info(),
    )


@app.route("/reflector/federation", methods=["GET", "POST"])
def reflector_federation_page():
    model = load_node_model()
    error = None
    if not model.get("mmdvm", {}).get("fm", {}).get("enabled", False):
        return redirect(
            url_for(
                "operating_modes_page",
                **(
                    {"reconfigure": "1"}
                    if request.values.get("reconfigure") == "1"
                    else {}
                ),
            )
        )
    reflector = model.setdefault("reflector", {})
    federation = reflector.setdefault("federation", {})

    selected_network_id = str(
        federation.get("network_id") or ""
    ).strip()

    if request.method == "POST":
        selected_network_id = str(
            request.form.get("network_id") or ""
        ).strip()

        auth_key = str(
            request.form.get("auth_key") or ""
        ).strip()

        if selected_network_id not in FEDERATION_REFLECTORS:
            error = "Please select a Federation Family reflector."

        elif len(auth_key) != 16:
            error = (
                "The Federation subscription password must be "
                "exactly 16 characters."
            )

        else:
            selected = FEDERATION_REFLECTORS[
                selected_network_id
            ]

            federation.update({
                "network_id": selected_network_id,
                "name": selected["name"],
                "host": selected["host"],
                "port": selected["port"],
                "auth_key": auth_key,
            })

            reflector["enabled"] = True
            reflector["route"] = "federation"
            reflector["federation"] = federation

            model["reflector"] = reflector
            save_node_model(model)

            if request.form.get("reconfigure") == "1":
                return redirect(url_for("build_page"))

            return redirect(next_after_reflector(model))

    return render_template(
        "reflector_federation.html",
        model=model,
        reflectors=FEDERATION_REFLECTORS,
        federation=federation,
        selected_network_id=selected_network_id,
        primary_callsign=model.get("node", {}).get("callsign"),
        error=error,
        version_info=get_version_info(),
    )


@app.route("/reflector/v2", methods=["GET", "POST"])
def reflector_v2_page():
    model = load_node_model()
    error = None
    if not model.get("mmdvm", {}).get("fm", {}).get("enabled", False):
        return redirect(
            url_for(
                "operating_modes_page",
                **(
                    {"reconfigure": "1"}
                    if request.values.get("reconfigure") == "1"
                    else {}
                ),
            )
        )
    reflector = model.setdefault("reflector", {})
    v2 = reflector.setdefault("v2", {})

    if request.method == "POST":
        name = str(
            request.form.get("name") or ""
        ).strip()

        host = str(
            request.form.get("host") or ""
        ).strip()

        port_text = str(
            request.form.get("port") or ""
        ).strip()

        auth_key = str(
            request.form.get("auth_key") or ""
        ).strip()

        try:
            port = int(port_text)
        except ValueError:
            port = None

        if not name:
            error = "Please enter a name for the reflector."

        elif not host:
            error = (
                "Please enter the reflector hostname or IP address."
            )

        elif port is None or port < 1 or port > 65535:
            error = (
                "Reflector port must be a number between 1 and 65535."
            )

        elif not auth_key:
            error = (
                "Please enter the authentication password supplied "
                "by the reflector administrator."
            )

        else:
            v2.update({
                "name": name,
                "host": host,
                "port": port,
                "auth_key": auth_key,
            })

            reflector["enabled"] = True
            reflector["route"] = "v2"
            reflector["v2"] = v2

            model["reflector"] = reflector
            save_node_model(model)

            if request.form.get("reconfigure") == "1":
                return redirect(url_for("build_page"))

            return redirect(next_after_reflector(model))

    return render_template(
        "reflector_v2.html",
        model=model,
        v2=v2,
        primary_callsign=model.get("node", {}).get("callsign"),
        error=error,
        version_info=get_version_info(),
    )


@app.route("/reflector/v3", methods=["GET", "POST"])
def reflector_v3_page():
    model = load_node_model()
    error = None
    if not model.get("mmdvm", {}).get("fm", {}).get("enabled", False):
        return redirect(
            url_for(
                "operating_modes_page",
                **(
                    {"reconfigure": "1"}
                    if request.values.get("reconfigure") == "1"
                    else {}
                ),
            )
        )
    reflector = model.setdefault("reflector", {})
    v3 = reflector.setdefault("v3", {})
    subject = v3.setdefault("subject", {})

    if request.method == "POST":
        name = str(
            request.form.get("name") or ""
        ).strip()

        host = str(
            request.form.get("host") or ""
        ).strip()

        port_text = str(
            request.form.get("port") or ""
        ).strip()

        given_name = str(
            request.form.get("given_name") or ""
        ).strip()

        surname = str(
            request.form.get("surname") or ""
        ).strip()

        organizational_unit = str(
            request.form.get("organizational_unit") or ""
        ).strip()

        organization = str(
            request.form.get("organization") or ""
        ).strip()

        locality = str(
            request.form.get("locality") or ""
        ).strip()

        state_or_province = str(
            request.form.get("state_or_province") or ""
        ).strip()

        country = str(
            request.form.get("country") or ""
        ).strip().upper()

        email = str(
            request.form.get("email") or ""
        ).strip()

        try:
            port = int(port_text)
        except ValueError:
            port = None

        if not name:
            error = "Please enter a name for the reflector."

        elif not host:
            error = (
                "Please enter the reflector hostname or IP address."
            )

        elif port is None or port < 1 or port > 65535:
            error = (
                "Reflector port must be a number between 1 and 65535."
            )

        elif not given_name:
            error = "Please enter the certificate given name."

        elif not surname:
            error = "Please enter the certificate surname."

        elif not organizational_unit:
            error = (
                "Please enter the certificate organizational unit."
            )

        elif not organization:
            error = "Please enter the certificate organization."

        elif not locality:
            error = "Please enter the certificate locality."

        elif not state_or_province:
            error = (
                "Please enter the certificate state or province."
            )

        elif len(country) != 2 or not country.isalpha():
            error = (
                "Certificate country must be a two-letter code."
            )

        elif (
            not email
            or "@" not in email
            or email.startswith("@")
            or email.endswith("@")
        ):
            error = "Please enter a valid certificate email address."

        else:
            subject.update({
                "given_name": given_name,
                "surname": surname,
                "organizational_unit": (
                    organizational_unit
                ),
                "organization": organization,
                "locality": locality,
                "state_or_province": (
                    state_or_province
                ),
                "country": country,
                "email": email,
            })

            v3.update({
                "name": name,
                "host": host,
                "port": port,
                "subject": subject,
            })

            reflector["enabled"] = True
            reflector["route"] = "v3"
            reflector["v3"] = v3

            model["reflector"] = reflector
            save_node_model(model)

            if request.form.get("reconfigure") == "1":
                return redirect(url_for("build_page"))

            return redirect(next_after_reflector(model))

    return render_template(
        "reflector_v3.html",
        model=model,
        v3=v3,
        subject=subject,
        primary_callsign=model.get("node", {}).get("callsign"),
        error=error,
        version_info=get_version_info(),
    )
## Wifi


@app.route("/wifi", methods=["GET", "POST"])
def wifi_page():
    screen = []
    ssid = ""
    password = ""

    if request.method == "POST":
        ssid = request.form.get("ssid", "").strip()
        password = request.form.get("password", "").strip()

        if "btnScan" in request.form:
            screen = wifi_scan()

        elif "btnConnList" in request.form:
            screen = connection_list()

        elif "btnWifiStatus" in request.form:
            screen = wifi_status()

        elif "btnWifiOn" in request.form:
            screen = wifi_on()

        elif "btnAdd" in request.form:
            screen = connect_wifi(ssid, password)

        elif "btnSwitch" in request.form:
            screen = switch_wifi(ssid)

        elif "btnDelete" in request.form:
            screen = delete_wifi(ssid)

        elif "btnHotspotStatus" in request.form:
            screen = hotspot_status()

        elif "btnStartHotspot" in request.form:
            screen = start_hotspot()

        elif "btnStopHotspot" in request.form:
            screen = stop_hotspot()

    return render_template(
        "wifi.html",
        screen=screen,
        ssid=ssid,
        password=password,
    )
## End Wifi


def get_aprs_server_suggestion(model):
    """
    Return the documented initial APRS server suggestion where applicable.
    """
    environment = (
        model.get("environment", {}).get("region")
        or "british_isles"
    )

    if environment == "british_isles":
        return "euro.aprs2.net:14580"

    return ""


@app.route("/node-info", methods=["GET", "POST"])
def node_info_page():

    model = load_node_model()
    mmdvm = model.get("mmdvm", {})

    rx_frequency_mhz = frequency_to_mhz(
        mmdvm.get("rx_frequency")
    )

    tx_frequency_mhz = frequency_to_mhz(
        mmdvm.get("tx_frequency")
    )
    offset_khz = calculate_repeater_offset_khz(
        mmdvm.get("rx_frequency"),
        mmdvm.get("tx_frequency"),
    )

    repeater_offset_mhz = (
        format(offset_khz / 1000, "+.4f")
        if offset_khz is not None
        else ""
    )

    if "node_info" not in model:
        model["node_info"] = {}

    node_info = model["node_info"]

    location_info = model.setdefault(
        "location_info",
        {},
    )

    echolink_enabled = bool(
        model.get("echolink", {}).get("enabled")
    )

    aprs_server_suggestion = get_aprs_server_suggestion(
        model
    )

    errors = []

    if request.method == "POST":

        node_info = update_node_information_from_form(
            model,
            request.form,
        )
        location_info = (
            update_location_information_from_form(
                model,
                request.form,
            )
        )

        validation_errors = validate_node_information(model)

        if validation_errors:
            errors = validation_errors
        else:
            save_node_model(model)

            return redirect(url_for("review_page"))

    return render_template(
        "node_info.html",
        node_info=node_info,
        location_info=location_info,
        echolink_enabled=echolink_enabled,
        aprs_server_suggestion=aprs_server_suggestion,
        rx_frequency_mhz=rx_frequency_mhz,
        tx_frequency_mhz=tx_frequency_mhz,
        repeater_offset_mhz=repeater_offset_mhz,
        version_info=get_version_info(),
        errors=errors,
    )


def update_node_information_from_form(model, form):
    """
    Update the shared node-information model from either the setup
    form or the protected runtime editing form.
    """

    node_info = model.setdefault("node_info", {})
    node_info["enabled"] = (
        form.get("node_info_enabled") == "yes"
    )
    node_info["nodeLocation"] = str(
        form.get("node_location") or ""
    ).strip()

    node_info["qth_name"] = str(
        form.get("qth_name") or ""
    ).strip()

    node_info["sysop"] = str(
        form.get("sysop") or ""
    ).strip().upper()

    node_info["lat"] = str(
        form.get("lat") or ""
    ).strip()

    node_info["long"] = str(
        form.get("long") or ""
    ).strip()

    node_info["locator"] = str(
        form.get("locator") or ""
    ).strip().upper()

    node_info["lat_dms"] = str(
        form.get("lat_dms") or ""
    ).strip().upper()

    node_info["long_dms"] = str(
        form.get("long_dms") or ""
    ).strip().upper()

    mmdvm = model.get("mmdvm", {})

    node_info["rx_freq"] = frequency_to_mhz(
        mmdvm.get("rx_frequency")
    )

    node_info["tx_freq"] = frequency_to_mhz(
        mmdvm.get("tx_frequency")
    )

    node_info["tx_power"] = str(
        form.get("tx_power") or ""
    ).strip()

    node_info["antenna"] = str(
        form.get("antenna") or ""
    ).strip()

    node_info["antenna_height"] = str(
        form.get("antenna_height") or ""
    ).strip()

    node_info["antenna_gain"] = str(
        form.get("antenna_gain") or ""
    ).strip()

    antenna_height_unit = str(
        form.get("antenna_height_unit") or "m"
    ).strip().lower()

    if antenna_height_unit not in ("m", "feet"):
        antenna_height_unit = "m"

    node_info["antenna_height_unit"] = antenna_height_unit

    node_info["antenna_direction"] = str(
        form.get("antenna_direction") or ""
    ).strip()

    # Dashboard-generated node information is always public.
    node_info["hidden"] = False

    model["node_info"] = node_info

    return node_info


def update_location_information_from_form(model, form):
    """
    Update installation-wide LocationInfo settings from either the
    setup form or the protected runtime editing form.

    Validation is performed separately.
    """

    location_info = model.setdefault(
        "location_info",
        {},
    )

    location_info["enabled"] = (
        form.get("location_info_enabled") == "yes"
    )
    if not location_info["enabled"]:
        return location_info

    location_info["aprs_server_list"] = str(
        form.get("aprs_server_list") or ""
    ).strip()

    echolink_enabled = bool(
        model.get("echolink", {}).get("enabled")
    )

    location_info["publish_echolink_status"] = (
        echolink_enabled
        and form.get("publish_echolink_status") == "yes"
    )

    location_info["status_server_list"] = str(
        form.get("status_server_list")
        or "aprs.echolink.org:5199"
    ).strip()

    mmdvm = model.get("mmdvm", {})

    offset_khz = calculate_repeater_offset_khz(
        mmdvm.get("rx_frequency"),
        mmdvm.get("tx_frequency"),
    )

    location_info["tx_offset_khz"] = (
        int(offset_khz) if offset_khz is not None else None
    )

    location_info["narrow"] = True

    beacon_interval = str(
        form.get("beacon_interval") or "10"
    ).strip()

    try:
        numeric_beacon_interval = float(
            beacon_interval
        )

        if numeric_beacon_interval.is_integer():
            location_info["beacon_interval"] = int(
                numeric_beacon_interval
            )
        else:
            location_info["beacon_interval"] = (
                beacon_interval
            )

    except (TypeError, ValueError):
        location_info["beacon_interval"] = (
            beacon_interval
        )

    location_info["comment"] = str(
        form.get("location_comment") or ""
    ).strip()

    model["location_info"] = location_info

    return location_info


@app.route("/edit/node-info", methods=["GET", "POST"])
def node_info_edit_page():
    saved = request.args.get("saved") == "1"
    reconfigure = (
        request.values.get("reconfigure") == "1"
    )
    if not session.get("authorised"):
        return redirect(url_for("authorise_page", next=request.path))

    model = load_node_model()

    mmdvm = model.get("mmdvm", {})

    rx_frequency_mhz = frequency_to_mhz(
        mmdvm.get("rx_frequency")
    )

    tx_frequency_mhz = frequency_to_mhz(
        mmdvm.get("tx_frequency")
    )

    offset_khz = calculate_repeater_offset_khz(
        mmdvm.get("rx_frequency"),
        mmdvm.get("tx_frequency"),
    )

    repeater_offset_mhz = (
        format(offset_khz / 1000, "+.4f")
        if offset_khz is not None
        else ""
    )

    if "node_info" not in model:
        model["node_info"] = {}

    node_info = model["node_info"]

    location_info = model.setdefault(
        "location_info",
        {},
    )

    echolink_enabled = bool(
        model.get("echolink", {}).get("enabled")
    )

    aprs_server_suggestion = get_aprs_server_suggestion(
        model
    )

    errors = []

    if request.method == "POST":

        node_info = update_node_information_from_form(
            model,
            request.form,
        )

        location_info = (
            update_location_information_from_form(
                model,
                request.form,
            )
        )

        validation_errors = validate_node_information(model)

        if validation_errors:
            errors = validation_errors
        else:
            save_node_model(model)

            if reconfigure:
                return redirect(url_for("build_page"))

            return redirect(
                url_for(
                    "node_info_edit_page",
                    saved="1",
                )
            )

    return render_template(
        "node_info_edit.html",
        node_info=node_info,
        location_info=location_info,
        echolink_enabled=echolink_enabled,
        aprs_server_suggestion=aprs_server_suggestion,
        version_info=get_version_info(),
        reconfigure=reconfigure,
        saved=saved,
        rx_frequency_mhz=rx_frequency_mhz,
        tx_frequency_mhz=tx_frequency_mhz,
        repeater_offset_mhz=repeater_offset_mhz,
        errors=errors,
    )


@app.route("/review", methods=["GET", "POST"])
def review_page():

    model = load_node_model()

    if not model.get(
        "dashboard_auth",
        {},
    ).get("password_hash"):
        return redirect(url_for("setup_auth_page"))

    validation = validate_build(model)

    validation_errors = validation.get(
        "validation_errors",
        [],
    )

    platform_errors = validation.get(
        "platform_errors",
        [],
    )

    review_allowed = not (
        validation_errors
        or platform_errors
    )

    if request.method == "POST" and review_allowed:
        return redirect(url_for("build_page"))

    reflector = model.get("reflector", {})

    reflector_operational = reflector.get(
        "operational",
        {},
    )

    return render_template(
        "review.html",
        model=model,
        validation_errors=validation_errors,
        platform_errors=platform_errors,
        review_allowed=review_allowed,
        primary_callsign=model.get("node", {}).get("callsign"),
        reflector=reflector,
        reflector_operational=reflector_operational,
        tones=get_installation_tones(model),
        location_info=model.get("location_info", {}),
        node_information_errors=validate_node_information(model),
        version_info=get_version_info(),
    )


@app.route("/build", methods=["GET", "POST"])
def build_page():

    model = load_node_model()
    result = None

    hardware = model.get("hardware", {})

    enabled_ports = [
        str(port)
        for port in model.get("ports", {}).get("enabled", [])
    ]

    if not enabled_ports:
        enabled_ports = ["1"]

    is_multi_port = (
        hardware.get("family") == "ics"
        or len(enabled_ports) > 1
    )

    validation = validate_build(model)
    validation_errors = validation.get(
        "validation_errors",
        [],
    )
    platform_errors = validation.get(
        "platform_errors",
        [],
    )

    build_allowed = not (
        validation_errors
        or platform_errors
    )

    if request.method == "POST":

        if not build_allowed:
            return render_template(
                "build.html",
                model=model,
                build_result=None,
                is_multi_port=is_multi_port,
                validation_errors=validation_errors,
                platform_errors=platform_errors,
                build_allowed=False,
                version_info=get_version_info(),
            )

        result = build_svxlink_configuration(
            model,
            restart=True,
        )

        return render_template(
            "done.html",
            model=model,
            svxlink_status=result.get("service_status"),
            build_result=result,
            error=(
                None
                if result.get("success")
                else "Build or launch failed."
            ),
            is_multi_port=is_multi_port,
            version_info=get_version_info(),
        )

    return render_template(
        "build.html",
        model=model,
        build_result=result,
        is_multi_port=is_multi_port,
        validation_errors=validation_errors,
        platform_errors=platform_errors,
        build_allowed=build_allowed,
        version_info=get_version_info(),
    )


@app.route("/setup-auth", methods=["GET", "POST"])
def setup_auth_page():

    model = load_node_model()

    auth = model.get(
        "dashboard_auth",
        {},
    )

    error = None

    if request.method == "POST":

        username = request.form.get(
            "username",
            "",
        ).strip()

        password = request.form.get(
            "password",
            "",
        ).strip()

        if not username or not password:
            error = "Username and password are required."

        else:
            model["dashboard_auth"] = {
                "username": username,
                "password_hash": generate_password_hash(password),
            }

            save_node_model(model)
            session.permanent = True
            session["authorised"] = True

            return redirect(url_for("start"))

    return render_template(
        "setup_auth.html",
        auth=auth,
        error=error,
        version_info=get_version_info(),
    )


@app.route("/done", methods=["GET"])
def done():
    model = load_node_model()

    return render_template(
        "done.html",
        model=model,
        svxlink_status=svxlink_status(),
    )


@app.route("/launch", methods=["POST"])
def launch():
    model = load_node_model()

    result = build_svxlink_configuration(
        model,
        restart=True,
    )

    return render_template(
        "done.html",
        model=model,
        svxlink_status=result.get("service_status"),
        build_result=result,
        error=None if result.get("success") else "Build or launch failed.",
    )


STREAMER_HEALTH_URL = "http://127.0.0.1:8766/health"


def streamer_is_available():
    try:
        with urllib.request.urlopen(
            STREAMER_HEALTH_URL,
            timeout=0.25,
        ) as response:
            if response.status != 200:
                return False

            data = json.load(response)

        return data.get("status") == "ok"

    except (
        OSError,
        ValueError,
        urllib.error.URLError,
    ):
        return False


STREAMER_AUDIO_URL = "http://127.0.0.1:8766/stream.mp3"


@app.route("/stream/live.mp3", methods=["GET"])
def live_stream():
    try:
        upstream = urllib.request.urlopen(
            STREAMER_AUDIO_URL,
        )
    except (OSError, urllib.error.URLError):
        return Response(
            "Live stream unavailable\n",
            status=503,
            mimetype="text/plain",
        )

    def generate():
        try:
            while True:
                chunk = upstream.read(4096)

                if not chunk:
                    break

                yield chunk
        finally:
            upstream.close()

    return Response(
        generate(),
        mimetype="audio/mpeg",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate",
            "X-Accel-Buffering": "no",
        },
    )


@app.route("/status", methods=["GET"])
def status_page():
    model = load_node_model()

    system_info = get_system_info()

    enabled_ports = [
        str(port)
        for port in model.get("ports", {}).get("enabled", [])
    ]

    if not enabled_ports:
        enabled_ports = ["1"]
    streamer_available = (
        len(enabled_ports) == 1
        and streamer_is_available()
    )

    selected_port = request.args.get("port", enabled_ports[0])

    if selected_port not in enabled_ports:
        selected_port = enabled_ports[0]

    status = get_runtime_status(
        model,
        selected_port=selected_port,
    )

    monitor_tgs = (
        model.get("reflector", {})
        .get("operational", {})
        .get("monitor_tgs", [])
    )

    activity = get_reflector_activity()

    environment = model.get(
        "environment",
        {}
    ).get(
        "region",
        "british_isles"
    )

    talkgroups = load_talkgroups(environment)

    selected_node = model.get("nodes", {}).get(str(selected_port), {})

    port_modules = []

    if selected_node:
        selected_node_modules = selected_node.get("modules", {})

        if selected_node_modules.get("echolink"):
            port_modules.append("EchoLink")

        if selected_node_modules.get("metar"):
            port_modules.append("MetarInfo")

    else:
        enabled_modules = model.get("modules", {}).get("enabled", [])

        module_display_names = {
            "ModuleHelp": "Help",
            "ModuleParrot": "Parrot",
            "ModuleEchoLink": "EchoLink",
            "ModuleMetarInfo": "MetarInfo",
        }

        port_modules = [
            module_display_names.get(module, module.replace("Module", ""))
            for module in enabled_modules
        ]

    primary_port_id = get_primary_port_id(model)
    primary_callsign = get_primary_callsign(model)

    try:
        topology_memberships = get_topology_memberships(
            model
        )
    except ValueError:
        topology_memberships = {}

    selected_topology_memberships = (
        topology_memberships.get(
            str(selected_port),
            [],
        )
    )

    return render_template(
        "status.html",
        model=model,
        status=status,
        activity=activity,
        port_modules=port_modules,
        talkgroups=talkgroups,
        monitor_tgs=monitor_tgs,
        active_talkgroup=status.get("active_talkgroup"),
        system_info=system_info,
        enabled_ports=enabled_ports,
        selected_port=selected_port,
        primary_port_id=primary_port_id,
        primary_callsign=primary_callsign,
        selected_topology_memberships=(
            selected_topology_memberships
        ),
        port_count=len(enabled_ports),
        streamer_available=streamer_available,
        version_info=get_version_info(),
    )


@app.route("/sound-levels", methods=["GET", "POST"])
def sound_levels_page():
    result = None
    error = None

    if request.method == "POST":
        action = request.form.get("action", "").strip()

        try:
            if action == "baseline":
                card_index = int(request.form.get("card_index", "").strip())
                result = apply_safe_baseline(card_index)

            elif action == "set_slider":
                card_index = int(request.form.get("card_index", "").strip())
                numid = int(request.form.get("numid", "").strip())
                raw_value = int(request.form.get("raw_value", "").strip())

                result = set_slider_control(card_index, numid, raw_value)

            else:
                error = "Unknown sound-level action."

        except ValueError as exc:
            error = str(exc)

        except Exception as exc:
            error = f"Failed to update sound levels: {exc}"

    cards = discover_sound_cards()

    return render_template(
        "sound_levels.html",
        cards=cards,
        result=result,
        error=error,
    )


@app.route("/sound-calibration", methods=["GET", "POST"])
def sound_calibration_page():
    error = None
    result = None
    config_file = DEFAULT_SVXLINK_CONFIG
    devcal_values = {
        "mode": "txcal",
        "section": "",
        "modfqs": "1000",
        "caldev": "2405",
        "maxdev": "5000",
        "headroom": "6",
        "audiodev": "",
        "flat": False,
        "wide": False,
    }
    if request.method == "POST":
        action = request.form.get("action", "").strip()
        devcal_values["mode"] = request.form.get("mode", devcal_values["mode"]).strip()
        devcal_values["section"] = request.form.get("section", devcal_values["section"]).strip()
        devcal_values["modfqs"] = request.form.get("modfqs", devcal_values["modfqs"]).strip()
        devcal_values["caldev"] = request.form.get("caldev", devcal_values["caldev"]).strip()
        devcal_values["maxdev"] = request.form.get("maxdev", devcal_values["maxdev"]).strip()
        devcal_values["headroom"] = request.form.get("headroom", devcal_values["headroom"]).strip()
        devcal_values["audiodev"] = request.form.get("audiodev", devcal_values["audiodev"]).strip()
        devcal_values["flat"] = request.form.get("flat") == "on"
        devcal_values["wide"] = request.form.get("wide") == "on"
        try:
            if action == "stop_svxlink":
                result = stop_svxlink_for_calibration()

            elif action == "restart_svxlink":
                result = restart_svxlink_after_calibration()

            elif action == "start_devcal":
                config_file = request.form.get(
                    "config_file",
                    DEFAULT_SVXLINK_CONFIG
                ).strip()

                section = request.form.get("section", "").strip()
                mode = request.form.get("mode", "").strip()
                modfqs = request.form.get("modfqs", "1000.0").strip()
                caldev = request.form.get("caldev", "2404.8").strip()
                maxdev = request.form.get("maxdev", "5000").strip()
                headroom = request.form.get("headroom", "6").strip()
                audiodev = request.form.get("audiodev", "").strip()
                flat = request.form.get("flat") == "on"
                wide = request.form.get("wide") == "on"

                result = start_devcal_session(
                    config_file=config_file,
                    section=devcal_values["section"],
                    mode=devcal_values["mode"],
                    modfqs=devcal_values["modfqs"],
                    caldev=devcal_values["caldev"],
                    maxdev=devcal_values["maxdev"],
                    headroom=devcal_values["headroom"],
                    audiodev=devcal_values["audiodev"],
                    flat=devcal_values["flat"],
                    wide=devcal_values["wide"],
                )

            elif action == "toggle_devcal_tx":
                result = toggle_devcal_tx()

            elif action == "stop_devcal":
                result = stop_devcal_session()

            else:
                error = "Unknown calibration action."

        except Exception as exc:
            error = f"Calibration service action failed: {exc}"

    try:
        audio_sections = discover_audio_sections(config_file)
    except Exception as exc:
        audio_sections = {
            "config_file": config_file,
            "rx_sections": [],
            "tx_sections": [],
        }

        if not error:
            error = f"Could not read SvxLink audio sections: {exc}"

    svxlink_state = get_svxlink_service_state()

    return render_template(
        "sound_calibration.html",
        audio_sections=audio_sections,
        svxlink_state=svxlink_state,
        error=error,
        result=result,
        devcal_running=devcal_is_running(),
        devcal_mode=get_devcal_mode(),
        devcal_tx_state=get_devcal_tx_state(),
        devcal_output=get_devcal_output(),
        devcal_values=devcal_values,
    )


@app.route("/authorise", methods=["GET", "POST"])
def authorise_page():
    error = None
    next_page = request.args.get("next", "")

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        next_page = request.form.get("next", "").strip()

        auth = load_node_model().get(
            "dashboard_auth",
            {}
        )

        stored_user = auth.get("username", "")
        stored_hash = auth.get("password_hash", "")

        if (
            username == stored_user
            and stored_hash
            and check_password_hash(stored_hash, password)
        ):
            session.clear()
            session.permanent = True
            session["authorised"] = True

            if next_page and next_page.startswith("/") and not next_page.startswith("//"):
                return redirect(next_page)

            return redirect(url_for("status_page"))

        error = "Incorrect username or password."

    return render_template(
        "authorise.html",
        error=error,
        next_page=next_page,
    )


@app.route("/api/status", methods=["GET"])
def api_status_page():
    model = load_node_model()

    enabled_ports = [
        str(port)
        for port in model.get("ports", {}).get("enabled", [])
    ]

    if not enabled_ports:
        enabled_ports = ["1"]

    selected_port = request.args.get(
        "port",
        enabled_ports[0]
    )

    if selected_port not in enabled_ports:
        selected_port = enabled_ports[0]

    status = get_runtime_status(
        model,
        selected_port=selected_port,
    )

    activity = get_reflector_activity()
    system_info = get_system_info()

    return jsonify({
        "status": status,
        "activity": activity,
        "system_info": system_info,
        "enabled_ports": enabled_ports,
        "selected_port": selected_port,
        "port_count": len(enabled_ports),
    })


@app.route("/talkgroups", methods=["GET", "POST"])
def talkgroups_page():
    saved = request.args.get("saved")
    if not session.get("authorised"):
        return redirect(url_for("authorise_page", next=request.path))    
    model = load_node_model()
        
    environment = model.get(
        "environment",
        {}
    ).get(
        "region",
        "british_isles"
    )

    talkgroups = load_talkgroups(environment)
    error = None
    if request.method == "POST":

        updated = []
        submitted = []

        allowed_colours = {
            "tg-yellow",
            "tg-green",
            "tg-blue",
            "tg-red",
            "tg-orange",
            "tg-purple",
            "tg-gold",
        }

        for index in range(len(talkgroups)):
            tg_id = request.form.get(
                f"id_{index}",
                "",
            ).strip()

            label = request.form.get(
                f"label_{index}",
                "",
            ).strip()

            colour = request.form.get(
                f"colour_{index}",
                "tg-yellow",
            ).strip()

            command = (
                f"91{tg_id}#"
                if tg_id
                else ""
            )

            row = {
                "id": tg_id,
                "label": label,
                "colour": colour,
                "command": command,
            }

            submitted.append(row)

            if not tg_id and not label:
                continue

            if not tg_id or not label:
                if error is None:
                    error = (
                        f"Talkgroup row {index + 1} is "
                        "incomplete. Enter both a talkgroup "
                        "and label, or clear the row."
                    )
                continue

            if not tg_id.isdigit():
                if error is None:
                    error = (
                        f"Talkgroup row {index + 1} must use "
                        "digits only."
                    )
                continue

            if colour not in allowed_colours:
                if error is None:
                    error = (
                        f"Talkgroup row {index + 1} has an "
                        "invalid colour."
                    )
                continue

            updated.append(row)

        if error:
            talkgroups = submitted

        else:
            save_talkgroups(
                environment,
                updated,
            )

            return redirect(
                url_for(
                    "talkgroups_page",
                    saved="1",
                )
            )

    return render_template(
        "talkgroups.html",
        model=model,
        talkgroups=talkgroups,
        saved=saved,
        error=error,
    )


@app.route("/macros", methods=["GET", "POST"])
def macros_page():
    saved = request.args.get("saved")

    if not session.get("authorised"):
        return redirect(url_for("authorise_page", next=request.path))

    model = load_node_model()

    macros = model.get("macros", {})
    error = None

    enabled_module_sections = set(
        model.get("modules", {}).get("enabled", [])
    )
    available_macro_modules = [
        module_name
        for section_name, module_name in (
            ("ModuleEchoLink", "EchoLink"),
            ("ModuleMetarInfo", "MetarInfo"),
        )
        if section_name in enabled_module_sections
    ]

    if len(macros) > MACRO_LIMIT:
        error = (
            f"This configuration contains more than {MACRO_LIMIT} macros. "
            "Reduce the list before editing it in the dashboard."
        )

    if request.method == "POST" and len(macros) <= MACRO_LIMIT:
        updated = {}
        seen = set()

        for index in range(MACRO_LIMIT):
            remove = request.form.get(f"remove_{index}") == "yes"

            if remove:
                continue

            number = request.form.get(f"number_{index}", "").strip()
            macro_type = request.form.get(
                f"type_{index}",
                "custom",
            ).strip()

            talkgroup = request.form.get(
                f"talkgroup_{index}",
                "",
            ).strip()

            module = request.form.get(
                f"module_{index}",
                "",
            ).strip()

            module_command = request.form.get(
                f"module_command_{index}",
                "",
            ).strip()

            custom_command = request.form.get(
                f"command_{index}",
                "",
            ).strip()

            row_has_content = any([
                number,
                talkgroup,
                module,
                module_command,
                custom_command,
            ])

            if not row_has_content:
                continue

            if not number:
                error = "Each configured macro requires a macro number."
                break

            if number in seen:
                error = f"Macro {number} is defined more than once."
                break

            try:
                command = build_macro_command(
                    macro_type,
                    talkgroup=talkgroup,
                    module=module,
                    module_command=module_command,
                    custom_command=custom_command,
                )
            except ValueError as exc:
                error = f"Macro {number}: {exc}"
                break

            seen.add(number)
            updated[number] = command

        if error is None:
            model["macros"] = updated
            save_node_model(model)

            result = build_svxlink_configuration(
                model,
                restart=True,
            )

            if not result.get("success"):
                error = "Macros saved, but SvxLink rebuild/restart failed."
            else:
                return redirect(url_for("macros_page", saved="1"))

        macros = updated

    macro_rows = []

    for number, command in macros.items():
        macro = classify_macro_command(command)

        macro_rows.append({
            "number": number,
            "command": (
                command
                if macro.get("type", "custom") == "custom"
                else ""
            ),
            "type": macro.get("type", "custom"),
            "talkgroup": macro.get("talkgroup", ""),
            "module": macro.get("module", ""),
            "module_command": macro.get("module_command", ""),
        })

    while len(macro_rows) < MACRO_LIMIT:
        macro_rows.append({
            "number": "",
            "command": "",
            "type": "custom",
            "talkgroup": "",
            "module": "",
            "module_command": "",
        })

    return render_template(
        "macros.html",
        model=model,
        macro_rows=macro_rows,
        macro_limit=MACRO_LIMIT,
        available_macro_modules=available_macro_modules,
        saved=saved,
        error=error,
    )


def normalise_monitor_talkgroup(value):
    """
    Validate and normalize one Monitoring TalkGroup entry.

    A valid entry is a positive integer followed by zero, one,
    or two priority plus signs.
    """

    value = str(value or "").strip()

    if not value:
        return ""

    priority_length = (
        len(value)
        - len(value.rstrip("+"))
    )

    if priority_length > 2:
        raise ValueError(
            "Monitoring TalkGroup priority may use "
            "only + or ++."
        )

    talkgroup_number = value[
        :len(value) - priority_length
        if priority_length
        else len(value)
    ]

    if (
        not talkgroup_number.isdigit()
        or int(talkgroup_number) <= 0
    ):
        raise ValueError(
            "A Monitoring TalkGroup must be a "
            "positive number, optionally followed "
            "by + or ++."
        )

    priority = "+" * priority_length

    return (
        str(int(talkgroup_number))
        + priority
    )


@app.route("/monitor-tgs", methods=["GET", "POST"])
def monitor_tgs_page():
    saved = request.args.get("saved")

    if not session.get("authorised"):
        return redirect(
            url_for(
                "authorise_page",
                next=request.path,
            )
        )

    model = load_node_model()
    reflector = model.setdefault(
        "reflector",
        {},
    )
    operational = reflector.setdefault(
        "operational",
        {},
    )

    operational.setdefault("default_tg", 0)
    operational.setdefault("monitor_tgs", [])
    operational.setdefault(
        "tg_select_timeout",
        60,
    )

    existing = reflector.get(
        "monitor_tg_defs",
        [],
    )
    selected = operational.get(
        "monitor_tgs",
        [],
    )

    error = None
    monitor_rows = []

    if request.method == "POST":
        updated_defs = []
        updated_selected = []
        submitted_rows = []
        seen_talkgroups = set()
        errors = []

        default_tg_text = str(
            request.form.get(
                "default_tg",
                operational.get(
                    "default_tg",
                    0,
                ),
            )
        ).strip()

        timeout_text = str(
            request.form.get(
                "tg_select_timeout",
                operational.get(
                    "tg_select_timeout",
                    60,
                ),
            )
        ).strip()

        if (
            not default_tg_text.isdigit()
            or int(default_tg_text) < 0
        ):
            errors.append(
                "Default TalkGroup must be 0 or "
                "a positive number."
            )
            default_tg = operational.get(
                "default_tg",
                0,
            )
        else:
            default_tg = int(default_tg_text)

        if (
            not timeout_text.isdigit()
            or int(timeout_text) <= 0
        ):
            errors.append(
                "TalkGroup selection timeout must "
                "be a positive number of seconds."
            )
            tg_select_timeout = operational.get(
                "tg_select_timeout",
                60,
            )
        else:
            tg_select_timeout = int(
                timeout_text
            )

        for index in range(6):
            raw_tg_id = request.form.get(
                f"id_{index}",
                "",
            ).strip()

            label = request.form.get(
                f"label_{index}",
                "",
            ).strip()

            enabled = (
                request.form.get(
                    f"enabled_{index}"
                )
                == "yes"
            )

            try:
                tg_id = (
                    normalise_monitor_talkgroup(
                        raw_tg_id
                    )
                )
            except ValueError as exc:
                tg_id = raw_tg_id
                errors.append(
                    f"Row {index + 1}: {exc}"
                )

            submitted_rows.append({
                "id": tg_id,
                "label": label,
                "enabled": enabled,
            })

            if not tg_id:
                if enabled:
                    errors.append(
                        f"Row {index + 1}: select "
                        "requires a TalkGroup number."
                    )

                if label:
                    updated_defs.append({
                        "id": "",
                        "label": label,
                    })

                continue

            base_talkgroup = tg_id.rstrip("+")

            if base_talkgroup in seen_talkgroups:
                errors.append(
                    f"TalkGroup {base_talkgroup} "
                    "is entered more than once."
                )
            else:
                seen_talkgroups.add(
                    base_talkgroup
                )

            updated_defs.append({
                "id": tg_id,
                "label": label,
            })

            if enabled:
                updated_selected.append(tg_id)

        if len(updated_selected) > 6:
            errors.append(
                "Please select no more than six "
                "Monitoring TalkGroups."
            )

        if errors:
            error = " ".join(errors)
            monitor_rows = submitted_rows

        else:
            reflector["monitor_tg_defs"] = (
                updated_defs
            )

            operational["default_tg"] = (
                default_tg
            )
            operational["monitor_tgs"] = (
                updated_selected
            )
            operational[
                "tg_select_timeout"
            ] = tg_select_timeout

            reflector["operational"] = (
                operational
            )
            model["reflector"] = reflector

            save_node_model(model)

            result = build_svxlink_configuration(
                model,
                restart=True,
            )

            if not result.get("success"):
                error = (
                    "Monitoring TalkGroups saved, "
                    "but the SvxLink rebuild or "
                    "restart failed."
                )
                existing = updated_defs
                selected = updated_selected
            else:
                return redirect(
                    url_for(
                        "monitor_tgs_page",
                        saved="1",
                    )
                )

    if not monitor_rows:
        for index in range(6):
            row = (
                existing[index]
                if index < len(existing)
                else {}
            )

            tg_id = str(
                row.get("id") or ""
            ).strip()

            label = str(
                row.get("label") or ""
            ).strip()

            monitor_rows.append({
                "id": tg_id,
                "label": label,
                "enabled": tg_id in selected,
            })

    return render_template(
        "monitor_tgs.html",
        model=model,
        operational=operational,
        monitor_rows=monitor_rows,
        saved=saved,
        error=error,
    )


@app.route("/edit/echolink", methods=["GET", "POST"])
def echolink_edit_page():
    saved = request.args.get("saved")
    if not session.get("authorised"):
        return redirect(url_for("authorise_page", next=request.path))

    model = load_node_model()

    if "echolink" not in model:
        model["echolink"] = {}

    echolink = model["echolink"]

    error = None

    if request.method == "POST":

        enabled = (
            request.form.get("enabled") == "yes"
        )

        callsign = request.form.get(
            "callsign",
            "",
        ).strip().upper()

        password = request.form.get(
            "password",
            "",
        ).strip()

        sysopname = request.form.get(
            "sysopname",
            "",
        ).strip()

        location_text = request.form.get(
            "location",
            "",
        ).strip()

        if location_text.lower().startswith("[svx]"):
            location_text = location_text[5:].lstrip()

        location = (
            f"[Svx] {location_text}"
            if location_text
            else ""
        )

        submitted_echolink = {
            "enabled": enabled,
            "callsign": callsign,
            "password": password,
            "sysopname": sysopname,
            "location": location,
        }

        if enabled:
            if not callsign.endswith(("-L", "-R")):
                error = (
                    "EchoLink callsign must end in -L or -R."
                )
            elif not password:
                error = "EchoLink password is required."
            elif not sysopname:
                error = "EchoLink sysop name is required."
            elif not location_text:
                error = "EchoLink location is required."
            elif len(location_text) > 12:
                error = (
                    "EchoLink location must be 12 characters "
                    "or fewer after [Svx]."
                )

        if error:
            echolink = submitted_echolink
        else:
            model["echolink"] = submitted_echolink
            echolink = submitted_echolink

            modules = model.setdefault("modules", {})
            module_names = [
                name
                for name in modules.get("enabled", [])
                if name != "ModuleEchoLink"
            ]

            for required in ("ModuleHelp", "ModuleParrot"):
                if required not in module_names:
                    module_names.append(required)

            if enabled:
                module_names.append("ModuleEchoLink")

            modules["enabled"] = module_names

            save_node_model(model)

            result = build_svxlink_configuration(
                model,
                restart=True,
            )

            if not result.get("success"):
                error = (
                    "EchoLink settings were saved, but the "
                    "SvxLink rebuild or restart failed."
                )

            else:
                return redirect(
                    url_for(
                        "echolink_edit_page",
                        saved="1",
                    )
                )

    return render_template(
                "echolink_edit.html",
                echolink=echolink,
                error=error,
                saved=saved
    )


@app.route("/edit/metar", methods=["GET", "POST"])
def metar_edit_page():
    saved = request.args.get("saved")
    if not session.get("authorised"):
        return redirect(url_for("authorise_page", next=request.path))

    model = load_node_model()

    if "metar" not in model:
        model["metar"] = {}

    metar = model["metar"]

    error = None

    if request.method == "POST":

        enabled = (
            request.form.get("enabled") == "yes"
        )

        startdefault = request.form.get(
            "startdefault",
            "",
        ).strip().upper()

        airports = [
            value.strip().upper()
            for value in request.form.get(
                "airports",
                "",
            ).split(",")
            if value.strip()
        ]

        submitted_metar = dict(metar)
        submitted_metar.update({
            "enabled": enabled,
            "startdefault": startdefault,
            "airports": airports,
        })

        if enabled:
            if not startdefault:
                error = "Default airport ICAO is required."

            elif not is_valid_icao_format(startdefault):
                error = (
                    "Default airport ICAO must contain exactly "
                    "four letters."
                )

            elif len(airports) > 6:
                error = (
                    "Please enter no more than 6 additional "
                    "airports."
                )

            else:
                invalid_airports = [
                    airport
                    for airport in airports
                    if not is_valid_icao_format(airport)
                ]

                if invalid_airports:
                    error = (
                        "Additional airport ICAO codes must each "
                        "contain exactly four letters."
                    )

            if not error:
                try:
                    unavailable_airports = (
                        find_unavailable_metar_airports(
                            [startdefault] + airports
                        )
                    )

                except MetarVerificationUnavailable:
                    error = (
                        "METAR airport verification is temporarily "
                        "unavailable. No settings were changed."
                    )

                else:
                    if unavailable_airports:
                        error = (
                            "No METAR weather source is available "
                            "for: "
                            + ", ".join(unavailable_airports)
                            + "."
                        )

        if error:
            metar = submitted_metar

        else:
            model["metar"] = submitted_metar
            metar = submitted_metar

            if "modules" not in model:
                model["modules"] = {
                    "enabled": [],
                }

            if "enabled" not in model["modules"]:
                model["modules"]["enabled"] = []

            if enabled:
                if (
                    "ModuleMetarInfo"
                    not in model["modules"]["enabled"]
                ):
                    model["modules"]["enabled"].append(
                        "ModuleMetarInfo"
                    )

            elif (
                "ModuleMetarInfo"
                in model["modules"]["enabled"]
            ):
                model["modules"]["enabled"].remove(
                    "ModuleMetarInfo"
                )

            save_node_model(model)

            result = build_svxlink_configuration(
                model,
                restart=True,
            )

            if (
                result["validation_errors"]
                or result["platform_errors"]
                or result["deployment_errors"]
            ):
                error = "; ".join(
                    result["validation_errors"]
                    + result["platform_errors"]
                    + result["deployment_errors"]
                )

                return render_template(
                    "metar_edit.html",
                    metar=metar,
                    error=error,
                    saved=False,
                )

            return redirect(
                url_for(
                    "metar_edit_page",
                    saved="1",
                )
        )

    return render_template(
        "metar_edit.html",
        metar=metar,
        error=error,
        saved=saved
    )


@app.route("/log", methods=["GET"])
def log_page():

    if not session.get("authorised"):
        return redirect(url_for("authorise_page", next=request.path))

    log_file = get_svxlink_log_path()

    log_lines = []

    try:
        if log_file.exists():

            lines = log_file.read_text(
                encoding="utf-8",
                errors="ignore",
            ).splitlines()

            log_lines = lines[-250:]

    except Exception as exc:

        log_lines = [
            f"Failed to read log: {exc}"
        ]

    return render_template(
        "log.html",
        log_lines=log_lines,
    )


@app.route("/log-data", methods=["GET"])
def log_data():

    if not session.get("authorised"):
        return ""

    log_file = get_svxlink_log_path()

    try:

        if log_file.exists():

            lines = log_file.read_text(
                encoding="utf-8",
                errors="ignore",
            ).splitlines()

            return "\n".join(lines[-250:])

    except Exception as exc:

        return f"Failed to read log: {exc}"

    return ""


@app.route("/maintenance")
def maintenance_page():

    if not session.get("authorised"):
        return redirect(url_for("authorise_page", next=request.path))

    return render_template(
        "maintenance.html"
    )


@app.route("/reconfigure", methods=["GET", "POST"])
def reconfigure_page():

    model = load_node_model()

    reconfigure_targets = []

    def add_target(category, target_id, label, route, description):

        if route not in app.view_functions:
            return

        reconfigure_targets.append({
            "category": category,
            "id": target_id,
            "label": label,
            "route": route,
            "description": description,
        })

    # Installation settings

    add_target(
        "Installation",
        "environment",
        "Region and regional settings",
        "environment_page",
        "Change the installation's regional defaults.",
    )

    add_target(
        "Installation",
        "timezone",
        "Local timezone",
        "timezone_page",
        "Change the installation's timezone.",
    )

    add_target(
        "Installation",
        "node",
        "Station identity",
        "node_page",
        "Change the repeater callsign.",
    )

    add_target(
        "Installation",
        "operating_modes",
        "Operating modes",
        "operating_modes_page",
        "Select the operating modes supported by the repeater.",
    )

    # MMDVM modem settings

    add_target(
        "MMDVM Modem",
        "modem",
        "Modem board",
        "modem_page",
        "Change the selected MMDVM modem profile.",
    )

    add_target(
        "MMDVM Modem",
        "modem_serial",
        "Modem serial connection",
        "modem_serial_page",
        "Change the serial device and communication speed.",
    )

    add_target(
        "MMDVM Modem",
        "modem_radio",
        "Radio parameters",
        "modem_radio_page",
        "Change frequencies, polarity, timing and modem levels.",
    )

    # FM and SvxLink configuration

    if model.get("mmdvm", {}).get("fm", {}).get("enabled"):

        add_target(
            "FM / SvxLink",
            "mmdvm_fm",
            "FM radio parameters",
            "mmdvm_fm_page",
            "Change FM access, CTCSS and audio parameters.",
        )

        add_target(
            "FM / SvxLink",
            "svxbridge",
            "SVXBridge connection",
            "svxbridge_page",
            "Change UDP connections, audio gains and PTY signalling.",
        )

        add_target(
            "FM / SvxLink",
            "ident",
            "Repeater identification",
            "ident_page",
            "Change FM identification and announcements.",
        )

        add_target(
            "FM / SvxLink",
            "cw",
            "CW settings",
            "cw_page",
            "Change CW pitch, speed and level.",
        )

        add_target(
            "FM / SvxLink",
            "tones",
            "Courtesy and repeater tones",
            "courtesy_page",
            "Change courtesy, idle and closedown tones.",
        )

        add_target(
            "FM / SvxLink",
            "repeater",
            "Repeater behaviour",
            "repeater_page",
            "Change repeater timing and overlong speech warnings.",
        )

        add_target(
            "FM / SvxLink",
            "online_control",
            "DTMF online/offline control",
            "online_control_page",
            "Change the private FM repeater control command.",
        )

        add_target(
            "FM / SvxLink",
            "modules",
            "EchoLink and METAR",
            "modules_page",
            "Configure optional SvxLink modules.",
        )

        add_target(
            "FM / SvxLink",
            "reflector",
            "SvxLink reflector connection",
            "reflector_page",
            "Change reflector protocol, server and authentication.",
        )

    # Digital mode configuration targets will be added
    # through operating_mode_service as each mode is completed.

    # Station publication

    add_target(
        "Station Publication",
        "node_info",
        "Published station information",
        "node_info_edit_page",
        "Change station details, location and publication settings.",
    )

    # Configuration management

    add_target(
        "Configuration Management",
        "review",
        "Review configuration",
        "review_page",
        "Review the current saved configuration.",
    )

    add_target(
        "Configuration Management",
        "build",
        "Apply saved settings",
        "build_page",
        "Build and apply the saved repeater configuration.",
    )

    add_target(
        "Configuration Management",
        "full_reset",
        "Reset and start setup again",
        "reconfigure_reset_page",
        "Archive the configuration and restart the setup wizard.",
    )

    error = None

    if request.method == "POST":

        target_id = request.form.get("target", "").strip()

        for target in reconfigure_targets:

            if target["id"] == target_id:

                route_args = dict(
                    target.get("route_args", {})
                )

                if target_id not in (
                    "review",
                    "build",
                    "full_reset",
                ):
                    route_args["reconfigure"] = "1"

                return redirect(
                    url_for(
                        target["route"],
                        **route_args,
                    )
                )

        error = "Please select a valid reconfiguration option."

    return render_template(
        "reconfigure.html",
        reconfigure_targets=reconfigure_targets,
        error=error,
        version_info=get_version_info(),
    )


@app.route("/maintenance/restart", methods=["POST"])
def restart_services_page():

    if not session.get("authorised"):
        return redirect(url_for("authorise_page", next=request.path))

    restart_services()

    return render_template(
        "message.html",
        title="Restart Requested",
        message="SvxLink services are restarting."
    )


@app.route("/maintenance/reboot", methods=["POST"])
def reboot_device_page():

    if not session.get("authorised"):
        return redirect(url_for("authorise_page", next=request.path))

    reboot_device()

    return render_template(
        "message.html",
        title="Reboot Requested",
        message="The device is rebooting."
    )


@app.route("/maintenance/shutdown", methods=["POST"])
def shutdown_device_page():

    if not session.get("authorised"):
        return redirect(url_for("authorise_page", next=request.path))

    shutdown_device()

    return render_template(
        "message.html",
        title="Shutdown Requested",
        message="The device is shutting down."
    )


@app.route("/logout", methods=["GET"])
def logout_page():
    session.pop("authorised", None)
    return redirect(url_for("status_page"))


@app.route("/dtmf", methods=["POST"])
def dtmf_page():
    command = request.form.get("command", "").strip()
    selected_port = str(
        request.values.get("selected_port") or ""
    ).strip()

    model = load_node_model()

    enabled_ports = [
        str(port)
        for port in model.get("ports", {}).get("enabled", [])
    ]

    if selected_port not in enabled_ports:
        selected_port = (
            enabled_ports[0]
            if enabled_ports
            else ""
        )

    try:
        send_dtmf(
            command,
            selected_port=selected_port,
        )

    except Exception as exc:
        print(f"DTMF send failed: {exc}")

    route_arguments = {}

    if selected_port:
        route_arguments["port"] = selected_port

    return redirect(
        url_for(
            "status_page",
            **route_arguments,
        )
    )
    

if __name__ == "__main__":
    ensure_dirs()

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False,
    )
