#!/usr/bin/env python3

import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from models.node_model import new_node_model
from services import node_info_service
from services.svxlink_service import write_text_file


class DeploymentPermissionTests(unittest.TestCase):

    def test_generated_text_file_uses_managed_mode(self):

        with tempfile.TemporaryDirectory() as directory:
            target = (
                Path(directory)
                / "svxlink.d"
                / "ModuleEchoLink.conf"
            )

            write_text_file(
                target,
                "NAME=EchoLink\n",
            )

            mode = target.stat().st_mode & 0o777

        self.assertEqual(mode, 0o664)

    def test_node_info_json_uses_managed_mode(self):

        model = new_node_model()

        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "node_info.json"

            with patch.object(
                node_info_service,
                "NODE_INFO_FILE",
                target,
            ):
                written = (
                    node_info_service.write_node_info_json(
                        model
                    )
                )

            mode = target.stat().st_mode & 0o777

        self.assertEqual(written, target)
        self.assertEqual(mode, 0o664)

    def test_installer_enables_svxlink_for_boot(self):
        installer_text = Path(
            "install/install-dashboard.sh"
        ).read_text(encoding="utf-8")

        self.assertIn(
            "\nsystemctl enable svxlink.service\n",
            installer_text,
        )
        self.assertNotIn(
            "\nsystemctl enable --now svxlink.service\n",
            installer_text,
        )


    def test_installer_prepares_permissions_before_dashboard_start(self):
        installer_text = Path(
            "install/install-dashboard.sh"
        ).read_text(encoding="utf-8")

        preparation_command = (
            '"$INSTALL_DIR/install/fix-permissions.sh"\n'
        )
        dashboard_restart = (
            'if ! systemctl restart "$SERVICE_NAME"; then'
        )

        self.assertIn(
            preparation_command,
            installer_text,
        )
        self.assertIn(
            dashboard_restart,
            installer_text,
        )
        self.assertLess(
            installer_text.index(preparation_command),
            installer_text.index(dashboard_restart),
        )
        self.assertNotIn(
            '"$SERVICE_ACCOUNT_HELPER_DEST" no-gpio',
            installer_text,
        )

    def test_installer_replaces_recognised_dashboard_safely(self):
        installer_text = Path(
            "install/install-dashboard.sh"
        ).read_text(encoding="utf-8")

        required_fragments = (
            'REPO_URL="https://github.com/f5vmr/SvxLink-Dash-MMDVM.git"',
            'INSTALL_DIR="/opt/svxlink-dash-mmdvm"',
            'BACKUP_ROOT="/var/backups/svxlink-dash-mmdvm"',
            'SERVICE_NAME="svxlink-dash-mmdvm.service"',
            '*"/f5vmr/SvxLink-Dash-MMDVM.git"',
            "Unrecognised existing dashboard installation",
            '--no-hardlinks',
            'cp -a "$INSTALL_DIR" "$BACKUP_DIR"',
            'mv "$INSTALL_DIR" "$PREVIOUS_DIR"',
            'mv "$STAGING_DIR" "$INSTALL_DIR"',
            'mv "$PREVIOUS_DIR" "$INSTALL_DIR"',
        )

        for fragment in required_fragments:
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, installer_text)

        self.assertNotIn(
            "\n    git pull\n",
            installer_text,
        )

    def test_installer_handles_obstructing_sudoers_path_safely(self):
        installer_text = Path(
            "install/install-dashboard.sh"
        ).read_text(encoding="utf-8")

        required_fragments = (
            'SUDOERS_FILE="/etc/sudoers.d/svxlink-dash-mmdvm"',
            'if [ -L "$SUDOERS_FILE" ]; then',
            'if [ -d "$SUDOERS_FILE" ]; then',
            'if ! rmdir "$SUDOERS_FILE"; then',
            "Its contents have been preserved for manual review.",
            'cat > "$SUDOERS_TMP" <<\'EOF\'',
            'chmod 0440 "$SUDOERS_TMP"',
            'visudo -c -f "$SUDOERS_TMP"',
        )

        for fragment in required_fragments:
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, installer_text)

        self.assertLess(
            installer_text.index(
                'visudo -c -f "$SUDOERS_TMP"'
            ),
            installer_text.index(
                '"$SUDOERS_TMP" \\\n    "$SUDOERS_FILE"'
            ),
        )

    def test_installer_optional_components_disabled_by_default(self):
        installer_text = Path(
            "install/install-dashboard.sh"
        ).read_text(encoding="utf-8")

        required_fragments = (
            "INSTALL_STREAMER=0",
            "INSTALL_NETWORK_FAILSAFE=0",
            "--with-streamer)",
            "--with-network-failsafe)",
            'if [ "$INSTALL_STREAMER" -eq 1 ]; then',
            'if [ "$INSTALL_NETWORK_FAILSAFE" -eq 1 ]; then',
        )

        for fragment in required_fragments:
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, installer_text)

    def test_installer_restricts_privileged_commands(self):
        installer_text = Path(
            "install/install-dashboard.sh"
        ).read_text(encoding="utf-8")

        sudoers_text = installer_text.split(
            'cat > "$SUDOERS_TMP" <<\'EOF\'',
            1,
        )[1].split("\nEOF", 1)[0]

        unrestricted_commands = (
            "/usr/bin/systemctl",
            "/usr/bin/systemd-run",
            "/usr/bin/sh",
            "/usr/bin/git",
            "/usr/bin/install",
            "/usr/bin/chown",
            "/usr/bin/chmod",
            "/usr/bin/mkdir",
            "/usr/bin/devcal",
            "/usr/bin/pkill",
        )

        for command in unrestricted_commands:
            with self.subTest(command=command):
                self.assertNotIn(
                    command + ",",
                    sudoers_text,
                )

        self.assertIn(
            "/usr/bin/systemctl restart svxlink.service",
            sudoers_text,
        )
        self.assertIn(
            "/usr/bin/systemctl restart svxlink-dash-mmdvm.service",
            sudoers_text,
        )

if __name__ == "__main__":
    unittest.main()
