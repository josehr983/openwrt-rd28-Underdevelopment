#!/usr/bin/env python3
"""Offline proof that scripts/make-board2.py understands the 2.5 -> 2.7 lift.

Reproduces, byte for byte, the two RD03v2 files published in
openwrt/firmware_qca-wireless PR #161 (ADCDS) / port PR #6 (lllelll) from the
RD03v2 stock BDFs, using the same R1/R2/R3 rules as make-board2.py plus R4
(which copies the 5 GHz sub-band tables from the CMCC MR3000D-CI BDF -- the
one step make-board2.py deliberately does NOT apply to the RD28).

Usage: verify-bdf-lift.py <rd03v2 stock ipq5018 bdwlan.bin> <rd03v2 stock qcn6122 bdwlan.bin>
                          <pr161 ipq5018 container> <pr161 qcn6122 container>
                          <cmcc_mr3000d-ci.qcn6122 container>
Stock inputs come from miwifi_rd03v2_firmware_31bf9_2.0.28.bin (not redistributed).
"""
import hashlib, importlib.util, struct, sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("mb2", Path(__file__).with_name("make-board2.py"))
mb2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(mb2)


def payload(path):
    b = Path(path).read_bytes()
    assert b.startswith(mb2.MAGIC)
    p = (len(mb2.MAGIC) + 3) & ~3
    t, l = struct.unpack_from("<II", b, p); d = b[p + 8:p + 8 + l]; q = 0
    while q < len(d):
        st, sl = struct.unpack_from("<II", d, q)
        if st == 1:
            return d[q + 8:q + 8 + sl]
        q = (q + 8 + sl + 3) & ~3


ipq_s, qcn_s, ipq_t, qcn_t, cmcc = sys.argv[1:6]
s_ipq = Path(ipq_s).read_bytes(); s_qcn = Path(qcn_s).read_bytes()
assert hashlib.sha256(s_ipq).hexdigest().startswith("8b7ceace14352fc6")
assert hashlib.sha256(s_qcn).hexdigest().startswith("c4dd29d71180a071")

ipq = mb2.lift_schema(s_ipq)
print("IPQ5018 R1+R2 == PR161:", bytes(ipq) == payload(ipq_t))

q = mb2.lift_schema(s_qcn)
rows = mb2.r3_candidates(s_qcn)
for p in rows:
    q[p:p + 2] = s_qcn[p - 2:p]
c = payload(cmcc)
q[0x2714:0x2728] = c[0x2714:0x2728]; q[0x2728:0x272c] = b"\xff\x00\xff\x00"
q[0x2760:0x2778] = c[0x2760:0x2778]
mb2.fix_checksum(q)
print(f"QCN6122 R1+R2+R3({len(rows)} rows)+R4(CMCC tables) == PR161:", bytes(q) == payload(qcn_t),
      hashlib.sha256(bytes(q)).hexdigest()[:8])
