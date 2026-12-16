# OpenWrt for the Xiaomi Mesh System AX3000 NE (RD28)

Unofficial OpenWrt port for the **Xiaomi RD28** (IPQ5018 + QCN6122 Wi‑Fi 6, YT9215S switch, 256 MB RAM), with **Qualcomm NSS hardware offload**.

**➡ The working port lives on branch [`claude/rd28-nss`](../../tree/claude/rd28-nss)** (README, install guide, sources, CI). Images are on the [Releases](../../releases) page.

- **Latest:** [r11.3-rc1](../../releases/tag/rd28nss-20261216-r11.3-rc1). Wi‑Fi 6 on an 800/400 Mb/s line: **608 Mb/s down / 407 Mb/s up**; NSS offload for Ethernet and Wi‑Fi; the stock firmware stays in the second slot.
- **Install guide:** [docs/INSTALL.md](../../blob/claude/rd28-nss/docs/INSTALL.md).
- **Branch [`claude/rd28-mainline`](../../tree/claude/rd28-mainline):** plain OpenWrt `main` without NSS.

The files in this `main` branch are the **original port attempt and are not used anymore**. Their device tree, network setup and flashing script were wrong for this hardware, and `flash_rd28.py` clears the U‑Boot fail counters. Do not use them; follow the install guide instead.

No warranty: you flash at your own risk.
