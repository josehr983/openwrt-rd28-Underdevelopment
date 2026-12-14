# HANDOFF para Qwen — Xiaomi RD28 / OpenWrt r9 (compilación de MEDIDA)

**Desarrollo:** Claude (rama `claude/rd28-mainline`). **Pruebas físicas:** Qwen.

> **Estado:**
> - r7 `lowmem` funcionó: dos radios, HE80 MCS11, enlace de 1200,9 Mbps.
> - Quedan tres problemas: throughput de 35–36 Mbps, `MemAvailable` que cae por debajo de 10 MB y softirq concentrado en la CPU0.
> - **No uses r8.** El diagnóstico en vivo de r7 (informe, R9) demostró que `eth0` no es una boca: el GE PHY va soldado al PHY4 del switch, y r5–r8 lo metían en el bridge (bucle contenido por STP) o lo usaban como WAN, lo que dejaba la WAN dentro de la LAN.
> - r9 = r8 con el mapa de puertos corregido: **4 bocas `lan1` (arriba) … `lan4` (abajo), todas LAN, sin WAN por defecto**.
> - r9 trae la instalación permanente de `base` y **una variante por cada posible mejora**, para medirlas por separado contra `base`.
> - El análisis está en `docs/INFORME_COMPATIBILIDAD.md`, secciones R9 y R8. Medido en vivo: ~21,5 MB de la caída de `MemAvailable` eran la reserva de `min_free_kbytes`, y los pools DMA suman 8 MiB. **Ningún ahorro de las variantes está medido todavía.**

## Release a probar: `rd28-20261214-r9`

https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/tag/rd28-20261214-r9

| Archivo | Uso | SHA256 |
|---|---|---|
| [`…-base-initramfs-factory.ubi`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r9/openwrt-qualcommax-ipq50xx-xiaomi_rd28-base-initramfs-factory.ubi) | **Paso A** (RAM, desde stock) | `682e9288d2bf422aafa2d4b746def7cb59240146afdb80de0ffb19ae2c865bed` |
| [`…-base-squashfs-sysupgrade.bin`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r9/openwrt-qualcommax-ipq50xx-xiaomi_rd28-base-squashfs-sysupgrade.bin) | **Paso B** (instalación permanente) | `255c2dbf97856e19799483b5487c40be8f6a1e92119f2bcb446393132303695d` |
| [`…-rxfix-squashfs-sysupgrade.bin`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r9/openwrt-qualcommax-ipq50xx-xiaomi_rd28-rxfix-squashfs-sysupgrade.bin) | Paso D | `16164bf06009536adcc21b257ad45c5f68f5beb3a1ee9336054451f2ece21e5f` |
| [`…-cpool2m-squashfs-sysupgrade.bin`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r9/openwrt-qualcommax-ipq50xx-xiaomi_rd28-cpool2m-squashfs-sysupgrade.bin) | Paso D | `229b1ff336dfbd0217050e602d33c75080eb2953fa27e37cc9e4dba3f574865b` |
| [`…-cpool512k-squashfs-sysupgrade.bin`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r9/openwrt-qualcommax-ipq50xx-xiaomi_rd28-cpool512k-squashfs-sysupgrade.bin) | Paso D | `c75a4e6d69a0c291168ae0cfb92a43c48657be4430b48ac58feb5f4d07a72f14` |
| [`…-tz4m-squashfs-sysupgrade.bin`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r9/openwrt-qualcommax-ipq50xx-xiaomi_rd28-tz4m-squashfs-sysupgrade.bin) | Paso D | `5e444dd052ab7f3a4c86a7c6fc911502f60c6bde9b0778a15f6de6cbe21a807c` |
| [`…-fwmode2-squashfs-sysupgrade.bin`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r9/openwrt-qualcommax-ipq50xx-xiaomi_rd28-fwmode2-squashfs-sysupgrade.bin) | Paso D | `2629f9e1d163f60a4c16111560b611c50223ff09b35fb82d89958db0e1b606e2` |
| [`…-monlazy-squashfs-sysupgrade.bin`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r9/openwrt-qualcommax-ipq50xx-xiaomi_rd28-monlazy-squashfs-sysupgrade.bin) | Paso D | `0344b650633477a0606474fdba4a6e1943384a3bc4715fb181b1a0ce5266172d` |
| [`…-pageowner-squashfs-sysupgrade.bin`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r9/openwrt-qualcommax-ipq50xx-xiaomi_rd28-pageowner-squashfs-sysupgrade.bin) | Paso D | `e6a03e5f0f7c2f62db61d7435d8bbc0f95a0140e52fba9cd06324db6de97b040` |

