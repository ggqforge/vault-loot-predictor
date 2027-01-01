"""Small SNBT parser sufficient for Minecraft /data get command output."""
from __future__ import annotations

import re


class SnbtError(ValueError):
    pass


class _Parser:
    def __init__(self, text: str):
        self.s = text
        self.i = 0

    def _ws(self):
        while self.i < len(self.s) and self.s[self.i] in " \t\r\n":
            self.i += 1

    def parse(self):
        self._ws()
        value = self._value()
        self._ws()
        if self.i != len(self.s):
            raise SnbtError("trailing data at %d: %r" % (self.i, self.s[self.i:self.i + 30]))
        return value

    def _value(self):
        self._ws()
        if self.i >= len(self.s):
            raise SnbtError("unexpected end of input")
        ch = self.s[self.i]
        if ch == "{":
            return self._compound()
        if ch == "[":
            return self._list()
        if ch in ('"', "'"):
            return self._string()
        return self._token()

    def _key(self):
        self._ws()
        ch = self.s[self.i]
        if ch in ('"', "'"):
            return self._string()
        start = self.i
        while self.i < len(self.s) and self.s[self.i] not in ": \t\r\n":
            self.i += 1
        if self.i == start:
            raise SnbtError("empty key at %d" % self.i)
        return self.s[start:self.i]

    def _string(self):
        quote = self.s[self.i]
        self.i += 1
        out = []
        while self.i < len(self.s):
            ch = self.s[self.i]
            self.i += 1
            if ch == quote:
                return "".join(out)
            if ch == "\\":
                if self.i >= len(self.s):
                    raise SnbtError("bad escape")
                esc = self.s[self.i]
                self.i += 1
                out.append({"n": "\n", "t": "\t", "r": "\r"}.get(esc, esc))
            else:
                out.append(ch)
        raise SnbtError("unterminated string")

    def _compound(self):
        self.i += 1
        result = {}
        self._ws()
        if self.s.startswith("}", self.i):
            self.i += 1
            return result
        while True:
            self._ws()
            key = self._key()
            self._ws()
            if self.i >= len(self.s) or self.s[self.i] != ":":
                raise SnbtError("expected ':' at %d" % self.i)
            self.i += 1
            result[key] = self._value()
            self._ws()
            if self.i >= len(self.s):
                raise SnbtError("unterminated compound")
            ch = self.s[self.i]
            if ch == ",":
                self.i += 1
                continue
            if ch == "}":
                self.i += 1
                return result
            raise SnbtError("expected ',' or '}' at %d" % self.i)

    def _list(self):
        self.i += 1
        self._ws()
        # support typed arrays like [B;1,2] and [L;...]
        if self.i + 1 < len(self.s) and self.s[self.i] in "BIL" and self.s[self.i + 1] == ";":
            self.i += 2
        result = []
        self._ws()
        if self.s.startswith("]", self.i):
            self.i += 1
            return result
        while True:
            result.append(self._value())
            self._ws()
            if self.i >= len(self.s):
                raise SnbtError("unterminated list")
            ch = self.s[self.i]
            if ch == ",":
                self.i += 1
                continue
            if ch == "]":
                self.i += 1
                return result
            raise SnbtError("expected ',' or ']' at %d" % self.i)

    def _token(self):
        start = self.i
        while self.i < len(self.s) and self.s[self.i] not in ",}] \t\r\n":
            self.i += 1
        tok = self.s[start:self.i]
        if not tok:
            raise SnbtError("empty token at %d" % self.i)
        low = tok.lower()
        if low == "true":
            return True
        if low == "false":
            return False
        # NBT numeric suffixes
        m = re.fullmatch(r"([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)([bBsSlLfFdD])?", tok)
        if m:
            num, suffix = m.group(1), m.group(2)
            if "." in num or "e" in num.lower():
                val = float(num)
                if suffix and suffix in "fFdD":
                    return val
                return val
            val = int(num)
            return val
        return tok


def parse_snbt(text: str):
    return _Parser(text).parse()


def parse_data_get_output(line: str, path_label: str = "has the following block data:"):
    idx = line.find(path_label)
    if idx < 0:
        raise SnbtError("not a data get output: %r" % (line,))
    payload = line[idx + len(path_label):].strip()
    return parse_snbt(payload)


def normalize_item(item: dict) -> dict:
    """Convert one parsed chest item to our canonical item representation."""
    comps = item.get("components") or {}
    normalized_comps = {}
    for key, value in comps.items():
        full_key = key if ":" in key else "minecraft:" + key
        normalized_comps[full_key] = _normalize_value(value)
    count = item.get("count", 1)
    try:
        count = int(count)
    except Exception:
        pass
    return {
        "id": str(item.get("id")),
        "count": count,
        "components": normalized_comps,
    }


def _normalize_value(value):
    if isinstance(value, dict):
        return {str(k): _normalize_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_normalize_value(v) for v in value]
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def parse_chest_items(line: str):
    data = parse_data_get_output(line)
    if isinstance(data, dict):
        items = data.get("Items", [])
    else:
        items = data
    return [normalize_item(item) for item in items]


def parse_item_entity_line(line: str):
    marker = "has the following entity data:"
    idx = line.find(marker)
    if idx < 0:
        return None
    payload = line[idx + len(marker):].strip()
    data = parse_snbt(payload)
    if isinstance(data, dict) and "Item" in data:
        data = data["Item"]
    return normalize_item(data)
