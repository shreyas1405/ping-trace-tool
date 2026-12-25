"""Command-line input checks, used as argparse types."""
import argparse
import ipaddress
import re

# \w keeps internationalised names working. No label may start or end with a hyphen.
_LABEL = re.compile(r"(?!-)[\w-]{1,63}(?<!-)")


def valid_host(value: str) -> str:
    """Accept an IP address or hostname. Rejects anything that could be read as an option."""
    try:
        ipaddress.ip_address(value)
        return value
    except ValueError:
        pass
    name = value.removesuffix(".")
    if len(name) > 253 or not all(_LABEL.fullmatch(label) for label in name.split(".")):
        raise argparse.ArgumentTypeError(f"not a valid hostname or IP address: {value!r}")
    return value


def int_between(low: int, high: int):
    def parse(value: str) -> int:
        try:
            number = int(value)
        except ValueError:
            number = low - 1
        if not low <= number <= high:
            raise argparse.ArgumentTypeError(f"must be a whole number from {low} to {high}")
        return number
    return parse
