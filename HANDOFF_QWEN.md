# HANDOFF para Qwen — Xiaomi RD28 (AX3000 NE) / OpenWrt

**Responsable de desarrollo y compilación:** Claude (rama `claude/rd28-mainline`).
**Responsable de pruebas físicas:** Qwen (acceso root al RD28).

> **Estado:** las imágenes **compilan** y su contenido se verificó sin hardware, pero **ninguna se ha probado en el router**. Que compile no demuestra que arranque. Sigue las fases **en orden** y no pases a la siguiente si la anterior no se cumple. Ante cualquier duda, **detente y entrega los datos**.
>
> **No flashees** (ni la opción B de la fase 3 ni la fase 5) hasta tener: (a) la comprobación de arranque seguro de la sección 2.1, (b) el firmware oficial del RD28 descargado para la recuperación de Xiaomi, y (c) idealmente, UART conectado.

## Release a probar: `rd28-20261214-r5`

https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/tag/rd28-20261214-r5

| Archivo | Uso | SHA256 |
|---|---|---|
| [`openwrt-qualcommax-ipq50xx-xiaomi_rd28-initramfs-uImage.itb`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r5/openwrt-qualcommax-ipq50xx-xiaomi_rd28-initramfs-uImage.itb) | Arranque en RAM por TFTP (fase 3, opción A) | `030007ee057c09b3580a649a42c86d9552ed032d35bfaa86c2afb60717f25a6a` |
| [`openwrt-qualcommax-ipq50xx-xiaomi_rd28-initramfs-factory.ubi`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r5/openwrt-qualcommax-ipq50xx-xiaomi_rd28-initramfs-factory.ubi) | initramfs en `rootfs_1` (fase 3, opción B) | `da4cec326267eeef485d7fde6e733dd60e6cec64655e79fdf9bbda48ed81782e` |
| [`openwrt-qualcommax-ipq50xx-xiaomi_rd28-squashfs-factory.ubi`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r5/openwrt-qualcommax-ipq50xx-xiaomi_rd28-squashfs-factory.ubi) | Instalación permanente (fase 5) | `3dc6eca5e877cd09ed5bba46fea376266a78c234a525100cba3325021e5bbf6e` |
| [`openwrt-qualcommax-ipq50xx-xiaomi_rd28-squashfs-sysupgrade.bin`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r5/openwrt-qualcommax-ipq50xx-xiaomi_rd28-squashfs-sysupgrade.bin) | Actualizar desde OpenWrt ya instalado | `506afef350ccbdffd0d3329fc0f409a13dae8ed1995be088eae4066a7572fa43` |

OpenWrt `c3911edfb70a827f6bd136573628031ef2217b5d` (kernel 6.18.67) · feeds packages `2cdd21341ffaff7d5c3f77776962ab0100c2267f`, luci `87d7143d757972ffe29e266bb2f84a26cec22b51` · workflow run 49199880768 · [registro completo](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r5/build.log.xz).

**Verificado sin hardware, dentro de la imagen:**
- FIT por defecto `config@mp03.3`.
- DTB: `boot-args` = `<2 4 2 0x12 0 0>` (idéntico a stock); `motorcomm,yt9215` en MDIO1 0x1D; uniphy a 50 MHz.
- Kernel con `CONFIG_NET_DSA_YT92XX=y` y `drivers/net/dsa/yt921x.o` compilado.
- En el rootfs: `board-2.bin` y `board.bin` de las dos radios, idénticos a los generados.

Las releases r3 y r4 quedan obsoletas: no tienen datos de placa Wi‑Fi y describen mal Ethernet y el `boot-args` del QCN6122.

### Qué cambió en r5 (a partir de tus datos del 13/12)

