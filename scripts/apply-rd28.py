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
# RD28-NSS branch: RD28_TREE=nss builds on kuncy7/openwrt-nss-edma, whose
# Wi-Fi bindings (multi-PD in ath11k), NSS regions and DMA pool differ.
import os
NSS = os.environ.get("RD28_TREE", "mainline") == "nss"
src = repo / "target/linux/qualcommax/dts" / ("ipq5018-rd28-nss.dts" if NSS else "ipq5018-rd28.dts")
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
	DEVICE_PACKAGES := ath11k-firmware-ipq5018-qcn6122 kmod-ath11k-ahb \
		-kmod-usb3 -kmod-usb-dwc3 -kmod-usb-dwc3-qcom -e2fsprogs -kmod-fs-ext4 -losetup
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
# Stock RD28 data: ART 0x0 = label/WAN MAC (= U-Boot "ethaddr" = dp1/gmac0),
# ART 0x6 = LAN MAC (= U-Boot "eth1addr" = dp2/br-lan). 0x0C is a third MAC of
# unknown purpose and is not used.
net = IPQ50 / "etc/board.d/02_network"
insert_after_nth(net, "\tcase $board in\n", 1,
    "\txiaomi,rd28)\n"
    "\t\t# r9: four jacks (lan1 = top .. lan4 = bottom) on YT9215 behind eth1.\n"
    "\t\t# eth0 is the GE PHY wired back to back to switch PHY4, not a jack:\n"
    "\t\t# it stays out of every bridge. No WAN by default (assign a jack).\n"
    "\t\tucidef_set_interface_lan \"lan1 lan2 lan3 lan4\"\n"
    "\t\t;;\n",
    "xiaomi,rd28)\n\t\t# r9: four jacks")
insert_after_nth(net, "\tcase $board in\n", 2,
    "\txiaomi,rd28)\n"
    "\t\t# MACs from ART (validated), else from the U-Boot env. Never hard-coded.\n"
    "\t\trd28_mac_ok() {\n"
    "\t\t\tcase \"$1\" in\n"
    "\t\t\t\"\"|00:00:00:00:00:00|ff:ff:ff:ff:ff:ff) return 1 ;;\n"
    "\t\t\tesac\n"
    "\t\t\t[ $(( 0x${1%%:*} & 1 )) -eq 0 ]\n"
    "\t\t}\n"
    "\t\tart=\"0:ART\"; [ -n \"$(find_mtd_index \"$art\")\" ] || art=\"0:art\"\n"
    "\t\tenv=\"0:APPSBLENV\"; [ -n \"$(find_mtd_index \"$env\")\" ] || env=\"0:appsblenv\"\n"
    "\t\twan_mac=$(mtd_get_mac_binary \"$art\" 0x0 2>/dev/null)\n"
    "\t\tlan_mac=$(mtd_get_mac_binary \"$art\" 0x6 2>/dev/null)\n"
    "\t\trd28_mac_ok \"$wan_mac\" || wan_mac=$(mtd_get_mac_ascii \"$env\" ethaddr 2>/dev/null)\n"
    "\t\trd28_mac_ok \"$lan_mac\" || lan_mac=$(mtd_get_mac_ascii \"$env\" eth1addr 2>/dev/null)\n"
    "\t\tif rd28_mac_ok \"$wan_mac\"; then\n"
    "\t\t\tucidef_set_network_device_mac \"eth0\" \"$wan_mac\"\n"
    "\t\t\tucidef_set_label_macaddr \"$wan_mac\"\n"
    "\t\tfi\n"
    "\t\tif rd28_mac_ok \"$lan_mac\"; then\n"
    "\t\t\tucidef_set_interface_macaddr \"lan\" \"$lan_mac\"\n"
    "\t\t\t# DSA conduit has no nvmem MAC: pin it so it is not random per boot\n"
    "\t\t\tucidef_set_network_device_mac \"eth1\" \"$lan_mac\"\n"
    "\t\tfi\n"
    "\t\t;;\n",
    "rd28_mac_ok()")

# --- 4. Wi-Fi calibration (ART) -------------------------------------------------
cal = IPQ50 / "etc/hotplug.d/firmware/11-ath11k-caldata"
CAL_ARM = (
    "\txiaomi,rd28)\n"
    "\t\tart=\"0:ART\"; [ -n \"$(find_mtd_index \"$art\")\" ] || art=\"0:art\"\n"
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
    "\t\t# Conservative: rewrite only the UBI slot we booted from (the slot\n"
    "\t\t# platform_check_image verified holds no stock firmware). The other\n"
    "\t\t# slot stays intact as fallback; the U-Boot env is not written here.\n"
    "\t\tif grep -q 'ubi.mtd=rootfs_1' /proc/cmdline; then\n"
    "\t\t\tCI_UBIPART=\"rootfs_1\"\n"
    "\t\telse\n"
    "\t\t\tCI_UBIPART=\"rootfs\"\n"
    "\t\tfi\n"
    "\t\tnand_do_upgrade \"$1\"\n"
    "\t\t;;\n",
    "xiaomi,rd28)\n\t\t# Conservative")

