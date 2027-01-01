"""Seed parsing matching Minecraft Java's world-creation behaviour."""
from __future__ import annotations

import re

LONG_MIN = -(1 << 63)
LONG_MAX = (1 << 63) - 1


class SeedError(ValueError):
    pass


def java_string_hash(text: str) -> int:
    """Java String.hashCode() for a Unicode string (signed 32-bit result)."""
    h = 0
    raw = text.encode("utf-16-le")
    for i in range(0, len(raw), 2):
        unit = raw[i] | (raw[i + 1] << 8)
        h = (31 * h + unit) & 0xFFFFFFFF
    return h - (1 << 32) if h & 0x80000000 else h


def parse_seed(text: str):
    """Returns (numeric_seed, is_text_hash).

    Numeric input must fit a signed 64-bit long.  Non-numeric text is hashed
    with Java String.hashCode(), which is what Minecraft does when the world
    creation screen is given a textual seed.
    """
    if text is None:
        raise SeedError("请输入世界种子")
    value = text.strip()
    if not value:
        raise SeedError("请输入世界种子")
    if re.fullmatch(r"[+-]?\d+", value):
        try:
            number = int(value)
        except ValueError:
            raise SeedError("种子不是有效整数")
        if number < LONG_MIN or number > LONG_MAX:
            raise SeedError("种子超出 64 位有符号整数范围（-9223372036854775808 ~ 9223372036854775807）")
        return number, False
    return java_string_hash(value), True
