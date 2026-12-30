#!/usr/bin/env python3

import unittest

from services.version_service import (
    get_dashboard_name,
    get_dashboard_title,
    get_dashboard_version,
    get_version_info,
)


class VersionServiceTests(unittest.TestCase):

    def test_dashboard_reports_mmdvm_version(self):
        self.assertEqual(
            get_dashboard_version(),
            "1.0-dev",
        )
        self.assertEqual(
            get_dashboard_name(),
            "SvxLink-Dash-MMDVM 1.0-dev",
        )
        self.assertEqual(
            get_dashboard_title(),
            "SvxLink-Dash-MMDVM 1.0-dev",
        )

        version_info = get_version_info()

        self.assertEqual(
            version_info["dashboard"],
            "1.0-dev",
        )
        self.assertEqual(
            version_info["dashboard_name"],
            "SvxLink-Dash-MMDVM 1.0-dev",
        )
        self.assertEqual(
            version_info["dashboard_title"],
            "SvxLink-Dash-MMDVM 1.0-dev",
        )


if __name__ == "__main__":
    unittest.main()
