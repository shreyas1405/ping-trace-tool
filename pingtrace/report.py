import csv
import json
from datetime import datetime, timezone
from typing import List, Dict


FIELDNAMES = [
    "timestamp",
    "host",
    "sent",
    "received",
    "packet_loss_percent",
    "min_rtt_ms",
    "avg_rtt_ms",
    "max_rtt_ms",
]


def _report_rows(results: List[Dict]) -> List[Dict]:
    """
    Each result dict must contain:
    host, sent, received, packet_loss, min_rtt, avg_rtt, max_rtt.
    """
    now = datetime.now(timezone.utc).isoformat()
    return [
        {
            "timestamp": now,
            "host": r["host"],
            "sent": r["sent"],
            "received": r["received"],
            "packet_loss_percent": r["packet_loss"] * 100.0,
            "min_rtt_ms": r["min_rtt"],
            "avg_rtt_ms": r["avg_rtt"],
            "max_rtt_ms": r["max_rtt"],
        }
        for r in results
    ]


def write_ping_csv(filename: str, results: List[Dict]) -> None:
    """Write ping statistics to a CSV file."""
    with open(filename, mode="w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(_report_rows(results))


def write_ping_json(filename: str, results: List[Dict]) -> None:
    """Write ping statistics to a JSON file, with the same fields as the CSV."""
    with open(filename, mode="w", encoding="utf-8") as f:
        json.dump(_report_rows(results), f, indent=2)
