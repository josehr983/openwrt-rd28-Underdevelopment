#!/usr/bin/env python3
"""Integrate Xiaomi RD28 (AX3000 NE) support into an OpenWrt source tree.

Usage: apply-rd28.py <openwrt-dir> <this-repo-dir>

Every edit is anchored on text that must appear exactly once in the target
file. If an anchor is missing (OpenWrt changed upstream) the script exits
non-zero instead of silently producing a tree without RD28 support -- the
failure mode of the old patch_openwrt.py.
"""
import shutil
import sys
from pathlib import Path

ow = Path(sys.argv[1]).resolve()
repo = Path(sys.argv[2]).resolve()
QCAX = ow / "target/linux/qualcommax"
IPQ50 = QCAX / "ipq50xx/base-files"


def die(msg):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def insert_after(path, anchor, text, marker):
    data = path.read_text(encoding="utf-8")
    if marker in data:
        print(f"= {path.relative_to(ow)}: already patched ({marker!r})")
        return
    n = data.count(anchor)
    if n != 1:
        die(f"{path.relative_to(ow)}: anchor found {n} times (need 1): {anchor!r}")
    data = data.replace(anchor, anchor + text, 1)
    path.write_bytes(data.encode("utf-8"))
    print(f"+ {path.relative_to(ow)}: inserted {marker!r}")


def insert_after_nth(path, anchor, nth, text, marker):
    data = path.read_text(encoding="utf-8")
    if marker in data:
        print(f"= {path.relative_to(ow)}: already patched ({marker!r})")
        return
    idx = -1
    for _ in range(nth):
        idx = data.find(anchor, idx + 1)
        if idx < 0:
            die(f"{path.relative_to(ow)}: anchor occurrence #{nth} missing: {anchor!r}")
    idx += len(anchor)
    path.write_bytes((data[:idx] + text + data[idx:]).encode("utf-8"))
    print(f"+ {path.relative_to(ow)}: inserted {marker!r} (occurrence {nth})")


# --- 1. DTS -----------------------------------------------------------------
src = repo / "target/linux/qualcommax/dts/ipq5018-rd28.dts"
dst = QCAX / "dts/ipq5018-rd28.dts"
if not (QCAX / "dts/ipq5018-qcn6122.dtsi").exists():
    die("ipq5018-qcn6122.dtsi missing: this OpenWrt revision has no QCN6122 support")
shutil.copyfile(src, dst)
print(f"+ copied {dst.relative_to(ow)}")

# --- 2. Image definition ------------------------------------------------------
mk = QCAX / "image/ipq50xx.mk"
DEVICE = r"""
define Device/xiaomi_rd28
	$(call Device/FitImage)
	$(call Device/UbiFit)
	DEVICE_VENDOR := Xiaomi
	DEVICE_MODEL := RD28
	DEVICE_VARIANT := AX3000 NE
	DEVICE_ALT0_VENDOR := Xiaomi
	DEVICE_ALT0_MODEL := Mesh System AX3000 NE
	DEVICE_DTS_CONFIG := config@mp03.3
	SOC := ipq5018
	BLOCKSIZE := 128k
	PAGESIZE := 2048
	NAND_SIZE := 128m
	KERNEL_SIZE := 36864k
	DEVICE_PACKAGES := ath11k-firmware-ipq5018-qcn6122 kmod-ath11k-ahb
ifeq ($(IB),)
ifneq ($(CONFIG_TARGET_ROOTFS_INITRAMFS),)
	ARTIFACTS := initramfs-factory.ubi
	ARTIFACT/initramfs-factory.ubi := append-image-stage initramfs-uImage.itb | ubinize-kernel
endif
endif
endef
TARGET_DEVICES += xiaomi_rd28
"""
data = mk.read_text(encoding="utf-8")
if "Device/xiaomi_rd28" not in data:
    if "define Device/xiaomi_redmi-ax5400" not in data:
        die("ipq50xx.mk: Xiaomi IPQ50xx reference definitions not found")
    mk.write_bytes((data.rstrip("\n") + "\n" + DEVICE).encode("utf-8"))
    print("+ target/linux/qualcommax/image/ipq50xx.mk: added Device/xiaomi_rd28")

# --- 3. Network (02_network) --------------------------------------------------
net = IPQ50 / "etc/board.d/02_network"
insert_after_nth(net, "\tcase $board in\n", 1,
    "\txiaomi,rd28)\n"
    "\t\t# eth0 = IPQ5018 GE PHY (WAN), eth1 = SGMII side (LAN) -- see DTS\n"
    "\t\tucidef_set_interfaces_lan_wan \"eth1\" \"eth0\"\n"
    "\t\t;;\n",
    "xiaomi,rd28)\n\t\t# eth0 = IPQ5018")
