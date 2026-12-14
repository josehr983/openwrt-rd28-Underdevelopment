#!/usr/bin/env python3
"""Build ath11k board data for the Xiaomi RD28 from its own stock BDFs.

Usage: make-board2.py <firmware/xiaomi_rd28 dir> <output rootfs overlay dir>

Inputs: the *generic* board data files shipped read-only in every RD28 stock
image (/lib/firmware/IPQ5018/WIFI_FW/bdwlan.b24 and .../qcn6122/bdwlan.b60).
They target WLAN.HK 2.5; OpenWrt's ath11k firmware is WLAN.HK 2.7.0.1, which
crashes the shared Q6 on a raw 2.5 BDF (err_smem_ver / ANTENNACHAIN_AXIS_Z).

2.5 -> 2.7 lift (reverse-engineered from lllelll's conversion for the RD03v2,
ADCDS PR #6 / openwrt/firmware_qca-wireless PR #161; scripts/verify-bdf-lift.py
reproduces both published files byte-for-byte from the RD03v2 stock image):

  R1  byte 0x45c (BDF schema) 03 -> 00
  R2  u16 checksum at 0x0a recomputed so the XOR of all LE u16 words = 0xffff
  R3  5 GHz HE power rows padded 12 -> 14 columns by repeating column 12
  R4  5 GHz sub-band tables at 0x2714 / 0x2760: lllelll copied them from a
      foreign BDF (CMCC MR3000D-CI) -- NOT reproduced here.

Applied to the RD28:
  IPQ5018 (2.4 GHz): R1 + R2 only (same as ADCDS tools/lift-ipq5018-bdf.py).
  QCN6122 (5 GHz):   R1 + R2. R3 is a no-op: the RD28 power rows already have
                     all 14 columns populated. R4 is not applied (no foreign
                     values). Variant "c2" additionally fills the empty slots of
                     the RD28's own 0x2760 rows with the nearest RD28 value to
                     the left (never above the row's stock maximum) for A/B
                     testing if "c1" still crashes the Q6.

Per-unit calibration is NOT part of these files: it stays in the router's
0:ART partition and is loaded at runtime. Nothing here is copied from another
device.
"""
import hashlib
import struct
import sys
from pathlib import Path

VARIANT = "Xiaomi-RD28"
MAGIC = b"QCA-ATH11K-BOARD\0"
SIZE = 131072
CHECKSUM_OFFSET = 0x0A
SCHEMA_OFFSET = 0x45C
STOCK = {
    "bdwlan.b24": "631c79d6a82d8ac4182ac641fbaa2e171951c45baedde920a3c1161f9df68db9",
    "bdwlan.b60": "d3fe1b9e7684a3f96b2e151852138bcc6ee13ec1223a36db0fcc00d7f8a0e794",
}
# Expected raw payload hashes of the lifted files (guards against silent drift)
EXPECTED = {
    "ipq5018": "0ef11b0edc3eff301f1c53503da838d90ed2866daa30977abf9c69c3cf109a9f",
    "qcn6122-c1": "3555afa9d698c42b0e6415f09efb7a10f1e03c3ed175fdb418fb4b9c40180119",
    "qcn6122-c2": "228653a8aa9825036340112c006c1c1d2161cece070e3129bb91a025d3638f64",
}
STOCK_BOARD_ID = {"ipq5018": 0x24, "qcn6122": 0x60}


def xor16(data: bytes) -> int:
    v = 0
    for (w,) in struct.iter_unpack("<H", data):
        v ^= w
    return v


def fix_checksum(buf: bytearray) -> None:
    buf[CHECKSUM_OFFSET:CHECKSUM_OFFSET + 2] = b"\0\0"
    buf[CHECKSUM_OFFSET:CHECKSUM_OFFSET + 2] = struct.pack("<H", xor16(buf) ^ 0xFFFF)
    assert xor16(buf) == 0xFFFF


def lift_schema(stock: bytes) -> bytearray:
    if stock[SCHEMA_OFFSET] != 0x03:
        sys.exit(f"ERROR: schema byte is 0x{stock[SCHEMA_OFFSET]:02x}, expected 0x03 (2.5)")
    if xor16(stock) != 0xFFFF:
        sys.exit("ERROR: stock BDF fails its own checksum")
    out = bytearray(stock)
    out[SCHEMA_OFFSET] = 0x00
    fix_checksum(out)
    return out