# Target-slot guard (replaces r4/r5's blanket initramfs refusal). sysupgrade
# writes the slot named by ubi.mtd= in /proc/cmdline. Allow it -- also from the
# RAM image pivoted into the inactive slot -- only if that slot is attached and
# holds no stock Xiaomi rootfs volume ("ubi_rootfs"). A TFTP-booted initramfs
# whose cmdline names the stock slot is therefore refused.
insert_after(plat,
    "platform_check_image() {\n",
    "\tif [ \"$(board_name)\" = \"xiaomi,rd28\" ]; then\n"
    "\t\tlocal rd28_slot=rootfs rd28_mtd rd28_ubi= rd28_d\n"
    "\t\tgrep -q 'ubi.mtd=rootfs_1' /proc/cmdline && rd28_slot=rootfs_1\n"
    "\t\trd28_mtd=$(find_mtd_index \"$rd28_slot\")\n"
    "\t\tfor rd28_d in /sys/class/ubi/ubi[0-9]*; do\n"
    "\t\t\t[ -f \"$rd28_d/mtd_num\" ] && [ \"$(cat \"$rd28_d/mtd_num\")\" = \"$rd28_mtd\" ] && rd28_ubi=${rd28_d##*/}\n"
    "\t\tdone\n"
    "\t\tif [ -z \"$rd28_mtd\" ] || [ -z \"$rd28_ubi\" ]; then\n"
    "\t\t\techo \"RD28: cannot verify target slot $rd28_slot (not attached); refusing.\"\n"
    "\t\t\treturn 1\n"
    "\t\tfi\n"
    "\t\tif cat /sys/class/ubi/${rd28_ubi}_*/name 2>/dev/null | grep -qx ubi_rootfs; then\n"
    "\t\t\techo \"RD28: $rd28_slot holds the stock Xiaomi firmware (ubi_rootfs); refusing to overwrite it.\"\n"
    "\t\t\treturn 1\n"
    "\t\tfi\n"
    "\tfi\n",
    "RD28: cannot verify target slot")

# --- 6. U-Boot environment (fw_printenv/fw_setenv) --------------------------------
# Stock RD28: single env copy at 0:APPSBLENV offset 0, size 0x10000 (CRC32
# verified against a dump), 128 KiB erase block.
env = ow / "package/boot/uboot-tools/uboot-envtools/files/qualcommax_ipq50xx"
insert_after(env,
    "board=$(board_name)\n\ncase \"$board\" in\n",
    "xiaomi,rd28)\n"
    "\tubootenv_add_mtd \"0:APPSBLENV\" \"0x0\" \"0x10000\" \"0x20000\"\n"
    "\tubootenv_add_mtd \"0:appsblenv\" \"0x0\" \"0x10000\" \"0x20000\"\n"
    "\t;;\n",
    "xiaomi,rd28)\n\tubootenv_add_mtd")

# --- 7. Kernel: Motorcomm YT921x DSA switch (backported, no kmod package) ------
# OpenWrt's pending patch 967-27 (YT922x support) renames the driver symbol
# NET_DSA_YT921X -> NET_DSA_YT92XX and adds a second tagger. Detect which
# Kconfig this tree ends up with instead of guessing.
gen = ow / "target/linux/generic"
patches = sorted(gen.glob("backport-6.*/967-*.patch")) + sorted(gen.glob("pending-6.*/967-*.patch"))
text = "".join(p.read_text(encoding="utf-8", errors="replace") for p in patches)
if "+config NET_DSA_YT92XX" in text:
    syms = ["NET_DSA_YT92XX", "NET_DSA_TAG_YT921X", "NET_DSA_TAG_YT922X"]
elif "+config NET_DSA_YT921X" in text:
    syms = ["NET_DSA_YT921X", "NET_DSA_TAG_YT921X"]
else:
    die("no Motorcomm YT921x DSA driver in this OpenWrt tree")
kcfg = QCAX / "ipq50xx/config-default"
data = kcfg.read_text(encoding="utf-8")
added = [s for s in syms if f"CONFIG_{s}=" not in data]
if added:
    data = data.rstrip("\n") + "\n" + "".join(f"CONFIG_{s}=y\n" for s in added)
    kcfg.write_bytes(data.encode("utf-8"))
print(f"+ target/linux/qualcommax/ipq50xx/config-default: {syms}")