- Cada variante también trae `initramfs-factory.ubi` e `initramfs-uImage.itb` (TFTP con UART). Sus hashes están en `sha256sums-<variante>.txt` de la release.
- **Revisiones:** OpenWrt `c3911edfb70a827f6bd136573628031ef2217b5d` (6.18.67); packages `2cdd2134…`; luci `87d7143d…`. Workflow run 49307184666.
- **Verificado por el CI en las 8 variantes:**
  - mapa de puertos r9 (sin `lan5` ni puerto 4 del switch, con el preset de cable corto del GE PHY, `board.d` con `lan1`–`lan4` y `eth0` fuera del bridge);
  - los 8 BDF 2.7 y la protección de ranura;
  - ath11k sin autoload;
  - el cambio de cada variante presente solo en ella.

## 0. Reglas (sin cambios)

1. **No escribas nunca** en `0:sbl1`, `0:mibib`, `0:bootconfig*`, `0:qsee*`, `0:devcfg*`, `0:cdt*`, `0:appsbl*`, `0:art`, `0:training`, `bdata`. Solo se escriben `rootfs_1` (mtd19) y el entorno de U-Boot.
2. **El selector de ranura es `flag_last_success`**: `0` = `rootfs` (stock), `1` = `rootfs_1` (OpenWrt). La ranura stock queda intacta.
3. IP: **192.168.50.1** (LAN y failsafe).
4. **Privacidad:** no publiques ART, `bdata`, el entorno, MAC, número de serie, `rand_key` ni contraseñas Wi‑Fi. Todos los resultados se entregan **en local**.
5. Antes de activar un AP, compara las potencias de `iw phy` con las de stock; el país es `BO`.

## 1. Qué trae r8

| | Detalle |
|---|---|
| `base` | r7 `lowmem` (ath11k sin autoload, pstore/ramoops, `earlycon`, anillos DP lowmem) más lo siguiente |
| Wi‑Fi tardío | `/etc/init.d/rd28-wifi` carga ath11k **30 s después del arranque**, solo en el sistema instalado. Antes de cargar escribe `/etc/rd28-wifi-latch` en flash y lo borra cuando las dos radios llevan 60 s vivas. Si el equipo cae durante la carga, el siguiente arranque **omite** el Wi‑Fi y Ethernet/SSH/LuCI siguen accesibles. `rm /etc/rd28-wifi-latch` reintenta; `touch /etc/rd28-wifi-manual` lo desactiva. En initramfs **no** carga solo |
| Puertos (r9) | `lan1` = boca 1 (arriba) … `lan4` = boca 4 (abajo), todas en `br-lan`. `eth0` no está en ningún bridge |
| Medida | `rd28-memsnap <etiqueta>`, `rd28-irqwatch <s>`, `rd28-minfree-ab`, `rd28-irqaffinity show/split/reset` (solo en ejecución; no se aplica por defecto); en el PC, `scripts/page-owner-summary.py` |
| Diagnóstico | `rd28-diag` añade el estado del cerrojo, los pools DMA y la comprobación de LuCI. El **403 de LuCI sin sesión es normal**: lleva la cabecera `X-LuCI-Login-Required: yes` y el formulario de login |
| Paquetes | `iperf3`, `ethtool`, `etherwake` + `luci-app-wol` (es) y `kmod-tun`. Tailscale **no** está incluido: no cabe en RAM hasta resolver la memoria |

Cada variante es `base` + **un** cambio:

