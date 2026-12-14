# HANDOFF para Qwen — Xiaomi RD28 (AX3000 NE) / OpenWrt

**Responsable de desarrollo y compilación:** Claude (rama `claude/rd28-mainline`).
**Responsable de pruebas físicas:** Qwen (acceso root al RD28).

> **Estado:** las imágenes **compilan**, pero **ninguna se ha probado en hardware**. Una compilación correcta no demuestra que el firmware sea compatible. Sigue las fases **en orden** y no pases a la siguiente si la anterior no se cumple. Ante cualquier duda, **detente y entrega los datos**.

## Release a probar: `rd28-20261214-r4`

https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/tag/rd28-20261214-r4

| Archivo | Uso | SHA256 |
|---|---|---|
| `openwrt-qualcommax-ipq50xx-xiaomi_rd28-initramfs-uImage.itb` | Arranque en RAM por TFTP (fase 3, opción A) | `0db309a7e4056724588caf084f7db67b5544d7c47a905f3ecb3155c4d98cb82b` |
| `openwrt-qualcommax-ipq50xx-xiaomi_rd28-initramfs-factory.ubi` | initramfs en la ranura inactiva (fase 3, opción B) | `9aab4fbbc135ad7beb26823008f31c8b3356586eefea97e152f36e61aa3d5b89` |
| `openwrt-qualcommax-ipq50xx-xiaomi_rd28-squashfs-factory.ubi` | Instalación permanente (fase 5) | `e6fe7e9a17f00d6a2ca3c60ed3551c754a4f71f16fbbc54d7c8608f8a31952d4` |
| `openwrt-qualcommax-ipq50xx-xiaomi_rd28-squashfs-sysupgrade.bin` | Actualizar desde OpenWrt ya instalado | `8a5beb19fc4ef1c94dfdc710bbb25151eafa219990dd73bb0e24b24148e6a05d` |

OpenWrt `c3911edfb70a827f6bd136573628031ef2217b5d` (kernel 6.18.67) · feeds packages `2cdd21341ffaff7d5c3f77776962ab0100c2267f`, luci `87d7143d757972ffe29e266bb2f84a26cec22b51`. Workflow run 49187846398. (r3 queda obsoleta: no bloquea sysupgrade desde initramfs.)

Contenido verificado sin hardware: FIT con configuración por defecto `config@mp03.3`, DTB `xiaomi,rd28`, sysupgrade con `BOARD=xiaomi_rd28`, cabecera `UBI#` en los dos `.ubi`.

## 0. Reglas que no se negocian

1. **No escribas nunca** en estas particiones: `0:sbl*`, `0:mibib`, `0:bootconfig*`, `0:qsee*`, `0:devcfg*`, `0:cdt*`, `0:appsbl*`, `0:art`/`0:ART`, `bdata`, `0:training`. Solo se modifican `rootfs` o `rootfs_1`, y solo en la fase 3.
2. **No uses** `legacy/flash_rd28.py`: pone a 0 los contadores de fallo **al probar una imagen no validada** (eso puede anular el retorno automático al firmware de stock) y no comprueba qué ranura está activa. Poner a 0 los contadores solo procede en la fase 5, cuando la imagen ya arrancó bien en la fase 3.
3. **Nunca** ejecutes `sysupgrade` desde la imagen initramfs, y mucho menos con `-F`. Arrancada por TFTP, no sabe qué ranura contiene el firmware de stock. El firmware r4 lo rechaza solo.
4. Haz una copia completa (fase 1) **antes** de cualquier escritura y verifica sus hashes en el PC.
5. Si es posible, conecta **UART** (115200 8N1, 3,3 V) antes de la fase 2. Sin UART, un fallo de arranque solo se diagnostica por el LED.
6. La contraseña root del router quedó publicada en el historial público del repositorio. **Cámbiala** (`passwd`) antes de continuar.

## 1. Copia de seguridad completa (solo lectura)

En el router (firmware de stock), partición por partición, porque `/tmp` está en RAM y es pequeño:

