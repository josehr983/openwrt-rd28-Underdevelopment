#!/usr/bin/env python3
"""Build ath11k board-2.bin files for the Xiaomi RD28 from the stock BDFs.

Usage: make-board2.py <firmware/xiaomi_rd28 dir> <output rootfs overlay dir>

Inputs are the *generic* board data files shipped read-only in every RD28
stock image (/lib/firmware/IPQ5018/WIFI_FW/bdwlan.b24 and .../qcn6122/
bdwlan.b60). They contain no per-unit data (no MAC, no calibration); the
per-unit calibration stays in the router's ART partition and is loaded at
runtime by /etc/hotplug.d/firmware/11-ath11k-caldata.

Board names follow the convention of every IPQ5018/QCN6122 board in OpenWrt's
qca-wireless repository: "bus=ahb,qmi-chip-id=0,qmi-board-id=255,variant=<V>",
plus the variant-less fallback name that ath11k tries next.
"""
import hashlib
import struct
import sys
from pathlib import Path

VARIANT = "Xiaomi-RD28"
MAGIC = b"QCA-ATH11K-BOARD\0"
EXPECTED = {
    "bdwlan.b24": "631c79d6a82d8ac4182ac641fbaa2e171951c45baedde920a3c1161f9df68db9",
    "bdwlan.b60": "d3fe1b9e7684a3f96b2e151852138bcc6ee13ec1223a36db0fcc00d7f8a0e794",
}
TARGETS = {
    "bdwlan.b24": "lib/firmware/ath11k/IPQ5018/hw1.0",
    "bdwlan.b60": "lib/firmware/ath11k/QCN6122/hw1.0",
}
# Board IDs recorded by the stock firmware (cnss2.bdf_* and caldata byte 0x3a).
# 255 is what every other IPQ5018/QCN6122 board reports (unprogrammed OTP);
# the stock IDs are added as extra names in case the RD28 reports them.
STOCK_BOARD_ID = {"bdwlan.b24": 0x24, "bdwlan.b60": 0x60}


def ie(t, data):
    return struct.pack("<II", t, len(data)) + data + b"\0" * ((-len(data)) % 4)


def build(names, data):
    inner = b"".join(ie(0, n.encode()) for n in names) + ie(1, data)
    return MAGIC + b"\0" * ((-len(MAGIC)) % 4) + ie(0, inner)


def parse_names(blob):
    assert blob.startswith(MAGIC)
    p = (len(MAGIC) + 3) & ~3
    t, l = struct.unpack("<II", blob[p:p + 8])
    d = blob[p + 8:p + 8 + l]
    q, names, data = 0, [], None
    while q < len(d):
        st, sl = struct.unpack("<II", d[q:q + 8])
        sd = d[q + 8:q + 8 + sl]
        q = (q + 8 + sl + 3) & ~3
        if st == 0:
            names.append(sd.decode())
        elif st == 1:
            data = sd
    return names, data


src, out = Path(sys.argv[1]), Path(sys.argv[2])
for fn, rel in TARGETS.items():
    names = []
    for bid in (255, STOCK_BOARD_ID[fn]):
        base = f"bus=ahb,qmi-chip-id=0,qmi-board-id={bid}"
        names += [f"{base},variant={VARIANT}", base]
    data = (src / fn).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != EXPECTED[fn]:
        sys.exit(f"ERROR: {fn} sha256 {digest} != expected {EXPECTED[fn]}")
    if len(data) != 131072:
        sys.exit(f"ERROR: {fn} unexpected size {len(data)}")
    blob = build(names, data)
    got_names, got_data = parse_names(blob)
    assert got_names == names and got_data == data, "round-trip failed"
    dst = out / rel
    dst.mkdir(parents=True, exist_ok=True)
    (dst / "board-2.bin").write_bytes(blob)
    # API-1 last resort: ath11k loads board.bin if no board-2.bin name matches
    (dst / "board.bin").write_bytes(data)
    print(f"{rel}/board-2.bin: {len(blob)} bytes sha256={hashlib.sha256(blob).hexdigest()}")
    print(f"  names={names}")
    print(f"{rel}/board.bin: {len(data)} bytes sha256={digest}")