# --- 8. Build variants as sets of changes on top of the common base -------------
import os
NSS = os.environ.get("RD28_TREE", "mainline") == "nss"
VARIANTS = {
    "nss0": ("nozstd",),
    "nss2": ("nozstd", "nss_wired"),
    "nss3": ("nozstd", "nss_wired", "nss_wifi"),
    "r10": ("rxfix", "monlazy", "cefix", "cpool", "pool512k", "nozstd"),
    "base": (),
    "rxfix": ("rxfix",), "monlazy": ("monlazy",), "cpool2m": ("cpool",),
    "cpool512k": ("cpool", "pool512k"), "tz4m": ("tz4m",), "fwmode2": ("fwmode2",),
    "pageowner": ("pageowner",),
}
variant = os.environ.get("RD28_VARIANT", "nss3" if NSS else "r10")
if variant not in VARIANTS:
    die(f"unknown RD28_VARIANT {variant!r} (one of {', '.join(VARIANTS)})")
FEAT = set(VARIANTS[variant])
if "pool512k" in FEAT and "cpool" not in FEAT:
    die("pool512k needs cpool (0828)")
(ow / "rd28-features").write_bytes(("\n".join(sorted(FEAT)) + "\n").encode())

# ath11k_ahb is the only ath11k module with AUTOLOAD (ath11k comes in as its
# dependency). Without it the radios -- and the Q6 that powers them -- stay off
# until /etc/init.d/rd28-wifi (installed system) or "rd28-wifi-load" loads them.
athmk = ow / "package/kernel/mac80211/ath.mk"
insert_after(athmk, "  FILES:=$(PKG_BUILD_DIR)/drivers/net/wireless/ath/ath11k/ath11k_ahb.ko\n",
    "  # RD28: AUTOLOAD removed below; loaded late by rd28-wifi / rd28-wifi-load\n",
    "RD28: AUTOLOAD removed")
data = athmk.read_text(encoding="utf-8")
line = "  AUTOLOAD:=$(call AutoProbe,ath11k_ahb)\n"
if line in data:
    assert data.count(line) == 1
    athmk.write_bytes(data.replace(line, "").encode("utf-8"))
    print("- package/kernel/mac80211/ath.mk: ath11k_ahb AUTOLOAD removed")

def kconfig_add(lines, why):
    data = kcfg.read_text(encoding="utf-8")
    add = [l for l in lines if l not in data]
    if add:
        kcfg.write_bytes((data.rstrip("\n") + "\n" + "\n".join(add) + "\n").encode("utf-8"))
    print(f"+ target/linux/qualcommax/ipq50xx/config-default: {why}")

kconfig_add(["CONFIG_PSTORE=y", "CONFIG_PSTORE_RAM=y", "CONFIG_PSTORE_CONSOLE=y",
             "CONFIG_PSTORE_PMSG=y", "# CONFIG_PSTORE_COMPRESS is not set",
             "# CONFIG_PSTORE_FTRACE is not set", "# CONFIG_PSTORE_BLK is not set"], "pstore/ramoops")

dts = QCAX / "dts/ipq5018-rd28.dts"
POOL = "512K" if NSS else "2M"
BOOTARGS = '		bootargs-append = " root=/dev/ubiblock0_1 swiotlb=1 coherent_pool=' + POOL
insert_after(dts, BOOTARGS, ' earlycon', f'coherent_pool={POOL} earlycon')
insert_after(dts, '		stdout-path = "serial0:115200n8";\n	};\n',
    "\n"
    "	/*\n"
    "	 * pstore/ramoops in the last MiB of the 256 MiB RAM: outside every\n"
    "	 * region the OpenWrt DT reserves (TZ/U-Boot/SBL/SMEM 0x4a4-0x4ae, WCSS\n"
    "	 * 0x4b000000-0x4e000000) and away from the 0x4e000000-0x4e100000 window\n"
    "	 * the stock DT reserves. Survives a warm reboot (panic, oops, watchdog).\n"
    "	 */\n"
    "	reserved-memory {\n"
    "		ramoops@4ff00000 {\n"
    "			compatible = \"ramoops\";\n"
    "			reg = <0x0 0x4ff00000 0x0 0x100000>;\n"
    "			record-size = <0x20000>;\n"
    "			console-size = <0x40000>;\n"
    "			pmsg-size = <0x20000>;\n"
    "			ecc-size = <16>;\n"
    "		};\n"
    "	};\n",
    "ramoops@4ff00000")

athp = ow / "package/kernel/mac80211/patches/ath11k"
def copy_patches(sub, dst_dir):
    srcs = sorted((repo / "patches" / sub).glob("*.patch"))
    if not srcs:
        die(f"no patches in patches/{sub}")
    for src in srcs:
        dst = dst_dir / src.name
        if dst.exists():
            die(f"{dst} already exists")
        shutil.copyfile(src, dst)
        print(f"+ {dst.relative_to(ow)}")

