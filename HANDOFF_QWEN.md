# HANDOFF para Qwen — Xiaomi RD28 (AX3000 NE) / OpenWrt r6

**Desarrollo y compilación:** Claude (rama `claude/rd28-mainline`). **Pruebas físicas:** Qwen.

> **Estado tras r5 (verificado por Qwen el 14/12):**
> - r5 arranca desde `rootfs_1` con `flag_last_success=1`.
> - Funcionan Ethernet (`eth0` + YT9215 `lan1`–`lan5`), SSH, LuCI y Linux 6.18.67 arm64.
> - No hay arranque seguro (`authenticate=0`).
> - El Wi‑Fi caía porque los BDF eran de layout 2.5.
>
> r6 corrige el Wi‑Fi, el arranque permanente y la IP. **Nada de r6 se ha probado aún en el router.**

## Release a probar: `rd28-20261214-r6`

https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/tag/rd28-20261214-r6

| Archivo | Uso | SHA256 |
|---|---|---|
| [`…-initramfs-uImage.itb`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r6/openwrt-qualcommax-ipq50xx-xiaomi_rd28-initramfs-uImage.itb) | TFTP (solo con UART) | `6de60a7dc3a68e7bd72a59b35200bec6a4ce19a23dc90d7f14e9a87bdfce1849` |
| [`…-initramfs-factory.ubi`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r6/openwrt-qualcommax-ipq50xx-xiaomi_rd28-initramfs-factory.ubi) | Prueba en RAM desde `rootfs_1` (sección 2) | `b72b95b3c1a183f912b11ce100bba342b80134bcc292df59e010f348ba42287a` |
| [`…-squashfs-sysupgrade.bin`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r6/openwrt-qualcommax-ipq50xx-xiaomi_rd28-squashfs-sysupgrade.bin) | Instalación permanente desde la RAM (sección 3) | `523d815945ce9a6510595c56895bf204ad854bb270e018a82d4fe9c4f417bb32` |
| [`…-squashfs-factory.ubi`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r6/openwrt-qualcommax-ipq50xx-xiaomi_rd28-squashfs-factory.ubi) | Alternativa: `ubiformat` directo de `rootfs_1` desde stock | `120fb1368acd33e4d3239012c429ccc3cf3dcf81f85ef440669da2a8e4ad1628` |

- **Revisiones:** OpenWrt `c3911edfb70a827f6bd136573628031ef2217b5d` (6.18.67); packages `2cdd2134…`; luci `87d7143d…`. Workflow run 49226260040; [registro completo](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r6/build.log.xz).
- **Verificado por el CI dentro de la imagen:**
  - los 8 BDF (`board-2.bin`/`board.bin` de IPQ5018, QCN6122 y candidatos c1/c2) con esquema 0x45c = 00 y XOR16 = 0xFFFF, idénticos a los generados;
  - driver YT92xx en el kernel;
  - IP 192.168.50.1 en `99-lan-ip` y en el failsafe;
  - protección de ranura presente, sin borrado de volúmenes de stock.

## 0. Reglas

1. **No escribas nunca** en `0:sbl1`, `0:mibib`, `0:bootconfig*`, `0:qsee*`, `0:devcfg*`, `0:cdt*`, `0:appsbl*`, `0:art`, `0:training`, `bdata`. Solo se escriben `rootfs_1` (mtd19) y el entorno de U-Boot.
2. **El selector de ranura es `flag_last_success`** (U-Boot lo lee como `os_idx`): `0` = `rootfs` (stock), `1` = `rootfs_1` (OpenWrt). `flag_boot_rootfs` **no** elige ranura; U-Boot lo sobrescribe con la ranura que arrancó. (El HANDOFF de r4/r5 estaba mal en este punto.)
3. Entorno de U-Boot de **copia única** (`0:appsblenv`, 0x10000): escríbelo con alimentación estable y solo lo necesario.
4. **IP por defecto de r6: 192.168.50.1** (LAN y failsafe). El PC, en 192.168.50.x.
5. **Privacidad:** no publiques ART, `bdata`, el entorno de U-Boot, MAC, número de serie, `rand_key` ni contraseñas Wi‑Fi.
6. Contraseña root del router: cámbiala (quedó en el historial público).
7. Shell inversa / "stager" del firmware de stock: elimínala al terminar las pruebas.

## 1. Qué cambia en r6

| Tema | r5 | r6 |
|---|---|---|
| BDF 2,4 GHz (IPQ5018) | Stock 2.5 sin convertir | Convertido a 2.7: solo byte de esquema 0x45c 03→00 y checksum 0x0A. Es la misma regla que la herramienta de ADCDS, y reproduce byte a byte el PR #161 a partir del stock del RD03v2 |
| BDF 5 GHz (QCN6122) | Stock 2.5 sin convertir | **c1** (por defecto): esquema y checksum. Las filas de potencia del RD28 **ya** tienen las 14 columnas, así que no se toca ningún valor de potencia. **c2** (alternativa): c1 más los huecos de la tabla de 0x2760 rellenados con valores propios del RD28 (máximo de stock respetado) |
| Calibración individual | ART | ART (sin cambios; nunca se publica) |
| Arranque permanente | `sysupgrade` bloqueado en initramfs | `sysupgrade` permitido si la ranura de destino **no** contiene el `ubi_rootfs` de stock; nunca borra volúmenes de stock |
| Ranura A/B | Nada marcaba el arranque como correcto | `rd28-bootcheck` (START=99) hace lo mismo que el `boot_check` de stock: `flag_boot_success=1`, contadores `flag_try_*` a 0 y, ya instalado, `flag_last_success` = ranura arrancada |
| IP | 192.168.1.1 | **192.168.50.1** (LAN por defecto y failsafe) |

