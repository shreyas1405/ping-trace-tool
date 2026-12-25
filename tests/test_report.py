"""Unit tests. Ping is mocked, so nothing is sent to the network."""
import contextlib
import csv
import io
import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import nettool
from pingtrace.html_report import generate_html_report
from pingtrace.validation import valid_host

COLUMNS = ["timestamp", "host", "sent", "received", "packet_loss_percent",
           "min_rtt_ms", "avg_rtt_ms", "max_rtt_ms"]


def fake_ping(host, count, **kwargs):
    lost = 1 if host == "192.0.2.2" else 0
    return SimpleNamespace(packets_sent=count, packets_received=count - lost, packet_loss=lost / count,
                           min_rtt=1.0, avg_rtt=2.0, max_rtt=3.0)


class CliTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.csv, self.html, self.json = (Path(folder.name) / f"out.{kind}" for kind in ("csv", "html", "json"))

    def run_cli(self, *args):
        with mock.patch("sys.argv", ["nettool.py", *args]), \
                mock.patch("pingtrace.ping.ping", side_effect=fake_ping) as ping, \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            nettool.main()
        return ping

    def test_csv_and_html_export(self):
        ping = self.run_cli("--ping", "--count", "4", "--csv", str(self.csv), "--html", str(self.html),
                            "192.0.2.1", "192.0.2.2")
        self.assertEqual(ping.call_count, 2)
        with self.csv.open(newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(list(rows[0]), COLUMNS)
        self.assertEqual([(r["host"], r["sent"], r["received"], float(r["packet_loss_percent"])) for r in rows],
                         [("192.0.2.1", "4", "4", 0.0), ("192.0.2.2", "4", "3", 25.0)])
        self.assertEqual([float(rows[0][c]) for c in COLUMNS[5:]], [1.0, 2.0, 3.0])
        self.assertEqual(datetime.fromisoformat(rows[0]["timestamp"]).utcoffset(), timedelta(0))
        page = self.html.read_text(encoding="utf-8")
        self.assertIn("Total hosts: 2", page)
        for text in (*COLUMNS, "192.0.2.1", "192.0.2.2"):
            self.assertIn(text, page)

    def test_json_matches_csv_and_keeps_numbers(self):
        self.run_cli("--ping", "--count", "4", "--csv", str(self.csv), "--json", str(self.json), "192.0.2.2")
        [row] = json.loads(self.json.read_text(encoding="utf-8"))
        with self.csv.open(newline="") as f:
            [csv_row] = csv.DictReader(f)
        self.assertEqual(list(row), COLUMNS)
        for name in COLUMNS[1:]:  # each file is stamped when it is written, so the times differ slightly
            self.assertEqual(str(row[name]), csv_row[name])
        self.assertEqual((row["received"], row["packet_loss_percent"]), (3, 25.0))

    def test_json_only(self):
        self.run_cli("--ping", "--json", str(self.json), "192.0.2.1")
        self.assertTrue(self.json.exists())
        self.assertFalse(self.csv.exists())

    def test_option_like_and_malformed_hosts_never_reach_ping(self):
        for host in ("-f", "--flood", "-oProxyCommand=x", "a..b", "host;reboot", "$(id)", "a b", "x.-y", "a" * 64, "", "."):
            with self.subTest(host), mock.patch("nettool.ping_host") as ping:
                with self.assertRaises(SystemExit):
                    self.run_cli("--ping", "--", host)
                ping.assert_not_called()

    def test_ordinary_hosts_are_accepted(self):
        for host in ("192.0.2.1", "2001:db8::1", "example.com", "example.com.", "my_host", "xn--bcher-kva.example",
                     "b\u00fccher.example", "srv-01"):
            with self.subTest(host):
                self.assertEqual(valid_host(host), host)

    def test_counts_out_of_range_are_refused(self):
        for args in (("--ping", "--count", "0"), ("--ping", "--count", "x"), ("--trace", "--max-hops", "256")):
            with self.subTest(args), self.assertRaises(SystemExit):
                self.run_cli(*args, "192.0.2.1")

    def test_html_report_escapes_csv_content(self):
        self.csv.write_text("host\n<script>alert(1)</script>\n", encoding="utf-8")
        generate_html_report(str(self.csv), str(self.html))
        self.assertNotIn("<script>", self.html.read_text(encoding="utf-8"))

    def test_csv_only(self):
        self.run_cli("--ping", "--csv", str(self.csv), "192.0.2.1")
        self.assertTrue(self.csv.exists())
        self.assertFalse(self.html.exists())

    def test_html_without_csv_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "requires --csv"):
            self.run_cli("--ping", "--html", str(self.html), "192.0.2.1")
        self.assertFalse(self.html.exists())

    def test_html_report_needs_rows(self):
        with self.assertRaises(FileNotFoundError):
            generate_html_report(str(self.csv), str(self.html))
        self.csv.write_text(",".join(COLUMNS) + "\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            generate_html_report(str(self.csv), str(self.html))


if __name__ == "__main__":
    unittest.main()
