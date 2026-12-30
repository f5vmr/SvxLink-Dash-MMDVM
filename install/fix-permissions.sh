#!/bin/bash
set -e

INSTALL_DIR="/opt/svxlink-dash-mmdvm"

echo "Fixing SvxLink-Dash-MMDVM permissions..."

mkdir -p "$INSTALL_DIR/config"
mkdir -p "$INSTALL_DIR/backups"
mkdir -p /etc/svxlink/svxlink.d
mkdir -p /usr/share/svxlink/events.d/local

chown -R svxlink:svxlink "$INSTALL_DIR"
chmod -R u+rwX,g+rwX,o+rX "$INSTALL_DIR"

chown -R svxlink:svxlink /etc/svxlink
chmod -R u+rwX,g+rwX,o+rX /etc/svxlink

chown -R svxlink:svxlink /usr/share/svxlink/events.d/local
chmod -R u+rwX,g+rwX,o+rX /usr/share/svxlink/events.d/local

# Permit dashboard-managed language pack installation
mkdir -p /usr/share/svxlink/sounds
chown root:svxlink /usr/share/svxlink/sounds
chmod 2775 /usr/share/svxlink/sounds

echo "Permissions fixed."