## 2. Prueba en RAM de r6 (sin instalación permanente)

Igual que con r5, pero con la imagen r6:

```sh
# En stock (ranura rootfs activa, flag_last_success=0):
ubiformat /dev/mtd19 -y -f /tmp/openwrt-qualcommax-ipq50xx-xiaomi_rd28-initramfs-factory.ubi
nvram set flag_last_success=1
nvram set flag_boot_rootfs=1
nvram commit
reboot
```

Acceso: `ssh root@192.168.50.1`. En initramfs **todos** los puertos están en la LAN.

### 2.1 Wi‑Fi: comprobación segura antes de emitir

```sh
dmesg | grep -iE "ath11k|q6|err_smem|ANTENNA|board"
rd28-bdf status
iw phy | grep -E "Wiphy|MHz.*dBm"      # potencias máximas por canal ANTES de activar ningún AP
iw reg get
free; cat /proc/meminfo | head -5     # memoria con las dos radios levantadas
```

- **Si no hay `err_smem_ver` y aparecen dos `phy`:** el BDF c1 funciona. Compara las potencias de `iw phy` con las de stock (`iwconfig`/`wlanconfig` en stock). Solo si son coherentes, activa el Wi‑Fi en LuCI (país `BO` ya configurado) y prueba los canales 1/6/11 y 36/149/157/161/165.
- **Si vuelve `err_smem_ver` o `ANTENNACHAIN_AXIS_Z`:** anota de qué radio (`wlan0`/`wlan1`) y prueba c2. En initramfs los cambios se pierden al reiniciar, así que la prueba de c2 se hace mejor tras la instalación permanente (sección 3), con `rd28-bdf c2 && reboot`.
- Entrega el `dmesg` completo en cualquier caso.

### 2.2 Memoria (evaluación de smallbuffers)

Con las dos radios levantadas y un cliente conectado a cada banda, entrega:
- `free`;
- `MemAvailable`;
- `cat /proc/slabinfo | sort -k3 -n | tail -15` (si existe).

**Umbral:** si `MemAvailable` baja de 25 MB en la instalación permanente, o aparece `Out of memory`, r7 aplicará el modo de memoria 2 y/o buffers reducidos.

## 3. Instalación permanente (pivote + sysupgrade, como ADCDS)

Requisitos: la sección 2 arrancó bien desde `rootfs_1`, y `cat /proc/cmdline` contiene `ubi.mtd=rootfs_1`.

```sh
# Desde el initramfs r6 en RAM (rootfs_1 contiene solo el volumen "kernel"):
cd /tmp && wget/scp ... openwrt-qualcommax-ipq50xx-xiaomi_rd28-squashfs-sysupgrade.bin
sha256sum openwrt-*-squashfs-sysupgrade.bin           # comparar con la release
sysupgrade -T openwrt-*-squashfs-sysupgrade.bin        # debe pasar sin errores
sysupgrade -n -v openwrt-*-squashfs-sysupgrade.bin
```

- La protección de r6 **rechaza** el sysupgrade si la ranura de `ubi.mtd=` contiene `ubi_rootfs` (stock) o no está adjunta. **No uses `-F`.**
- Tras el reinicio, U-Boot sigue con `flag_last_success=1` → `rootfs_1` → OpenWrt squashfs.
- Comprueba:
  - `cat /proc/cmdline`: `ubi.mtd=rootfs_1 … root=/dev/ubiblock0_1`;
  - `mount | grep -E " / |overlay"`;
  - `ubinfo -a`: volúmenes `kernel`, `rootfs`, `rootfs_data`;
  - `logread | grep rd28-bootcheck`;
  - `fw_printenv | grep flag_`.
- **Persistencia:** 5 `reboot` y 3 ciclos de apagado. En cada uno anota `ubi.mtd=` y `fw_printenv | grep flag_`. Debe seguir en `rootfs_1` con `flag_boot_success=1` y los contadores a 0.

## 4. Recuperación

1. **Desde OpenWrt a stock:** `fw_setenv flag_last_success 0 && fw_setenv flag_boot_rootfs 0 && reboot`.
2. **Si OpenWrt no llega a marcar el arranque:** el U-Boot de stock cuenta el fallo y vuelve a `rootfs`. Es el mecanismo "Boot failure detected", ya demostrado el 13/12.
3. **Restaurar `rootfs_1`** desde la copia verificada `rootfs_1_mtd19.bin`, desde stock: `ubiformat /dev/mtd19 -y -f rootfs_1_mtd19.bin`.
4. **Recuperación oficial de Xiaomi:** `miwifi_rd28_firmware_320ae_1.0.153_INT.bin` (ya verificada).

## 5. Pruebas funcionales (instalación permanente)

- [ ] LuCI en español en http://192.168.50.1; DHCP 192.168.50.100–249; DNS
- [ ] WAN en `eth0` (DHCP y PPPoE); mapa de jacks: qué jack es `eth0` y cuáles `lanX`
- [ ] Cortafuegos y redirección de un puerto
- [ ] WireGuard (`wg0`) con un cliente
- [ ] Wi‑Fi 2,4 y 5 GHz: asociación, rendimiento, `iw reg get` = BO, canales 149–165
- [ ] Persistencia de configuración y de ranura (sección 3)
- [ ] `apk update` e instalación de un paquete
- [ ] LED (azul en marcha, naranja al arrancar); polaridad

## 6. Qué devolver (en local)

1. `dmesg` y `logread` completos de la sección 2 y de la 3.
2. `iw phy`, `iw reg get`, potencias de stock para comparar, memoria (2.2) y `rd28-bdf status`.
3. Las salidas de `fw_printenv | grep flag_` de cada reinicio de la prueba de persistencia.
