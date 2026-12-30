#!/bin/bash
set -eu

REPO_URL="https://github.com/f5vmr/SvxLink-Dash-MMDVM.git"
STREAMER_REPO_URL="https://github.com/f5vmr/Svxlink-Streamer.git"

INSTALL_DIR="/opt/svxlink-dash-mmdvm"
BACKUP_ROOT="/var/backups/svxlink-dash-mmdvm"
DATA_DIR="/var/lib/svxlink-dash-mmdvm"
SERVICE_NAME="svxlink-dash-mmdvm.service"
INSTALL_STREAMER=0
INSTALL_NETWORK_FAILSAFE=0

for ARG in "$@"; do
    case "$ARG" in
        --with-streamer)
            INSTALL_STREAMER=1
            ;;
        --with-network-failsafe)
            INSTALL_NETWORK_FAILSAFE=1
            ;;
        *)
            echo "ERROR: Unknown installer option: $ARG" >&2
            exit 1
            ;;
    esac
done
SCRIPT_DIR="$(
    CDPATH= cd -- "$(dirname -- "$0")" &&
    pwd
)"
SOURCE_DIR="$(
    CDPATH= cd -- "$SCRIPT_DIR/.." &&
    pwd
)"

TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
STAGING_DIR="/opt/.svxlink-dash-mmdvm-${TIMESTAMP}-$$"
PREVIOUS_DIR=""
EXISTING_RELEASE=""
STREAMER_SOURCE_DIR=""

echo "Installing SvxLink-Dash-MMDVM..."

SOURCE_ORIGIN=""

cleanup_installer() {
    if [ -n "${STREAMER_SOURCE_DIR}" ] &&
       [ -d "${STREAMER_SOURCE_DIR}" ]; then
        rm -rf -- "${STREAMER_SOURCE_DIR}"
    fi
}

trap cleanup_installer EXIT

if [ -f "$SOURCE_DIR/.git/config" ]; then
    SOURCE_ORIGIN="$(
        git config \
            --file "$SOURCE_DIR/.git/config" \
            --get remote.origin.url \
            2>/dev/null ||
        true
    )"
fi

case "$SOURCE_ORIGIN" in
    *"/f5vmr/SvxLink-Dash-MMDVM.git"|\
    *"/f5vmr/SvxLink-Dash-MMDVM")
        ;;
    *)
        echo "ERROR: The installer source is not a recognised SvxLink-Dash-MMDVM checkout." >&2
        echo "Source: $SOURCE_DIR" >&2
        echo "Origin: ${SOURCE_ORIGIN:-not detected}" >&2
        exit 1
        ;;
esac

if [ -e "$INSTALL_DIR" ]; then
    if [ ! -d "$INSTALL_DIR" ]; then
        echo "ERROR: $INSTALL_DIR exists but is not a directory." >&2
        exit 1
    fi

    EXISTING_ORIGIN=""

    if [ -f "$INSTALL_DIR/.git/config" ]; then
        EXISTING_ORIGIN="$(
            git config \
                --file "$INSTALL_DIR/.git/config" \
                --get remote.origin.url \
                2>/dev/null ||
            true
        )"
    fi

    case "$EXISTING_ORIGIN" in
        *"/f5vmr/SvxLink-Dash-MMDVM.git"|\
        *"/f5vmr/SvxLink-Dash-MMDVM")
            EXISTING_RELEASE="MMDVM"
            ;;
        *)
            echo "ERROR: Unrecognised existing dashboard installation." >&2
            echo "Directory: $INSTALL_DIR" >&2
            echo "Origin: ${EXISTING_ORIGIN:-not detected}" >&2
            echo "No dashboard files have been replaced." >&2
            exit 1
            ;;
    esac
fi

apt update

apt install -y \
    git \
    python3 \
    python3-flask \
    python3-jinja2 \
    python3-werkzeug \
    sox

mkdir -p /opt

#-----------------------
# Optional Svxlink-Streamer
#-----------------------

if [ "$INSTALL_STREAMER" -eq 1 ]; then
    STREAMER_SOURCE_DIR="/opt/.svxlink-streamer-${TIMESTAMP}-$$"

    echo "Installing Svxlink-Streamer..."

    if ! git clone \
        --depth 1 \
        "$STREAMER_REPO_URL" \
        "$STREAMER_SOURCE_DIR"
    then
        echo "ERROR: Could not clone Svxlink-Streamer." >&2
        exit 1
    fi

    if [ ! -x "$STREAMER_SOURCE_DIR/scripts/install.sh" ]; then
        echo "ERROR: Svxlink-Streamer installer was not found." >&2
        exit 1
    fi

    if ! "$STREAMER_SOURCE_DIR/scripts/install.sh"; then
        echo "ERROR: Svxlink-Streamer installation failed." >&2
        exit 1
    fi

    rm -rf -- "$STREAMER_SOURCE_DIR"
    STREAMER_SOURCE_DIR=""

    echo "Svxlink-Streamer installed."
else
    echo "Skipping optional Svxlink-Streamer installation."
fi

#-----------------------
# Dashboard deployment
#-----------------------