def r3_candidates(b: bytes, lo=0x4700, hi=0x4D00):
    """HE power rows still in 2.5 shape: 12 non-zero bytes then exactly 00 00
    followed by the next row (group separators end in 3+ zero bytes)."""
    out = []
    for p in range(lo, hi):
        if b[p:p + 2] == b"\0\0" and all(b[p - 12:p]) and b[p + 2] != 0:
            out.append(p)
    return out


def fill_subband_rows(buf: bytearray) -> list:
    changed = []
    for row in (0x2760, 0x276C):
        vals = buf[row:row + 12]
        top = max(vals)
        last = 0
        for k in range(12):
            if vals[k]:
                last = vals[k]
            elif last:
                buf[row + k] = last
                changed.append(row + k)
        assert max(buf[row:row + 12]) == top, "fill exceeded stock maximum"
    return changed


def ie(t, d):
    return struct.pack("<II", t, len(d)) + d + b"\0" * ((-len(d)) % 4)


def container(names, data):
    inner = b"".join(ie(0, n.encode()) for n in names) + ie(1, data)
    return MAGIC + b"\0" * ((-len(MAGIC)) % 4) + ie(0, inner)


def names_for(radio):
    names = []
    for bid in (255, STOCK_BOARD_ID[radio]):
        base = f"bus=ahb,qmi-chip-id=0,qmi-board-id={bid}"
        names += [f"{base},variant={VARIANT}", base]
    return names


def lint(label, payload, stock, allowed):
    assert len(payload) == SIZE, label
    assert payload[SCHEMA_OFFSET] == 0x00, f"{label}: schema byte not 00"
    assert xor16(payload) == 0xFFFF, f"{label}: checksum invariant failed"
    diff = [i for i in range(SIZE) if payload[i] != stock[i]]
    bad = [i for i in diff if i not in allowed]
    assert not bad, f"{label}: unexpected changed offsets {[hex(i) for i in bad[:8]]}"
    return diff


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    stock = {}
    for fn, digest in STOCK.items():
        data = (src / fn).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest or len(data) != SIZE:
            sys.exit(f"ERROR: {fn} is not the pinned RD28 stock BDF")
        stock[fn] = data

    base_allowed = {CHECKSUM_OFFSET, CHECKSUM_OFFSET + 1, SCHEMA_OFFSET}

    ipq = lift_schema(stock["bdwlan.b24"])
    d_ipq = lint("ipq5018", ipq, stock["bdwlan.b24"], base_allowed)

    q_stock = stock["bdwlan.b60"]
    if r3_candidates(q_stock):
        sys.exit("ERROR: RD28 QCN6122 unexpectedly has 2.5-shaped power rows; R3 needed")
    c1 = lift_schema(q_stock)
    d_c1 = lint("qcn6122-c1", c1, q_stock, base_allowed)

    c2 = bytearray(c1)
    filled = fill_subband_rows(c2)
    fix_checksum(c2)
    d_c2 = lint("qcn6122-c2", c2, q_stock, base_allowed | set(filled))

    results = {"ipq5018": bytes(ipq), "qcn6122-c1": bytes(c1), "qcn6122-c2": bytes(c2)}
    for k, v in results.items():
        if EXPECTED[k] and hashlib.sha256(v).hexdigest() != EXPECTED[k]:
            sys.exit(f"ERROR: {k} output drifted")

    layout = {
        "lib/firmware/ath11k/IPQ5018/hw1.0": ("ipq5018", results["ipq5018"]),
        "lib/firmware/ath11k/QCN6122/hw1.0": ("qcn6122", results["qcn6122-c1"]),
        "usr/share/rd28-bdf/qcn6122-c1": ("qcn6122", results["qcn6122-c1"]),
        "usr/share/rd28-bdf/qcn6122-c2": ("qcn6122", results["qcn6122-c2"]),
    }
    for rel, (radio, payload) in layout.items():
        d = out / rel
        d.mkdir(parents=True, exist_ok=True)
        (d / "board-2.bin").write_bytes(container(names_for(radio), payload))
        (d / "board.bin").write_bytes(payload)  # API-1 fallback, also lifted
    print(f"ipq5018    sha256={hashlib.sha256(results['ipq5018']).hexdigest()} changed={[hex(i) for i in d_ipq]}")
    print(f"qcn6122-c1 sha256={hashlib.sha256(results['qcn6122-c1']).hexdigest()} changed={[hex(i) for i in d_c1]}")
    print(f"qcn6122-c2 sha256={hashlib.sha256(results['qcn6122-c2']).hexdigest()} changed={len(d_c2)} bytes "
          f"(0x2760 rows {c2[0x2760:0x276c].hex(' ')} | {c2[0x276c:0x2778].hex(' ')})")


if __name__ == "__main__":
    main()
