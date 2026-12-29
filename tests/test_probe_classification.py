import json
import unittest
from unittest import mock

import logwatch

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:148.0) Gecko/20100101 Firefox/148.0"
# Public addresses: documentation ranges are "private" to ipaddress, so digest() would skip them as LAN.
SCANNER, VISITOR = "8.8.8.8", "1.1.1.1"


def line(client, path, ua=UA):
    return json.dumps({"timestamp": "2026-12-29T00:00:00+00:00", "level": "INFO", "method": "GET",
                       "path": path, "status_code": 200, "duration_ms": 1, "client": client,
                       "user_agent": ua})


class ProbeClassificationTests(unittest.TestCase):
    def digest(self, lines, verified=None):
        bots = mock.Mock()
        bots.lookup_ip.return_value = verified
        bots.lookup_ua.return_value = None
        bots.category.return_value = "search_crawler"
        with mock.patch.object(logwatch, "BOTS", bots), mock.patch.object(logwatch, "HOME_IPS", set()):
            return logwatch.digest(lines)

    def test_scanner_requests_all_count_as_bot(self):
        for ua in (UA, None):
            with self.subTest(ua=ua):
                # Clean requests before and after the probes must both move.
                lines = [line(SCANNER, "/", ua)] + [line(SCANNER, "/.env", ua)] * 3
                lines += [line(SCANNER, "/docs", ua), line(VISITOR, "/")]
                summary, metrics, _ = self.digest(lines)
                self.assertEqual((metrics["user_requests"], metrics["user_ips"]), (1, 1))
                self.assertEqual(metrics["bot_requests"], 5)
                self.assertEqual(summary["traffic_classes"]["unknown"], {"requests": 0, "ips": 0})
                self.assertEqual(summary["client_class"], {SCANNER: "bot", VISITOR: "user"})
                self.assertEqual(metrics["requests"], 6)

    def test_below_threshold_keeps_ordinary_requests_as_user(self):
        lines = [line(VISITOR, "/.env")] * 2 + [line(VISITOR, "/")]
        summary, metrics, _ = self.digest(lines)
        self.assertEqual((metrics["user_requests"], metrics["bot_requests"]), (1, 2))
        self.assertEqual(summary["client_class"][VISITOR], "user")

    def test_verified_crawler_keeps_its_class(self):
        summary, metrics, _ = self.digest([line(SCANNER, "/.env")] * 3, verified=("Googlebot", "search"))
        self.assertEqual((metrics["crawler_requests"], metrics["bot_requests"]), (3, 0))
        self.assertEqual(summary["client_class"][SCANNER], "search_crawler")


if __name__ == "__main__":
    unittest.main()
