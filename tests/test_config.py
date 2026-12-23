import unittest
from unittest.mock import patch

from routesift import config


class ConfigTests(unittest.TestCase):
    def test_controller_url_accepts_loopback_docker_and_private_lan(self):
        for url in (
            "ws://127.0.0.1:9090/connections",
            "ws://localhost:9090/connections",
            "ws://[::1]:9090/connections",
            "ws://192.168.1.20:9090/connections",
            "ws://10.0.0.5:9090/connections",
            "ws://172.16.10.2:9090/connections",
            "wss://[fd00::1]:9090/connections",
        ):
            with self.subTest(url=url):
                self.assertEqual(config.controller_url(url, bind_host=""), url)

        self.assertEqual(
            config.controller_url("ws://host.docker.internal:9090/connections", bind_host="0.0.0.0"),
            "ws://host.docker.internal:9090/connections",
        )
        self.assertEqual(config.controller_scope("ws://127.0.0.1:9090/connections"), "local")
        self.assertEqual(config.controller_scope("ws://192.168.1.20:9090/connections"), "lan")

    def test_controller_url_rejects_public_and_invalid_targets(self):
        for url in (
            "ws://8.8.8.8:9090/connections",
            "ws://example.com:9090/connections",
            "http://192.168.1.20:9090/connections",
            "ws://192.168.1.20:9090/other",
            "ws://user:pass@192.168.1.20:9090/connections",
            "ws://192.168.1.20:9090/connections?token=abc",
            "ws://169.254.1.1:9090/connections",
            "ws://host.docker.internal:9090/connections",
        ):
            with self.subTest(url=url), self.assertRaises(RuntimeError):
                config.controller_url(url, bind_host="")

    def test_lan_host_supports_explicit_and_auto(self):
        self.assertIsNone(config.lan_host("", ""))
        self.assertEqual(config.lan_host("192.168.1.10", "pw"), "192.168.1.10")
        with patch.object(config, "detect_lan_ip", return_value="10.0.0.8"):
            self.assertEqual(config.lan_host("auto", "pw"), "10.0.0.8")
        with patch.object(config, "detect_lan_ip", return_value=None):
            with self.assertRaises(RuntimeError):
                config.lan_host("auto", "pw")
        with self.assertRaises(RuntimeError):
            config.lan_host("8.8.8.8", "pw")
        with self.assertRaises(RuntimeError):
            config.lan_host("192.168.1.10", "")

    def test_allowed_hosts_parsing_and_validation(self):
        self.assertEqual(config.allowed_hosts(" Router.Local , routesift.lan, router.local "), ("router.local", "routesift.lan"))
        self.assertEqual(config.allowed_hosts(""), ())
        with self.assertRaises(RuntimeError):
            config.allowed_hosts("http://router.local")
        with self.assertRaises(RuntimeError):
            config.allowed_hosts("*evil")


if __name__ == "__main__":
    unittest.main()