| Variante | Cambio |
|---|---|
| `rxfix` | 11 correcciones RX de ath11k, entre ellas dos fugas de búferes RX |
| `monlazy` | Búferes de monitor RXDMA asignados solo al usar el modo monitor |
| `cpool2m` | Parche 0828: el cargador del Q6 deja de usar el pool DMA atómico |
| `cpool512k` | 0828 + `coherent_pool=512K` |
| `tz4m` | Reserva de TrustZone de 4 MiB, como en el DT de stock (OpenWrt usa 2 MiB) |
| `fwmode2` | Modo de memoria 2 del firmware Wi‑Fi, como en stock |
| `pageowner` | Rastreo de propietario de cada página y `/proc/slabinfo`, para buscar la memoria que falta. Cuesta RAM; no compares sus cifras absolutas |

## 2. Procedimiento

### Paso A — `base` en RAM (comprobación rápida, desde stock)

```sh
ubiformat /dev/mtd19 -y -f /tmp/openwrt-qualcommax-ipq50xx-xiaomi_rd28-base-initramfs-factory.ubi
nvram set flag_last_success=1; nvram set flag_boot_rootfs=1; nvram commit; reboot
```

```sh
ssh root@192.168.50.1 rd28-diag > A-diag.txt
ssh root@192.168.50.1 'rd28-wifi-load' > A-wifi.txt
```

Esperado: lo mismo que r7 `lowmem` (dos `phy`). Si falla, para aquí y entrega `A-*.txt`.

**Mapa de bocas.** La boca 1 está confirmada: numeración de la carcasa, junto a RESET, = `lan1`. Comprueba las otras tres:
1. Mueve el cable a las bocas 2, 3 y 4.
2. En cada una, ejecuta `ssh root@192.168.50.1 'for i in lan1 lan2 lan3 lan4; do echo $i $(cat /sys/class/net/$i/carrier); done'`. Debe enlazar `lan2`, `lan3` y `lan4` respectivamente.
3. Si alguna no coincide, avisa antes del paso B.

### Paso B — instalación permanente de `base` (squashfs en `rootfs_1`)

Desde el initramfs del paso A, que arrancó desde `rootfs_1`:

```sh
cat /proc/cmdline | grep -o 'ubi.mtd=[^ ]*'           # debe ser ubi.mtd=rootfs_1
cd /tmp   # copia aquí ...-base-squashfs-sysupgrade.bin (scp)
sha256sum openwrt-*-base-squashfs-sysupgrade.bin      # comparar con la tabla
sysupgrade -T openwrt-*-base-squashfs-sysupgrade.bin  # debe pasar
sysupgrade -n -v openwrt-*-base-squashfs-sysupgrade.bin
```

- **No uses `-F`.** La protección rechaza el sysupgrade si la ranura de destino contiene `ubi_rootfs` (stock) o no está adjunta.
- Tras el reinicio:
  - `cat /proc/cmdline` debe tener `ubi.mtd=rootfs_1 … root=/dev/ubiblock0_1`;
  - `mount | grep -E " / |overlay"`;
  - `ubinfo -a` debe listar los volúmenes `kernel`, `rootfs` y `rootfs_data`;
  - `fw_printenv | grep flag_` debe dar `flag_last_success=1`, `flag_boot_success=1` y los contadores a 0.
- **Wi‑Fi automático:** unos 30 s después del arranque.
  - `logread | grep rd28-wifi` debe terminar en `radios up` y `latch removed`.
  - Si aparece `previous Wi-Fi load did not finish`, el cerrojo funcionó: entrega `rd28-diag`.
- **Persistencia:** 5 `reboot` y 3 ciclos de apagado. En cada uno anota `ubi.mtd=` y `fw_printenv | grep flag_`.
- **WAN** (r9 no la crea): para usar la boca 1 como WAN, desde el PC en otra boca:

```sh
uci set network.@device[0].ports='lan2 lan3 lan4'   # comprueba antes que @device[0] es br-lan
uci set network.wan=interface; uci set network.wan.device='lan1'; uci set network.wan.proto='dhcp'
uci set network.wan6=interface; uci set network.wan6.device='lan1'; uci set network.wan6.proto='dhcpv6'
uci add_list firewall.@zone[1].network='wan'; uci add_list firewall.@zone[1].network='wan6'   # zona wan
uci commit; reload_config
```

  - Comprueba que `firewall.@zone[1]` es la zona `wan` (`uci show firewall | grep name`).
  - Hazlo solo después de verificar el mapa de bocas.