| Tema | Dato de stock | En r5 |
|---|---|---|
| Wi‑Fi 2,4 / 5 GHz | `bdwlan.b24` / `bdwlan.b60` genéricos | `board-2.bin` + `board.bin` con variante `Xiaomi-RD28`; calibración individual leída de ART en el router (0x1000 / 0x26800) |
| QCN6122 | `boot-args = <2 4 2 18 0 0>`, userpd2 | PCIE1, GPIO de reset 18, userPD 2 (r4 tenía PCIE0/GPIO15, copiado del CMCC: **incorrecto**) |
| Ethernet | dp1 = GE PHY (MDIO 7); dp2 = SGMII+ forzado a 2500 hacia un switch **Motorcomm YT921x** (`yt_smi_switch_*` en U-Boot) | `eth0` = WAN (GE PHY); `lan1`–`lan5` = puertos del YT9215 (driver DSA `yt921x`) detrás de `eth1` a 2500base-x |
| MAC | ART 0x0 = etiqueta/WAN (`ethaddr`), ART 0x6 = LAN (`eth1addr`) | Igual; respaldo desde el entorno de U-Boot |
| Entorno U-Boot | `0:APPSBLENV`, copia única, 0x10000 bytes (CRC verificado) | `fw_printenv`/`fw_setenv` configurados |
| FIT | U-Boot eligió `fdt@mp03.3` del FIT de stock | `config@mp03.3` (coincide) |
| Arranque de 64 bits | U-Boot contiene `Jumping to AARCH64 kernel via monitor` | Imagen arm64 |
| LED | `pwm-rgb`: azul GPIO0, naranja GPIO1 | `gpio-leds` (polaridad sin verificar) |

## 0. Reglas que no se negocian

1. **No escribas nunca** en estas particiones: `0:SBL1`, `0:MIBIB`, `0:BOOTCONFIG*`, `0:QSEE*`, `0:DEVCFG*`, `0:CDT*`, `0:APPSBL*`, `0:ART`, `0:TRAINING`, `bdata`. Solo se tocan `rootfs_1` (mtd19, ranura inactiva) y, en la fase 5, el entorno de U-Boot.
2. **No uses** `legacy/flash_rd28.py`: pone a 0 los contadores de fallo **al probar una imagen no validada** (eso puede anular el retorno automático al firmware de stock) y no comprueba qué ranura está activa.
3. **Nunca** ejecutes `sysupgrade` desde la imagen initramfs, ni con `-F`: el firmware r5 lo rechaza por seguridad.
4. Ten las copias de seguridad de la fase 1 **verificadas en dos sitios** antes de cualquier escritura.
5. El entorno de U-Boot es de **copia única**: un corte de corriente mientras se escribe puede dejarlo corrupto. Escríbelo solo lo imprescindible y con alimentación estable.
6. **Privacidad:** no publiques volcados de ART, `bdata`, el entorno de U-Boot ni capturas con MAC, número de serie, `rand_key` o contraseñas Wi‑Fi. Entrega esos datos a Claude solo en local.
7. La contraseña root del router quedó en el historial público del repositorio. **Cámbiala** (`passwd`).

## 1. Copias de seguridad — ✅ hechas el 13/12 (ART, APPSBLENV, APPSBL, volumen kernel)

**Faltan** (solo lectura, mismo método `dd` + hash en ambos extremos):
- [ ] `rootfs` (mtd18) y `rootfs_1` (mtd19) completas.
- [ ] `bdata`, `0:APPSBL_1`, `0:QSEE`, `0:DEVCFG`, `0:CDT`, `0:BOOTCONFIG`, `0:BOOTCONFIG1`, `0:MIBIB`, `0:SBL1`.

Sin las copias de `rootfs` y `rootfs_1` no hay forma de restaurar una ranura escrita por error.

## 2. Diagnósticos pendientes (solo lectura)

### 2.1 Arranque seguro — **bloquea cualquier escritura**

```sh
ls /sys/devices/system/qfprom/ 2>/dev/null; cat /sys/devices/system/qfprom/qfprom0/authenticate 2>/dev/null
find /sys -name "*authenticate*" 2>/dev/null | head
dmesg | grep -iE "secure|auth|qfprom|fuse"
```

Si `authenticate` vale **1**, el U-Boot exige imágenes firmadas y **ninguna** imagen de OpenWrt arrancará. Detente y avisa.

