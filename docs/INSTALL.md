# Installing OpenWrt on the Xiaomi RD28 (AX3000 NE)

This keeps the stock firmware. The RD28 has two firmware slots, and OpenWrt goes into the second one.

| Slot | MTD | Contents |
|---|---|---|
| `rootfs` | mtd18 | Stock Xiaomi firmware (left untouched) |
| `rootfs_1` | mtd19 | OpenWrt |

The Xiaomi U‑Boot picks the slot from the variable `flag_last_success` (`0` = stock, `1` = OpenWrt). If a slot fails to boot several times in a row, U‑Boot falls back to the other slot.

**Only `rootfs_1` and the U‑Boot flags are ever written.** Never touch `0:sbl1`, `0:mibib`, `0:bootconfig*`, `0:qsee*`, `0:devcfg*`, `0:cdt*`, `0:appsbl*`, `0:art` (radio calibration, unique per unit), `0:training` or `bdata`.

## 0. Requirements

- Root SSH on the **stock** firmware. The stock firmware does not enable it by default; use a method known to work for this model.
- A PC with an Ethernet cable on jack 1 (next to RESET).
- The files from the release, with their SHA‑256 checked.

## 1. Back up (from stock)

```sh
cat /proc/mtd            # rootfs = mtd18 and rootfs_1 = mtd19, both 0x1e00000
for n in $(seq 0 25); do [ -e /dev/mtd$n ] && dd if=/dev/mtd$n of=/tmp/mtd$n.bin 2>/dev/null && echo mtd$n; done
```

Copy the dumps to your PC and keep them **private**. `0:art`, `bdata` and the U‑Boot environment contain your unit's calibration, MAC addresses and serial number. If `/tmp` is too small, dump and copy one partition at a time.

## 2. Boot OpenWrt from RAM (from stock)

Copy `openwrt-…-xiaomi_rd28-nss3-initramfs-factory.ubi` to `/tmp` on the router, then:

```sh
sha256sum /tmp/openwrt-*-nss3-initramfs-factory.ubi      # compare with the release
ubiformat /dev/mtd19 -y -f /tmp/openwrt-*-nss3-initramfs-factory.ubi
nvram set flag_last_success=1
nvram set flag_boot_rootfs=1
nvram commit
reboot
```

OpenWrt comes up at **192.168.50.1** (all four jacks are LAN, with DHCP).

```sh
ssh root@192.168.50.1
```

No password is set yet: set one with `passwd`. Check that `cat /proc/cmdline` contains `ubi.mtd=rootfs_1`.

## 3. Permanent install (from the OpenWrt RAM image)

```sh
# on the PC
scp -O openwrt-*-nss3-squashfs-sysupgrade.bin root@192.168.50.1:/tmp/
# on the router: run it in the foreground, do not background it
sha256sum /tmp/openwrt-*-nss3-squashfs-sysupgrade.bin
sysupgrade -T /tmp/openwrt-*-nss3-squashfs-sysupgrade.bin && sysupgrade -n -v /tmp/openwrt-*-nss3-squashfs-sysupgrade.bin
```

- The RD28 upgrade script **refuses** to write a slot that holds the stock `ubi_rootfs` volume. Do not use `-F`.
- After the reboot, `rd28-bootcheck` marks the boot as good for U‑Boot.
- The Wi‑Fi driver loads about 30 s after boot.

## 4. First settings

- `passwd` (LuCI and SSH only listen on the LAN).
- LuCI: `https://192.168.50.1` (self‑signed certificate).
- Wi‑Fi country: the image defaults to Bolivia (`BO`). Set your own country in LuCI → Network → Wireless.
- **Router mode:** give one jack the WAN role:
  - `rd28-wan set lan1 dhcp` (or `pppoe`, then set the username/password in LuCI);
  - run it from a PC on *another* jack;
  - `rd28-wan off` undoes it.
- **Access point mode:** leave all jacks in the LAN, give `lan` a free address in your main network and disable its DHCP server.

## 5. Upgrading later

From OpenWrt:

```sh
sysupgrade -b /tmp/backup.tgz
sysupgrade -T -f /tmp/backup.tgz /tmp/new.bin && exec sysupgrade -f /tmp/backup.tgz /tmp/new.bin
```

Run it in the foreground. Do not turn Wi‑Fi off first, and do not run it in the background from an SSH session: a backgrounded upgrade can hang after the network stops. If that happens, the old firmware is still intact; press RESET to reboot.

## 6. Back to stock / recovery

- **From OpenWrt:**
  ```sh
  fw_setenv flag_last_success 0
  fw_setenv flag_boot_rootfs 0
  reboot
  ```
- **OpenWrt unreachable but booting:** power the router on, and when the LED starts blinking press RESET briefly a few times. That enters failsafe at 192.168.50.1 (static IP on your PC).
- **OpenWrt not booting:** U‑Boot falls back to stock after several failed boots. If needed, power‑cycle it a few times while OpenWrt is still starting.
- **Last resort:** serial console (3.3 V TTL, 115200 8N1; GND/TX/RX only, never VCC) and TFTP boot of `*-initramfs-uImage.itb`.

## Tools in the image

| Command | Purpose |
|---|---|
| `rd28-diag` | Boot, memory, Wi‑Fi latch, NSS and pstore summary (attach it to bug reports, removing MACs) |
| `rd28-memsnap`, `rd28-memlog` | Memory snapshots and a 10‑minute log |
| `rd28-irqwatch N` | Per‑CPU IRQ/softirq load during a test |
| `rd28-wan` | Assign/remove the WAN jack |
| `rd28-bdf status` | Which 5 GHz board data file is active |
