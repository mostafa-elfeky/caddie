from __future__ import annotations

import unittest

import runner


class BackendOtpOptionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.backend = runner.find_script("backend")

    def test_delivered_only_passes_resolved_false_spring_argument(self) -> None:
        env, _ = runner.resolve_options(
            self.backend, {"relevance": "on", "otp": "sent"}
        )

        self.assertEqual("false", env["OTP_EXPOSE_IN_RESPONSE"])
        self.assertIn(
            '--args="--auth.otp.expose-in-response=${OTP_EXPOSE_IN_RESPONSE:-false}"',
            self.backend["cmd"],
        )

    def test_test_login_passes_resolved_true_spring_argument(self) -> None:
        env, _ = runner.resolve_options(
            self.backend, {"relevance": "on", "otp": "exposed"}
        )

        self.assertEqual("true", env["OTP_EXPOSE_IN_RESPONSE"])


if __name__ == "__main__":
    unittest.main()