echo "Preparing a clean SvxLink-Dash-MMDVM application tree..."

git clone \
    --no-hardlinks \
    "$SOURCE_DIR" \
    "$STAGING_DIR"

git -C "$STAGING_DIR" remote set-url origin "$REPO_URL"

if [ -n "$EXISTING_RELEASE" ]; then
    BACKUP_DIR="$BACKUP_ROOT/${TIMESTAMP}-$$"

    install -d \
        -o root \
        -g root \
        -m 0700 \
        "$BACKUP_ROOT"

    echo "Stopping the existing dashboard..."

    if systemctl is-active --quiet "$SERVICE_NAME"; then
        systemctl stop "$SERVICE_NAME"
        WAS_ACTIVE=1
    else
        WAS_ACTIVE=0
    fi

    echo "Backing up the existing dashboard:"
    echo "  $BACKUP_DIR"

    if ! cp -a "$INSTALL_DIR" "$BACKUP_DIR"; then
        echo "ERROR: Dashboard backup failed." >&2

        if [ "$WAS_ACTIVE" -eq 1 ]; then
            systemctl start "$SERVICE_NAME"
        fi

        exit 1
    fi

    echo "Preserving existing runtime configuration..."

    for CONFIG_FILE in \
        node_model.json \
        talkgroups.json \
        gpio_lines.json
    do
        if [ -f "$BACKUP_DIR/config/$CONFIG_FILE" ]; then
            if ! cp -a \
                "$BACKUP_DIR/config/$CONFIG_FILE" \
                "$STAGING_DIR/config/$CONFIG_FILE"
            then
                echo "ERROR: Could not preserve $CONFIG_FILE." >&2

                if [ "$WAS_ACTIVE" -eq 1 ]; then
                    systemctl start "$SERVICE_NAME"
                fi

                exit 1
            fi
        fi
    done

    for BACKUP_SUBDIR in config/backups backups
    do
        if [ -d "$BACKUP_DIR/$BACKUP_SUBDIR" ]; then
            if ! mkdir -p "$STAGING_DIR/$BACKUP_SUBDIR" ||
               ! cp -a \
                   "$BACKUP_DIR/$BACKUP_SUBDIR/." \
                   "$STAGING_DIR/$BACKUP_SUBDIR/"
            then
                echo "ERROR: Could not preserve $BACKUP_SUBDIR." >&2

                if [ "$WAS_ACTIVE" -eq 1 ]; then
                    systemctl start "$SERVICE_NAME"
                fi

                exit 1
            fi
        fi
    done

    PREVIOUS_DIR="${INSTALL_DIR}.previous-${TIMESTAMP}-$$"

    if ! mv "$INSTALL_DIR" "$PREVIOUS_DIR"; then
        echo "ERROR: Could not move the existing application." >&2

        if [ "$WAS_ACTIVE" -eq 1 ]; then
            systemctl start "$SERVICE_NAME"
        fi

        exit 1
    fi

    if ! mv "$STAGING_DIR" "$INSTALL_DIR"; then
        mv "$PREVIOUS_DIR" "$INSTALL_DIR"

        echo "ERROR: Could not activate the new application tree." >&2

        if [ "$WAS_ACTIVE" -eq 1 ]; then
            systemctl start "$SERVICE_NAME"
        fi

        exit 1
    fi
else
    echo "Deploying a fresh dashboard installation..."
    mv "$STAGING_DIR" "$INSTALL_DIR"
fi

chmod +x "$INSTALL_DIR/install/fix-permissions.sh"
"$INSTALL_DIR/install/fix-permissions.sh"

install \
    -o root \
    -g root \
    -m 0644 \
    "$INSTALL_DIR/install/$SERVICE_NAME" \
    "/etc/systemd/system/$SERVICE_NAME"

#-----------------------
# Dashboard runtime directories
#-----------------------

echo "Preparing SvxLink-Dash-MMDVM runtime directories..."

install -d -o svxlink -g svxlink -m 0775 \
    "$DATA_DIR" \
    "$DATA_DIR/sounds" \
    "$DATA_DIR/sounds/idents" \
    "$DATA_DIR/backups"
#-----------------------
# Configure sudo permissions
#----------------------

SUDOERS_FILE="/etc/sudoers.d/svxlink-dash-mmdvm"

if [ -L "$SUDOERS_FILE" ]; then
    echo "ERROR: Refusing to replace symbolic sudoers path:" >&2
    echo "       $SUDOERS_FILE" >&2
    exit 1
fi

if [ -d "$SUDOERS_FILE" ]; then
    echo "Removing an empty directory obstructing the sudoers file:"

    if ! rmdir "$SUDOERS_FILE"; then
        echo "ERROR: $SUDOERS_FILE is a non-empty directory." >&2
        echo "Its contents have been preserved for manual review." >&2
        exit 1
    fi
elif [ -e "$SUDOERS_FILE" ] && [ ! -f "$SUDOERS_FILE" ]; then
    echo "ERROR: The sudoers path is not a regular file:" >&2
    echo "       $SUDOERS_FILE" >&2
    exit 1
fi

