"""Unit tests. Ping is mocked, so nothing is sent to the network."""
import contextlib
import csv
import io
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import nettool
from pingtrace.html_report import generate_html_report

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
        self.csv, self.html = Path(folder.name) / "out.csv", Path(folder.name) / "out.html"

    def run_cli(self, *args):
        with mock.patch("sys.argv", ["nettool.py", *args]), \
                mock.patch("pingtrace.ping.ping", side_effect=fake_ping) as ping, \
                contextlib.redirect_stdout(io.StringIO()):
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