# --- 9. LKML low-memory DP ring profile for ath11k (every mainline r8 variant) -
# Not on the NSS tree: its ath11k picks a 256M host memory profile itself
# (nss-extra/ath11k/999-998) and its DP code differs.
if not NSS:
    copy_patches("lowmem", athp)

# --- 10. The changes of this variant ------------------------------------------
def dts_sub(old, new, marker):
    data = dts.read_text(encoding="utf-8")
    if marker in data:
        return
    if data.count(old) < 1:
        die(f"{dts.name}: anchor not found: {old!r}")
    dts.write_bytes(data.replace(old, new).encode("utf-8"))
    print(f"~ {dts.relative_to(ow)}: {old.strip()!r} -> {new.strip()!r}")

# ath11k patches sort after the lowmem one (999-) in this order: 9991 rxfix,
# 9992 monlazy, 9993 cefix (validated as one chain with git apply).
for feat in ("rxfix", "monlazy", "cefix"):
    if feat in FEAT:
        copy_patches(feat, athp)
if "cpool" in FEAT:
    copy_patches("cpool", QCAX / "patches-6.18")
if "pool512k" in FEAT:
    dts_sub("coherent_pool=2M earlycon", "coherent_pool=512K earlycon", "coherent_pool=512K")
if "tz4m" in FEAT:
    data = dts.read_text(encoding="utf-8")
    if "RD28-TZ4M" in data:
        die("tz4m applied twice")
    data = data.rstrip("\n") + (
        "\n\n/* RD28-TZ4M: the stock DT reserves 4 MiB for TZ at 0x4ac00000; upstream\n"
        " * ipq5018.dtsi only 2 MiB, which hands 0x4ae00000-0x4b000000 to Linux. */\n"
        "&tz_region {\n\treg = <0x0 0x4ac00000 0x0 0x400000>;\n};\n")
    dts.write_bytes(data.encode("utf-8"))
    print(f"+ {dts.relative_to(ow)}: &tz_region 4 MiB")
if "fwmode2" in FEAT:
    data = dts.read_text(encoding="utf-8")
    n = data.count("qcom,ath11k-fw-memory-mode = <1>;")
    if n != 2:
        die(f"expected 2 fw-memory-mode <1> properties, found {n}")
    dts.write_bytes(data.replace("qcom,ath11k-fw-memory-mode = <1>;",
                                 "qcom,ath11k-fw-memory-mode = <2>;").encode("utf-8"))
    print(f"~ {dts.relative_to(ow)}: ath11k fw memory mode 1 -> 2 (both radios)")
if "nozstd" in FEAT:
    kconfig_add(["# CONFIG_UBIFS_FS_ZSTD is not set"], "UBIFS without zstd")
if "nss_wired" in FEAT:
    copy_patches("nss", QCAX / "patches-6.18")
    copy_patches("nss-ath11k", athp)
    kconfig_add(["CONFIG_NET_DSA_TAG_YT921X_8021Q=y"], "yt921x-8021q tagger")
    fn_sh = ow / "package/nss/nss-tools/files/functions.sh"
    insert_after(
        fn_sh,
        "\t\tan8855-switch) echo an8855-8021q; return 0 ;;\n",
        "\t\tyt921x) echo yt921x-8021q; return 0 ;;\n",
        "yt921x-8021q",
    )
    dwmac_def = ow / "package/nss/nss-tools/files/nss-dwmac.defaults"
    insert_after(
        dwmac_def,
        "\t\t /sys/bus/mdio_bus/drivers/rtl8365mb-mdio/*mdio* \\\n",
        "\t\t /sys/bus/mdio_bus/drivers/yt921x/*mdio* \\\n",
        "drivers/yt921x",
    )
if "pageowner" in FEAT:
    kconfig_add(["CONFIG_PAGE_OWNER=y", "CONFIG_PAGE_EXTENSION=y", "CONFIG_STACKTRACE=y",
                 "CONFIG_STACKDEPOT=y", "# CONFIG_PAGE_TABLE_CHECK is not set",
                 "# CONFIG_DEBUG_PAGEALLOC is not set", "# CONFIG_PAGE_POISONING is not set",
                 # /proc/slabinfo (the live r7 kernel has none); no debugging turned on
                 "CONFIG_SLUB_DEBUG=y", "# CONFIG_SLUB_DEBUG_ON is not set"],
                "page_owner + slabinfo")
    insert_after(dts, "coherent_pool=2M earlycon", " page_owner=on", "page_owner=on")
print(f"variant: {variant} features: {' '.join(sorted(FEAT)) or '(none)'}")


print("RD28 integration complete.")