SUDOERS_TMP="$(mktemp)"

cat > "$SUDOERS_TMP" <<'EOF'
# SvxLink-Dash-MMDVM controlled service permissions

svxlink ALL=(root) NOPASSWD: \
    /usr/bin/systemctl enable svxlink.service, \
    /usr/bin/systemctl restart svxlink.service, \
    /usr/bin/systemctl is-active svxlink.service, \
    /usr/bin/systemctl stop svxlink.service, \
    /usr/bin/systemctl start svxlink.service, \
    /usr/bin/systemctl restart svxlink-dash-mmdvm.service, \
    /usr/bin/systemctl is-active svxlink-dash-mmdvm.service, \
    /usr/bin/systemd-run --on-active=2 /usr/bin/systemctl restart svxlink.service svxlink-dash-mmdvm.service, \
    /usr/bin/systemd-run --on-active=8 --unit=svxlink-dash-mmdvm-reboot /usr/sbin/shutdown -r now, \
    /usr/sbin/shutdown -r now, \
    /usr/sbin/shutdown -h now, \
    /usr/bin/nmcli
EOF

chmod 0440 "$SUDOERS_TMP"

if ! visudo -c -f "$SUDOERS_TMP"; then
    rm -f "$SUDOERS_TMP"
    echo "ERROR: Invalid dashboard sudoers configuration." >&2
    exit 1
fi

install \
    -o root \
    -g root \
    -m 0440 \
    "$SUDOERS_TMP" \
    "$SUDOERS_FILE"

rm -f "$SUDOERS_TMP"

echo "Installed SvxLink-Dash-MMDVM sudoers permissions."


#-----------------------
# Optional network failsafe
#-----------------------

if [ "$INSTALL_NETWORK_FAILSAFE" -eq 1 ]; then

    echo "Installing optional network failsafe..."

    apt install -y network-manager

    install -d \
        -o root \
        -g root \
        -m 0755 \
        /usr/local/lib/svxlink-dash-mmdvm

    install \
        -o root \
        -g root \
        -m 0755 \
        "$INSTALL_DIR/services/network_failsafe.py" \
        /usr/local/lib/svxlink-dash-mmdvm/network_failsafe.py

    if ! nmcli connection show Hotspot >/dev/null 2>&1; then

        echo "Creating NetworkManager hotspot profile..."

        nmcli connection add \
            type wifi \
            ifname "*" \
            con-name Hotspot \
            autoconnect no \
            ssid svxlink \
            802-11-wireless.mode ap \
            802-11-wireless.band bg \
            ipv4.method shared \
            wifi-sec.key-mgmt wpa-psk \
            wifi-sec.psk "$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')"

        echo "Hotspot created with a generated password."
        echo "Retrieve the password using:"
        echo "  sudo nmcli --show-secrets connection show Hotspot"

    else
        echo "Preserving existing Hotspot configuration."
    fi

    cat > /etc/systemd/system/svxlink-dash-mmdvm-failsafe.service <<'EOF'
[Unit]
Description=SvxLink-Dash-MMDVM Network Failsafe
After=NetworkManager.service
Wants=NetworkManager.service

[Service]
Type=oneshot
User=root
ExecStart=/usr/bin/python3 /usr/local/lib/svxlink-dash-mmdvm/network_failsafe.py
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
EOF

    chmod 0644 /etc/systemd/system/svxlink-dash-mmdvm-failsafe.service
    chown root:root /etc/systemd/system/svxlink-dash-mmdvm-failsafe.service

    systemctl daemon-reload
    systemctl enable svxlink-dash-mmdvm-failsafe.service

else
    echo "Skipping optional network failsafe installation."
fi

cat > /etc/logrotate.d/svxlink <<'EOF'
/var/log/svxlink.log {
    daily
    rotate 7
    compress
    delaycompress
    missingok
    notifempty
    create 0664 svxlink svxlink
    sharedscripts
    postrotate
        /usr/bin/systemctl reload svxlink.service
    endscript
}
EOF

chmod 644 /etc/logrotate.d/svxlink
chown root:root /etc/logrotate.d/svxlink

#-----------------------
# Final service activation
#-----------------------

echo "Activating SvxLink-Dash-MMDVM services..."

systemctl daemon-reload
systemctl enable svxlink.service
systemctl enable "$SERVICE_NAME"

if ! systemctl restart "$SERVICE_NAME"; then
    echo "ERROR: Dashboard service failed to start." >&2

    if [ -n "$PREVIOUS_DIR" ] && [ -d "$PREVIOUS_DIR" ]; then
        echo "Previous application retained at:"
        echo "  $PREVIOUS_DIR"
    fi

    exit 1
fi

if ! systemctl is-active --quiet "$SERVICE_NAME"; then
    echo "ERROR: Dashboard service is not active." >&2
    exit 1
fi

if [ -n "$PREVIOUS_DIR" ] && [ -d "$PREVIOUS_DIR" ]; then
    rm -rf -- "$PREVIOUS_DIR"
fi

echo ""
echo "SvxLink-Dash-MMDVM installed."
echo "Open: http://<node-ip>:5000/"