insert_after_nth(net, "\tcase $board in\n", 2,
    "\txiaomi,rd28)\n"
    "\t\t# MACs from ART (Xiaomi IPQ50xx layout: 0x0 LAN, 0x6 WAN), validated;\n"
    "\t\t# fallback: 'ethaddr' in the Xiaomi bdata partition. Never hard-coded.\n"
    "\t\trd28_mac_ok() {\n"
    "\t\t\tcase \"$1\" in\n"
    "\t\t\t\"\"|00:00:00:00:00:00|ff:ff:ff:ff:ff:ff) return 1 ;;\n"
    "\t\t\tesac\n"
    "\t\t\t[ $(( 0x${1%%:*} & 1 )) -eq 0 ]\n"
    "\t\t}\n"
    "\t\tart=\"0:art\"; [ -n \"$(find_mtd_index \"$art\")\" ] || art=\"0:ART\"\n"
    "\t\tlan_mac=$(mtd_get_mac_binary \"$art\" 0x0 2>/dev/null)\n"
    "\t\twan_mac=$(mtd_get_mac_binary \"$art\" 0x6 2>/dev/null)\n"
    "\t\tif ! rd28_mac_ok \"$lan_mac\"; then\n"
    "\t\t\tlan_mac=$(mtd_get_mac_ascii bdata ethaddr 2>/dev/null)\n"
    "\t\t\twan_mac=\"\"\n"
    "\t\tfi\n"
    "\t\trd28_mac_ok \"$lan_mac\" || return 0\n"
    "\t\trd28_mac_ok \"$wan_mac\" || wan_mac=$(macaddr_add \"$lan_mac\" 1)\n"
    "\t\tucidef_set_interface_macaddr \"lan\" \"$lan_mac\"\n"
    "\t\tucidef_set_interface_macaddr \"wan\" \"$wan_mac\"\n"
    "\t\tucidef_set_label_macaddr \"$lan_mac\"\n"
    "\t\t;;\n",
    "rd28_mac_ok()")

# --- 4. Wi-Fi calibration (ART) -------------------------------------------------
cal = IPQ50 / "etc/hotplug.d/firmware/11-ath11k-caldata"
CAL_ARM = (
    "\txiaomi,rd28)\n"
    "\t\tart=\"0:art\"; [ -n \"$(find_mtd_index \"$art\")\" ] || art=\"0:ART\"\n"
    "\t\tcaldata_extract \"$art\" {off} 0x20000\n"
    "\t\t;;\n"
)
insert_after(cal,
    "\"ath11k/IPQ5018/hw1.0/cal-ahb-c000000.wifi.bin\")\n\tcase \"$board\" in\n",
    CAL_ARM.format(off="0x1000"), "caldata_extract \"$art\" 0x1000")
insert_after(cal,
    "\"ath11k/QCN6122/hw1.0/cal-ahb-b00a040.wifi.bin\")\n\tcase \"$board\" in\n",
    CAL_ARM.format(off="0x26800"), "caldata_extract \"$art\" 0x26800")

# --- 5. sysupgrade --------------------------------------------------------------
plat = IPQ50 / "lib/upgrade/platform.sh"
insert_after(plat,
    "platform_do_upgrade() {\n\tcase \"$(board_name)\" in\n",
    "\txiaomi,rd28)\n"
    "\t\t# Conservative: rewrite only the UBI slot we booted from. The other\n"
    "\t\t# slot (stock firmware) stays intact as fallback, and the U-Boot\n"
    "\t\t# environment is never written from here.\n"
    "\t\tif grep -q 'ubi.mtd=rootfs_1' /proc/cmdline; then\n"
    "\t\t\tCI_UBIPART=\"rootfs_1\"\n"
    "\t\telse\n"
    "\t\t\tCI_UBIPART=\"rootfs\"\n"
    "\t\tfi\n"
    "\t\tremove_oem_ubi_volume ubi_rootfs\n"
    "\t\tremove_oem_ubi_volume bt_fw\n"
    "\t\tremove_oem_ubi_volume wifi_fw\n"
    "\t\tnand_do_upgrade \"$1\"\n"
    "\t\t;;\n",
    "xiaomi,rd28)\n\t\t# Conservative")

# Refuse sysupgrade from the RAM-only initramfs: booted over TFTP, its
# /proc/cmdline may name the stock slot (or none), so the slot choice above
# could overwrite the stock firmware.
insert_after(plat,
    "platform_check_image() {\n",
    "\tif [ \"$(board_name)\" = \"xiaomi,rd28\" ] && [ \"$(rootfs_type)\" = \"tmpfs\" ]; then\n"
    "\t\techo \"RD28: sysupgrade from the initramfs image is disabled (cannot tell which\"\n"
    "\t\techo \"UBI slot holds the stock firmware). Install factory.ubi from stock firmware.\"\n"
    "\t\treturn 1\n"
    "\tfi\n",
    "RD28: sysupgrade from the initramfs image is disabled")

print("RD28 integration complete.")
