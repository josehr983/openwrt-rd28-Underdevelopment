# OpenWrt for the Xiaomi Mesh System AX3000 NE (RD28)

Unofficial OpenWrt port for the **Xiaomi RD28** (sold as *Xiaomi Mesh System AX3000 NE*), with **Qualcomm NSS hardware offload** for both Ethernet and Wi‑Fi. OpenWrt has no official support for this model; this repository adds it.

> **Status: release candidate (r11.3-rc1), tested on one unit.** It boots, routes and has run for hours, but it is still early.
> - Do not install it on a router you cannot recover.
> - Never write any partition other than `rootfs_1` (see [Install](#install)).
> - The stock Xiaomi firmware stays on the router and you can boot back into it at any time.

## Hardware

| Part | Details |
|---|---|
| SoC | Qualcomm IPQ5018, 2× Cortex‑A53 @ 1.0 GHz, NSS network offload core |
| Wi‑Fi 2.4 GHz | IPQ5018 integrated, 2×2 Wi‑Fi 6 (ath11k) |
| Wi‑Fi 5 GHz | Qualcomm QCN6122, 2×2 Wi‑Fi 6, 80 MHz (ath11k, multi‑PD) |
| RAM / flash | 256 MB / 128 MB SPI‑NAND (dual firmware slots `rootfs` + `rootfs_1`) |
| Switch | Motorcomm YT9215S, 4 × 1 GbE jacks; 2.5 Gb SGMII+ link to the SoC |

Jacks are numbered 1–4 on the case. Jack 1 (next to RESET) is `lan1` … jack 4 is `lan4`.

## What works (measured on hardware, 2026‑12‑16)

- Boot from the second firmware slot (`rootfs_1`). Stock stays intact in `rootfs`, and the Xiaomi U‑Boot A/B logic works.
- All four Ethernet ports at 1 Gb/s.
- Both radios, Wi‑Fi 6:
  - 5 GHz on channel 157, HE80, 2×2 (link up to 1201 Mb/s);
  - 2.4 GHz on HE20;
  - WPA2/WPA3 (`sae-mixed`).
- NSS offload: wired plane + ECM, and Wi‑Fi offload (`ath11k` NSS mode).
- LuCI over HTTPS, Wake‑on‑LAN, WireGuard, PPPoE, TUN, iperf3.
- **"Mi red" home page** (from r11.3‑rc2), in Spanish, with the **Argon** theme in dark mode. It is the first page after login:
  - Internet status and latency, and live download/upload speed;
  - connected devices with signal, link rate, connection time and data used;
  - device names you set yourself, stored on the router;
  - router uptime, CPU, RAM and temperature.
- Original radio calibration (ART) and stock board data files are used. No power values were invented.
- The Wi‑Fi driver loads late, with a crash latch: if Wi‑Fi ever crashes the router, the next boot skips it and Ethernet/SSH stay up.

Internet tests, AP mode, iPhone on 5 GHz Wi‑Fi 6, 800/400 Mb/s fibre line:

| Build | Download | Upload | Notes |
|---|---|---|---|
| Fibre modem direct (wired) | 800 | 406 | the line itself |
| r11.2 (NSS3) | 669 | **108** | upload collapsed |
| **r11.3‑rc1 (NSS3 + CPU‑link flow control)** | **608** | **407** | upload at line rate |

Router → LAN TCP test: 0 retransmissions in r11.3, against 900–1800 per 10 s before. CPU stays at about 10 % during Wi‑Fi tests: the traffic runs on the NSS core.

### Why the upload was broken (fixed in r11.3)

The SoC talks to the YT9215S switch over a 2.5 Gb/s link, but the front ports run at 1 Gb/s. With no flow control on that link, bursts from the SoC towards a 1 Gb/s port overflowed the switch buffer. The dropped packets showed up as TCP retransmissions on every SoC→LAN flow, Wi‑Fi upload included.

r11.3 enables PAUSE on both ends of the 2.5 Gb/s link, as other IPQ5018 boards with a 2.5 G switch link do. The switch now throttles the SoC instead of dropping packets.

## Known limitations

- **5 GHz transmit power is 26 dBm.** That cap comes from the stock calibration (board data). Coverage is about what the stock firmware gives.
- **Download depends on the client's signal.** In tests, −44 dBm gave about 670 Mb/s and −66 dBm about 350 Mb/s.
- Tested on a single unit, mostly as an access point behind the ISP modem. Router/NAT mode was tested on the previous NSS build: about 700 Mb/s wired with ECM.
- No USB: the board has none, as the stock device tree shows.

## Downloads

See [Releases](../../releases). Every release lists SHA‑256 sums; verify them before flashing.

| File | Use |
|---|---|
| `*-nss3-initramfs-factory.ubi` | First install from the stock firmware (RAM boot from `rootfs_1`) |
| `*-nss3-squashfs-sysupgrade.bin` | Permanent install / upgrade from OpenWrt |
| `*-nss3-squashfs-factory.ubi` | Direct permanent install from the stock firmware |
| `*-nss3-initramfs-uImage.itb` | TFTP boot via serial console |

## Install

Full guide: [docs/INSTALL.md](docs/INSTALL.md).

You need root SSH access to the **stock** firmware first. The install only ever writes the second slot `rootfs_1` (mtd19) and two U‑Boot flags. Never write `0:sbl1`, `0:mibib`, `0:bootconfig*`, `0:qsee*`, `0:devcfg*`, `0:cdt*`, `0:appsbl*`, `0:art`, `0:training` or `bdata`.

## Source layout

| Path | What |
|---|---|
| `target/linux/qualcommax/dts/ipq5018-rd28-nss.dts` | Device tree (NSS tree) |
| `target/linux/qualcommax/dts/ipq5018-rd28.dts` | Device tree (plain OpenWrt `main`, no NSS) |
| `scripts/apply-rd28.py` | Adds the RD28 to an OpenWrt / NSS‑EDMA tree (image, network, calibration, upgrade guard) |
| `scripts/make-board2.py` | Builds `board-2.bin` from the stock board data files (BDF 2.5 → 2.7 layout) |
| `patches/` | ath11k, YT9215S (802.1Q tagger for NSS, CPU‑link trunk) and NSS patches |
| `files/` | First‑boot defaults and RD28 tools (`rd28-diag`, `rd28-memsnap`, `rd28-wan`, `rd28-irqwatch`, …) |
| `files/www/…/view/rd28/home.js`, `files/usr/libexec/rpcd/rd28` | "Mi red" home page and its backend |
| `.github/workflows/build-rd28-nss.yml` | Reproducible CI build, pinned trees and feeds |

Branches:
- **`claude/rd28-nss`:** NSS build, recommended. Based on [kuncy7/openwrt-nss-edma](https://github.com/kuncy7/openwrt-nss-edma).
- **`claude/rd28-mainline`:** plain OpenWrt `main`, no NSS.

## Building

Push to the branch, or run the *Build RD28-NSS* workflow manually; the images appear as workflow artifacts. A local build mirrors the same steps: pinned NSS‑EDMA tree, then `apply-rd28.py`, then `config/rd28-nss*.diffconfig`. It takes about 18 min on a 20‑thread PC.

## Credits

- [OpenWrt](https://openwrt.org).
- [kuncy7/openwrt-nss-edma](https://github.com/kuncy7/openwrt-nss-edma) and [nss-packages](https://github.com/kuncy7/nss-packages) (IPQ50xx NSS).
- The upstream Linux `yt921x` DSA driver.
- The ath11k RX-fix and low-memory patch authors on linux-wireless.
- The original RD28 port attempt by [n80406763-tech](https://github.com/n80406763-tech/openwrt-rd28-Underdevelopment).

No warranty. You flash at your own risk.