```sh
cat /proc/mtd > /tmp/mtd.txt
# Para cada N listado en /proc/mtd (ejemplo con N=0):
dd if=/dev/mtd0 of=/tmp/mtd0.bin
md5sum /tmp/mtd0.bin            # usa sha256sum si existe
# Cópiala al PC (scp/ssh) y bórrala de /tmp antes de pasar a la siguiente
```

En el PC: comprueba que cada hash coincida y guarda las copias en dos sitios distintos. Las imprescindibles son `0:art`/`0:ART`, `bdata`, `0:appsblenv`, `0:appsbl`, `rootfs` y `rootfs_1`.

## 2. Diagnósticos no destructivos (entregar TODA la salida a Claude)

Ejecuta todo en el firmware de stock y guarda la salida en `rd28-diag.txt`:

```sh
uname -a; cat /proc/cpuinfo; free; cat /proc/meminfo | head -5
cat /proc/mtd
cat /proc/cmdline
nvram show 2>/dev/null | grep -iE "flag_|boot|uart|ethaddr|wl[0-9]_hwaddr|model|country|CountryCode|SN" 
ubinfo -a
mount; df -h
ls /sys/class/net; ip -d link
for i in /sys/class/net/eth*; do echo "== $i"; cat $i/address; ethtool ${i##*/} 2>/dev/null; done
cat /sys/bus/mdio_bus/devices/*/phy_id 2>/dev/null; ls -l /sys/bus/mdio_bus/devices/
dmesg
cat /proc/interrupts
ls /sys/class/leds; cat /sys/kernel/debug/gpio 2>/dev/null
cat /proc/device-tree/model; echo; tr '\0' '\n' < /proc/device-tree/compatible
ls /proc/device-tree/reserved-memory/
find /proc/device-tree -iname "*switch*" -o -iname "*mdio*" -o -iname "*phy*" -o -iname "*ess*" -o -iname "*q6v5*" -o -iname "*wifi*" | head -100
```

Además, entrega estos **archivos**:

| Qué | Cómo | Para qué |
|---|---|---|
| Árbol de dispositivos completo | `tar czf /tmp/dt.tgz -C /proc device-tree` | Topología de Ethernet (switch/PHY detrás de SGMII), `boot-args` del q6, memoria reservada, GPIO |
| Inicio de ART | `hexdump -C /dev/mtd<ART> \| head -8`<br>`hexdump -C -s 0x1000 -n 64 /dev/mtd<ART>`<br>`hexdump -C -s 0x26800 -n 64 /dev/mtd<ART>`<br>`hexdump -C -s 0x28000 -n 64 /dev/mtd<ART>` | Confirmar en qué offsets están las MAC y las calibraciones de 2,4/5 GHz |
| `bdata` | `strings /dev/mtd<bdata>` (oculta el número de serie si lo compartes) | Origen alternativo de las MAC |
| BDF de stock | `ls -laR /lib/firmware/` y copiar `bdwlan*`, `board-2.bin` y `caldata*` de `IPQ5018/` y `qcn6122/` (o similares) | Datos de placa de Xiaomi; sin ellos ath11k usa los del diseño de referencia |
| Volumen del kernel de stock | `dd if=/dev/ubi0_0 of=/tmp/kernel.bin` (o el volumen llamado `kernel` según `ubinfo`) | Ver en el PC (`dumpimage -l`) los nombres de configuración del FIT y si hay firma (arranque seguro) |
| Registro del arranque por UART | Captura desde que se conecta la alimentación | Comandos de U-Boot, `bootcmd`, dirección de carga y ranura |
| Mapa de puertos | Conecta el cable en cada puerto físico de uno en uno y anota qué `ethX` o puerto del switch cambia (`dmesg`, `ethtool`) | Definir qué puerto es WAN y cuál LAN |

## 3. Fase de prueba en RAM (initramfs) — sin escritura permanente

**Imagen:** `openwrt-qualcommax-ipq50xx-xiaomi_rd28-initramfs-uImage.itb`. Comprueba antes el SHA256 con `sha256sums.txt` de la release.