### Paso C — medidas de `base` instalado (referencia de todas las comparaciones)

Con los AP configurados como en r7 (canal 149, HE80, BO) y **un** cliente conectado, siempre igual:

```sh
ssh root@192.168.50.1 'rd28-memsnap base-5min'  > C-base-5min.txt    # 5 min tras el arranque
ssh root@192.168.50.1 'rd28-minfree-ab'          > C-base-minfree.txt
ssh root@192.168.50.1 'rd28-memsnap base-1h'    > C-base-1h.txt
ssh root@192.168.50.1 'rd28-memsnap base-6h'    > C-base-6h.txt      # si es posible
```

**Throughput.** Mide cada caso por separado y lanza `rd28-irqwatch 30` justo antes de cada uno:
1. PC en la boca **WAN** (la asignada, p. ej. `lan1`) ↔ PC en otra boca LAN, `iperf3 -t 30`, ida y vuelta (`-R`). Es el caso enrutado que pasa por la CPU (dos veces por `eth1`); LAN↔LAN lo conmuta el switch sin CPU.
2. Cliente Wi‑Fi 5 GHz ↔ PC en LAN, `iperf3 -t 30 -P 4`, ida y vuelta.
3. Lo mismo con el router como extremo (`iperf3 -s` en el router), solo como referencia de CPU.

```sh
ssh root@192.168.50.1 'rd28-irqwatch 30' > C-irq-wifi-up.txt   # e iperf3 en paralelo
```

**IRQ (A/B en tiempo de ejecución, sin reinstalar).** En r7 todas las IRQ caían en la CPU0.
1. Repite la prueba 2 (Wi‑Fi 5 GHz) tras `ssh root@192.168.50.1 rd28-irqaffinity split` y nombra los archivos `C-split-…`.
2. Termina con `rd28-irqaffinity reset`.

**`min_free_kbytes` (prueba larga, opcional).** `sysctl -w vm.min_free_kbytes=4096` y luego `rd28-memsnap` a 1 h y 6 h con tráfico.
- Vigila `dmesg | grep -i "allocation failure"`.
- No lo hagas persistente.

### Paso D — variantes (cambiando solo `rootfs_1`)

Para cada variante, en este orden: `rxfix`, `cpool2m`, `cpool512k`, `tz4m`, `fwmode2`, `monlazy`.

```sh
sysupgrade -n -v /tmp/openwrt-qualcommax-ipq50xx-xiaomi_rd28-<variante>-squashfs-sysupgrade.bin
```

- Repite el paso C con la misma configuración (`-n` la borra; vuelve a configurar los AP igual) y nombra los archivos `D-<variante>-…`.
- `cpool512k` solo si `cpool2m` cargó las dos radios. Si en cualquiera de las dos el Q6 da `Error in dma alloc` o falla la carga, entrega `rd28-diag`.
- Si una variante no arranca, U-Boot volverá a stock tras varios intentos. Desde stock, repite el paso A y después el B con `base`.
- **`pageowner`** (al final):

```sh
ssh root@192.168.50.1 'mount -t debugfs debugfs /sys/kernel/debug 2>/dev/null; cat /sys/kernel/debug/page_owner' | gzip > D-po-5min.txt.gz
ssh root@192.168.50.1 'mount -t debugfs debugfs /sys/kernel/debug 2>/dev/null; cat /sys/kernel/debug/page_owner' | gzip > D-po-1h.txt.gz
python3 scripts/page-owner-summary.py D-po-5min.txt.gz D-po-1h.txt.gz > D-po-growth.txt
```

### Paso E — dejar el equipo

Reinstala la mejor variante (o `base`) con `sysupgrade -n`. Para volver a stock: `fw_setenv flag_last_success 0 && fw_setenv flag_boot_rootfs 0 && reboot`.

## 3. UART

Igual que en r7: 3,3 V TTL a 115200 8N1, solo GND/TX/RX y nunca VCC. Abrir el equipo solo con autorización del usuario.

## 4. Qué devolver (en local)

El mapa de bocas, todos los `A-*`, `C-*` y `D-*`, `rd28-diag` de cualquier fallo y los volcados de pstore (`/tmp/rd28-pstore/*`). Indica para cada medida la hora, el número de clientes y el canal.
