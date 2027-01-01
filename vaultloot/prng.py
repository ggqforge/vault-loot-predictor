"""Exact Minecraft Java Xoroshiro128++ / RandomSequence implementation.

All arithmetic is performed on 64-bit signed longs (mod 2**64), matching
Java's long overflow semantics.  nextInt(bound) uses the Lemire rejection
scheme used by modern Minecraft's XoroshiroRandomSource.
"""
from __future__ import annotations

import hashlib
import struct

MASK = (1 << 64) - 1
SILVER_RATIO_64 = 0x6A09E667F3BCC909
GOLDEN_RATIO_64 = 0x9E3779B97F4A7C15
MIX_CONST_1 = 0xBF58476D1CE4E5B9
MIX_CONST_2 = 0x94D049BB133111EB


def u64(x: int) -> int:
    return x & MASK


def s64(x: int) -> int:
    x &= MASK
    return x - (1 << 64) if x >> 63 else x


def _rotl(x: int, k: int) -> int:
    x &= MASK
    return ((x << k) | (x >> (64 - k))) & MASK


def _f32(x: float) -> float:
    """Round a Python float to IEEE-754 single precision (Java float)."""
    return struct.unpack(">f", struct.pack(">f", x))[0]


def _mix_stafford13(v: int) -> int:
    v &= MASK
    v = ((v ^ (v >> 30)) * MIX_CONST_1) & MASK
    v = ((v ^ (v >> 27)) * MIX_CONST_2) & MASK
    return (v ^ (v >> 31)) & MASK


def _be_long(b: bytes, off: int) -> int:
    return int.from_bytes(b[off:off + 8], "big", signed=False)


class RandomSequence:
    """A named Minecraft random sequence (Xoroshiro128++)."""

    def __init__(self, world_seed: int, identifier: str, salt: int = 0,
                 include_world_seed: bool = True,
                 include_sequence_id: bool = True,
                 state=None):
        if state is not None:
            self.s0 = u64(int(state[0]))
            self.s1 = u64(int(state[1]))
            return
        initial = salt & MASK
        if include_world_seed:
            initial ^= u64(world_seed)
        lo = initial ^ SILVER_RATIO_64
        hi = (lo + GOLDEN_RATIO_64) & MASK
        if include_sequence_id:
            digest = hashlib.md5(identifier.encode("utf-8")).digest()
            lo ^= _be_long(digest, 0)
            hi ^= _be_long(digest, 8)
        self.s0 = _mix_stafford13(lo)
        self.s1 = _mix_stafford13(hi)
        if (self.s0 | self.s1) == 0:
            self.s0 = GOLDEN_RATIO_64
            self.s1 = SILVER_RATIO_64

    # ---- core generator ----
    def next_long(self) -> int:
        a, b = self.s0, self.s1
        result = (_rotl((a + b) & MASK, 17) + a) & MASK
        b ^= a
        self.s0 = (_rotl(a, 49) ^ b ^ ((b << 21) & MASK)) & MASK
        self.s1 = _rotl(b, 28)
        return result

    def next_int_raw(self) -> int:
        """(int) nextLong() -- Java int, i.e. the low 32 bits, signed."""
        return s64(self.next_long() & 0xFFFFFFFF)

    def next_int_bound(self, bound: int) -> int:
        """XoroshiroRandomSource.nextInt(bound) with Lemire rejection."""
        if bound <= 0:
            raise ValueError("bound must be positive")
        if bound > 0x7FFFFFFF:
            raise ValueError("bound must fit a Java positive int")
        raw = self.next_long() & 0xFFFFFFFF
        m = raw * bound
        n = m & 0xFFFFFFFF
        if n < bound:
            # Integer.toUnsignedLong(Integer.remainderUnsigned(~bound + 1, bound))
            j = ((~bound + 1) & 0xFFFFFFFF) % bound
            while n < j:
                raw = self.next_long() & 0xFFFFFFFF
                m = raw * bound
                n = m & 0xFFFFFFFF
        return (m >> 32) & 0xFFFFFFFF

    def next_int_inclusive(self, low: int, high: int) -> int:
        if low >= high:
            return low
        return self.next_int_bound(high - low + 1) + low

    def next_float(self) -> float:
        # (nextLong() >>> 40) * 5.9604645E-8F ; 5.9604645E-8F == 2**-24
        return _f32((self.next_long() >> 40) * (2.0 ** -24))

    def next_float_between(self, low: float, high: float) -> float:
        low = _f32(low)
        high = _f32(high)
        if low >= high:
            return low
        return _f32(_f32(self.next_float() * _f32(high - low)) + low)

    def next_double(self) -> float:
        return (self.next_long() >> 11) * (2.0 ** -53)

    # ---- state helpers ----
    def state(self):
        return [s64(self.s0), s64(self.s1)]

    def copy(self) -> "RandomSequence":
        return RandomSequence(0, "", state=(self.s0, self.s1))