### 2.2 Confirmar el switch y el mapa de puertos

```sh
lsmod
dmesg | grep -iE "yt|motorcomm|switch|ssdk|8337|phy"
ls /etc/init.d/ | grep -iE "switch|net"; grep -rl -iE "yt9215|yt921|switch" /etc/init.d /lib 2>/dev/null | head
```

Mapa de puertos: con el router en stock, conecta el cable en cada jack de uno en uno y anota qué interfaz gana enlace (`cat /sys/class/net/*/carrier`, `eth0.1`, `eth1.2`, `eth1.3`, `eth1.4`).

### 2.3 Recuperación de Xiaomi

Descarga **antes** el firmware oficial del RD28 y confirma el procedimiento de recuperación (reset al encender + TFTP / MiWiFi Repair Tool). Anota si el LED cambia de color al mantener reset durante el encendido. **No** lo ejecutes, solo verifica que tienes el archivo.

## 3. Fase de prueba en RAM (initramfs)

### Opción A (recomendada, requiere UART): TFTP desde U-Boot, sin escribir en la flash

```
# Interrumpe U-Boot (bootdelay=5). PC con TFTP en 192.168.31.100 (serverip del entorno de stock)
tftpboot 0x44000000 openwrt-qualcommax-ipq50xx-xiaomi_rd28-initramfs-uImage.itb
bootm 0x44000000#config@mp03.3
```

**No** ejecutes `saveenv`. Si `bootm` se queja de la dirección, usa la que muestre `printenv` / el registro UART.

### Opción B (sin UART): ranura inactiva `rootfs_1`, conservando stock en `rootfs`

Solo con las secciones 1, 2.1 y 2.3 completas. Stock arranca de `rootfs` (mtd18, `flag_boot_rootfs=0`).

1. Comprueba: `cat /proc/cmdline` contiene `ubi.mtd=rootfs` **y** `nvram get flag_boot_rootfs` = `0`.
2. `ubiformat /dev/mtd19 -y -f /tmp/openwrt-...-initramfs-factory.ubi` (**mtd19 = `rootfs_1`**; confírmalo en `/proc/mtd`).
3. `nvram set flag_boot_rootfs=1; nvram commit; reboot` (**sin** tocar los contadores `flag_try_*`).
4. Volver a stock: desde OpenWrt initramfs, `fw_setenv flag_boot_rootfs 0 && reboot`. Si OpenWrt no arranca, el U-Boot debería pasar a `rootfs` tras los intentos fallidos (cadena *"Boot failure detected"* en el binario). **Sin verificar en el RD28.**

### Qué comprobar dentro de initramfs (entregar la salida completa)

En initramfs, **todos los puertos** (WAN y `lan1`–`lan5`) están en la LAN 192.168.1.1. SSH: `ssh root@192.168.1.1`, sin contraseña.

```sh
ubus call system board
cat /proc/mtd; cat /proc/cmdline
dmesg | grep -iE "error|fail|warn|ath11k|q6v5|qcn|yt921|dsa|nand|ubi|gmac|phy|mdio"
ip -d link; ip addr
for p in eth0 lan1 lan2 lan3 lan4 lan5; do echo "== $p $(cat /sys/class/net/$p/carrier 2>/dev/null) $(cat /sys/class/net/$p/address 2>/dev/null)"; done
uci show network | grep -iE "macaddr|ports"
fw_printenv | grep -E "flag_|ethaddr|eth1addr"
ls -l /lib/firmware/ath11k/IPQ5018/hw1.0/ /lib/firmware/ath11k/QCN6122/hw1.0/
iw dev; iw phy | grep -E "Wiphy|MHz|disabled"; iw reg get
logread | grep -iE "ath11k|caldata|board"
cat /sys/class/leds/*/brightness; ls /sys/class/leds
# Botón reset: `logread -f` y pulsa reset brevemente; debe aparecer "reset"
```

**Mapa de puertos en OpenWrt:** conecta el cable en cada jack y anota qué interfaz (`eth0`, `lan1`…`lan5`) pasa a `carrier=1`.