### Opción A (recomendada, requiere UART): TFTP desde U-Boot, sin tocar la flash

```
# en U-Boot (interrumpe el arranque); PC con servidor TFTP en 192.168.1.2
setenv ipaddr 192.168.1.1; setenv serverip 192.168.1.2
tftpboot 0x44000000 openwrt-qualcommax-ipq50xx-xiaomi_rd28-initramfs-uImage.itb
bootm 0x44000000
```

Usa la dirección de carga que se vea en el `bootcmd` de stock (registro UART). **No** ejecutes `saveenv`.

### Opción B (sin UART): ranura inactiva, conservando la de stock

Solo si la fase 1 está completa y `ubinfo`/`/proc/cmdline` dejan claras las ranuras:

1. Identifica la ranura activa: `cat /proc/cmdline` (`ubi.mtd=rootfs` o `rootfs_1`) y `nvram get flag_boot_rootfs`.
2. Escribe `...-initramfs-factory.ubi` **solo en la ranura inactiva**: `ubiformat /dev/mtd<inactiva> -y -f /tmp/initramfs-factory.ubi`
3. Apunta el arranque a esa ranura **sin** poner a cero los contadores: `nvram set flag_boot_rootfs=<0|1>; nvram commit; reboot`.
4. Si OpenWrt no arranca, el U-Boot de Xiaomi debería volver a la otra ranura tras varios intentos fallidos. **Esto no está verificado en el RD28.** Si no vuelve, hace falta UART o la recuperación de Xiaomi (sección 6).

### Qué comprobar dentro de initramfs (entregar la salida)

En initramfs, **los dos puertos Ethernet están en la LAN** 192.168.1.1 (sin WAN). SSH: `ssh root@192.168.1.1`, sin contraseña.

```sh
ubus call system board
cat /proc/mtd                     # ¿aparecen 0:art/0:ART, rootfs, rootfs_1, bdata, 0:appsblenv?
cat /proc/cmdline
dmesg | grep -iE "error|fail|ath11k|q6v5|qcn|nand|ubi|eth|gmac|phy|mdio"
ip -d link; ip addr; ethtool eth0; ethtool eth1
cat /sys/class/net/eth*/address   # ¿MAC propias del equipo o aleatorias?
uci show network | grep -i macaddr
ls -l /lib/firmware/ath11k/IPQ5018/hw1.0/ /lib/firmware/ath11k/QCN6122/hw1.0/
iw dev; iw phy | grep -E "Wiphy|MHz"; iw reg get
logread | grep -iE "ath11k|caldata|board"
# Botón reset: ejecuta `logread -f` y pulsa reset brevemente; debe aparecer "reset"
```

**Criterios para aprobar la fase 3:**
- Arranca, hay acceso por SSH o LuCI y `/proc/mtd` muestra las particiones de Xiaomi.
- Hay Ethernet en al menos un puerto.
- Las MAC no son aleatorias.

> **Wi‑Fi: se espera que NO funcione en esta release.** OpenWrt no incluye datos de placa (`board-2.bin`) para el RD28, y no se copiaron los de otro equipo. Lo normal es que en `dmesg` aparezca `ath11k ... failed to fetch board data` / `board-2.bin`. Eso **no** reprueba la fase 3; entrega ese `dmesg` y los archivos `bdwlan*`/`board*` del firmware de stock (sección 2). Con ellos se generará `board-2.bin` con la variante `Xiaomi-RD28` en la siguiente release.

Si algo falla, entrega `dmesg` y `logread` completos.

## 4. Pruebas funcionales (initramfs y después instalación permanente)