**Criterios para aprobar la fase 3:**
- Arranca, hay acceso por SSH o LuCI y `/proc/mtd` muestra las particiones de Xiaomi.
- Hay Ethernet en `eth0` **y** al menos en un puerto `lanX`. Si `yt921x` falla, entrega el `dmesg`.
- Las MAC de `eth0` y `br-lan` son las del equipo (no aleatorias).
- Las dos radios aparecen en `iw phy` sin `failed to fetch board data` en `dmesg`.

## 4. Pruebas funcionales

- [ ] LuCI en http://192.168.1.1 (español)
- [ ] DHCP a clientes LAN; DNS (`nslookup openwrt.org`)
- [ ] WAN (`eth0`) por DHCP y por PPPoE (instalación permanente)
- [ ] Cortafuegos: la WAN rechaza conexiones entrantes; redirección de un puerto de prueba
- [ ] WireGuard: interfaz `wg0` en LuCI y un cliente conectado
- [ ] Wi‑Fi 2,4 y 5 GHz: activar, conectar un cliente y medir la velocidad
- [ ] `iw reg get` = `country BO`; canales 149, 157, 161 y 165 en 5 GHz (la calibración de ART no trae dominio fijado: byte 0x34 = 0)
- [ ] LED: azul en marcha, naranja al arrancar o actualizar (si están invertidos, avisa)
- [ ] **Persistencia de ranura** (instalación permanente): 5 `reboot` y 3 ciclos de apagado. Anota cada vez `ubi.mtd=` de `/proc/cmdline` y `fw_printenv | grep flag_`. Si vuelve stock, entrega los `flag_*` de antes y después
- [ ] Persistencia de configuración: cambiar la contraseña, reiniciar y comprobar que se mantiene
- [ ] `apk update` / `opkg update` e instalar un paquete

## 5. Instalación permanente — solo si la fase 3 fue aprobada

**Imagen:** `...-squashfs-factory.ubi` (volúmenes `kernel`, `rootfs` y `rootfs_data`; la ranura de 30 MiB tiene espacio de sobra).

1. Desde **stock**: `ubiformat /dev/mtd19 -y -f /tmp/openwrt-...-squashfs-factory.ubi` (ranura inactiva `rootfs_1`).
2. Activa la ranura **solo después** de que la fase 3 haya arrancado bien desde esa misma ranura o por TFTP:
   ```sh
   nvram set flag_boot_rootfs=1
   nvram set flag_last_success=1
   nvram set flag_boot_success=1
   nvram set flag_try_sys1_failed=0
   nvram set flag_try_sys2_failed=0
   nvram commit
   reboot
   ```
3. `rootfs` (mtd18) conserva el firmware de stock como respaldo.
4. Actualizaciones: `sysupgrade -v ...-squashfs-sysupgrade.bin` reescribe **solo** la ranura desde la que arrancó y no toca el entorno de U-Boot.

## 6. Recuperación

1. **Volver a stock desde OpenWrt:** `fw_setenv flag_boot_rootfs 0 && reboot` (entorno en `0:APPSBLENV`, verificado por CRC).
2. **UART + U-Boot:** `setenv flag_boot_rootfs 0; saveenv; reset`, o arrancar initramfs por TFTP (opción A) y restaurar una ranura desde su copia: `ubiformat /dev/mtd<N> -y -f /tmp/backup_rootfs.bin`.
3. **Recuperación oficial de Xiaomi** (sección 2.3) como último recurso.
4. **Nunca** restaures ART ni bdata salvo daño comprobado, y solo con su propia copia.

## 7. Qué devolver a Claude (en local, sin publicar)

1. Salida de 2.1, 2.2 y 2.3, y las copias que faltan de la sección 1 (solo los hashes; los binarios se quedan en local).
2. Salida completa de la fase 3, el registro UART si lo hay y el mapa de puertos.
3. Lista de lo que funciona y lo que no, con `dmesg` y `logread` completos de cada fallo.