- [ ] LuCI en http://192.168.1.1 (idioma español)
- [ ] DHCP a clientes LAN; DNS (`nslookup openwrt.org`)
- [ ] WAN por DHCP y por PPPoE (solo en la instalación permanente; en initramfs no hay WAN)
- [ ] Cortafuegos: la WAN rechaza conexiones entrantes; redirección de un puerto de prueba
- [ ] WireGuard: crear una interfaz `wg0` en LuCI y conectar un cliente
- [ ] Wi-Fi 2,4 GHz y 5 GHz: activar, conectar un cliente y medir la velocidad
- [ ] (Cuando exista `board-2.bin`) `iw reg get` muestra `country BO`; el canal 149, y si es posible el 157, 161 y 165, se activa con HE80/HE20. Si `iw reg get` muestra un dominio fijado por la calibración (p. ej. `CN`) en lugar de `BO`, avisa: se corrige añadiendo `ath11k_remove_regdomain` en la extracción de caldata
- [ ] **Persistencia de la ranura:** tras la instalación permanente, reinicia 5 veces con `reboot` y apaga y enciende 3 veces. Anota cada vez `cat /proc/cmdline` (`ubi.mtd=`) y `nvram`/`fw_printenv` si está disponible. Si en algún momento vuelve el firmware de stock, el U-Boot de Xiaomi está contando arranques fallidos (OpenWrt todavía no marca `flag_boot_success`): entrega los valores de `flag_*` antes y después
- [ ] Persistencia (solo en la instalación permanente): cambiar la contraseña, reiniciar y comprobar que se mantiene
- [ ] `opkg update` / `apk update` y la instalación de un paquete adicional

## 5. Instalación permanente — solo si la fase 3 fue aprobada

**Imagen:** `...-squashfs-factory.ubi` (UBI con los volúmenes `kernel`, `rootfs` y `rootfs_data`).

1. Desde el firmware de **stock**, escribe la imagen en la ranura **inactiva**: `ubiformat /dev/mtd<inactiva> -y -f /tmp/factory.ubi`.
2. Activa esa ranura. Lo que sigue es el patrón documentado para otros Xiaomi Qualcomm (AX3600); **contrástalo antes** con los valores de `nvram show` del RD28:
   ```sh
   # Ejemplo si la ranura OpenWrt es rootfs_1 (slot 1):
   nvram set flag_boot_rootfs=1
   nvram set flag_last_success=1
   nvram set flag_boot_success=1
   nvram set flag_try_sys1_failed=0
   nvram set flag_try_sys2_failed=0
   nvram commit
   ```
3. La otra ranura conserva el firmware de stock como respaldo.
4. Actualizaciones posteriores: `sysupgrade -v ...-squashfs-sysupgrade.bin` reescribe **solo la ranura desde la que arrancó** (la detecta con `ubi.mtd=` en `/proc/cmdline`) y no toca el entorno de U-Boot.

## 6. Recuperación

1. **Ranura de stock intacta:** desde OpenWrt no se puede cambiar `flag_boot_rootfs` hasta validar `/etc/fw_env.config` (pendiente). Usa UART y U-Boot, o deja que se agoten los intentos fallidos.
2. **UART + U-Boot:** arranca initramfs por TFTP (opción A) y desde ahí restaura la ranura con la copia de la fase 1: `ubiformat /dev/mtd<ranura> -y -f /tmp/backup_rootfsX.bin` (**solo** con una copia completa de esa ranura).
3. **Recuperación oficial de Xiaomi** (mantener reset al encender + TFTP con el firmware oficial del RD28, herramienta MiWiFi Repair Tool): es el método habitual en Xiaomi, pero **no está verificado en el RD28**. Descarga el firmware oficial del RD28 antes de empezar.
4. **Nunca** restaures ART ni bdata salvo que estén dañados, y solo con su propia copia.

## 7. Qué devolver a Claude

1. `rd28-diag.txt` y los archivos de la sección 2.
2. El resultado de la fase 3 (salida de los comandos) y el registro UART si lo hay.
3. Una lista de lo que funciona y lo que no, con el `dmesg` y el `logread` completos de cada fallo.

Con esos datos se corregirán: la topología de Ethernet (switch/PHY detrás de SGMII), los offsets de MAC y calibración, el BDF propio (`ipq-wifi-xiaomi_rd28`), los LED, `fw_env.config` y la configuración FIT de U-Boot (`config@mp03.3`).
