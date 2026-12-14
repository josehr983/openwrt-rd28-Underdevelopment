# HANDOFF para Qwen — Xiaomi RD28 / OpenWrt r7 (compilación de DIAGNÓSTICO)

**Desarrollo:** Claude (rama `claude/rd28-mainline`). **Pruebas físicas:** Qwen.

> **Estado:**
> - r5 arrancó (Ethernet/SSH/LuCI OK; el Wi‑Fi abortaba por los BDF 2.5).
> - r6 **no arrancó**: Ethernet nunca subió y U-Boot volvió a stock tras varios intentos.
> - r7 **no es una versión de uso**: sirve para averiguar qué tumba r6 sin dejar de tener SSH.

## Release a probar: `rd28-20261214-r7`

https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/tag/rd28-20261214-r7

| Archivo | Uso | SHA256 |
|---|---|---|
| [`…-xiaomi_rd28-diag-initramfs-factory.ubi`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r7/openwrt-qualcommax-ipq50xx-xiaomi_rd28-diag-initramfs-factory.ubi) | **Paso A (primera prueba)** | `f9b45307e6d48f4ee138470aa818e96a2c65a0a43e7a6cd4e2924e250b727acb` |
| [`…-xiaomi_rd28-noload-initramfs-factory.ubi`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r7/openwrt-qualcommax-ipq50xx-xiaomi_rd28-noload-initramfs-factory.ubi) | Control, solo si `diag` no arranca | `33a3bd68a8e005fca29c8bdca7c1b6cebaad97515d5f2c425f5dec78928d57ae` |
| [`…-xiaomi_rd28-lowmem-initramfs-factory.ubi`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r7/openwrt-qualcommax-ipq50xx-xiaomi_rd28-lowmem-initramfs-factory.ubi) | Si B termina en OOM o reinicio | `e96aca2555fa13533ef5716f1c1b6bb91cc266928ad32a82c47a1f88b277262d` |
| [`…-xiaomi_rd28-diag-initramfs-uImage.itb`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r7/openwrt-qualcommax-ipq50xx-xiaomi_rd28-diag-initramfs-uImage.itb) | TFTP con UART | `593f74e9f987377a6765d0c181296d9f1e466a47c12cef4843bf2cee3684d214` |
| [`…-xiaomi_rd28-noload-initramfs-uImage.itb`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r7/openwrt-qualcommax-ipq50xx-xiaomi_rd28-noload-initramfs-uImage.itb) | TFTP con UART | `81856a38b3a92f9f7ad652b5a894ccc3f64b30aaa18ea234a1157e40a41c4090` |
| [`…-xiaomi_rd28-lowmem-initramfs-uImage.itb`](https://github.com/josehr983/openwrt-rd28-Underdevelopment/releases/download/rd28-20261214-r7/openwrt-qualcommax-ipq50xx-xiaomi_rd28-lowmem-initramfs-uImage.itb) | TFTP con UART | `e08a32134920f58e455fe9cd51f2c93456838a88ef874dee1ee44ed6ecb591be` |

- Los `squashfs-*` también están en la release, pero **no se usan en r7**: no hay instalación permanente.
- **Verificado sin hardware:**
  - `noload` tiene el kernel (`927628b1…`) y el DTB (`fd0c5810…`) **idénticos a r6**;
  - `diag` y `lowmem` comparten un DTB con ramoops y `earlycon`;
  - sus kernels solo difieren en la cadena "Linux version … (runner@host)" y el build‑id, no en el código;
  - en las tres, ath11k no está en `/etc/modules.d`;
  - el parche lowmem está compilado solo en `lowmem`.
- Workflow run 49239102590. Revisión de OpenWrt `c3911edf…`.

## 1. Qué sabemos del fallo de r6 (análisis offline)

- r5 y r6 tienen el **mismo kernel** (FIT del sysupgrade idéntico byte a byte), el **mismo DTB**, la misma configuración FIT y los mismos bootargs.
- En la configuración solo cambian las opciones de IP de preinit.
- En el sistema de archivos cambian los BDF convertidos, `rd28-bootcheck` (START=99, muy tarde), `rd28-bdf` y `platform.sh` (este solo actúa en un sysupgrade).
- En r5 ath11k se cargaba a los ~16 s y el Q6 **abortaba al leer el BDF 2.5**, así que nunca se reservaban los anillos DMA del Wi‑Fi. En r6, con BDF 2.7 válidos, ath11k **sigue adelante** antes de que netifd levante Ethernet (~23 s).
- **Hipótesis principal:** falta de memoria o cuelgue al inicializar las dos radios en 183 MB (con el rootfs del initramfs en RAM). Un oops provoca un pánico y un reinicio en 1 s (`CONFIG_PANIC_ON_OOPS=y`, `PANIC_TIMEOUT=1`), lo que explica los varios intentos y la vuelta a stock.

## 2. Qué trae r7

| | `noload` (control) | `diag` | `lowmem` |
|---|---|---|---|
| Base | r6 (BDF 2.7, IP 192.168.50.1, bootcheck, protección de ranura) | igual | igual |
| Kernel y DTB | **idénticos a r6** | + pstore y ramoops | + pstore y ramoops |
| ath11k al arrancar | **NO se carga** | **NO se carga** | **NO se carga** |
| Carga manual | `rd28-wifi-load` | `rd28-wifi-load` | `rd28-wifi-load` |
| Parche LKML de anillos DMA reducidos (<256 MiB de RAM) | no | no | **sí** (TX completion 32768→2048, RXDMA 4096→1024, monitor 1024/4096/2048→512/128/128) |
| pstore/ramoops (1 MiB al final de la RAM) | no | sí | sí |
| `earlycon` (mensajes por UART desde el primer instante) | no | sí | sí |

Herramientas nuevas: `rd28-wifi-load` (carga ath11k y registra la memoria cada 5 s y el `dmesg`, también en pstore) y `rd28-diag` (flags, memoria, módulos y lo que pstore guardó del arranque anterior).

## 3. Reglas (sin cambios)

1. **Ranura stock intacta:** solo se escribe `rootfs_1` (mtd19). Selector: `flag_last_success` (0 = stock, 1 = OpenWrt).
2. **No instales de forma permanente** (sin sysupgrade) mientras no se resuelva el fallo de r6.
3. IP de r7: **192.168.50.1** (LAN y failsafe).
4. No publiques ART, `bdata`, el entorno, MAC, número de serie ni contraseñas.

## 4. Procedimiento de prueba (en este orden)

### Paso A — arranque de `diag` (sin Wi‑Fi)

```sh
# En stock:
ubiformat /dev/mtd19 -y -f /tmp/openwrt-qualcommax-ipq50xx-xiaomi_rd28-diag-initramfs-factory.ubi
nvram set flag_last_success=1; nvram set flag_boot_rootfs=1; nvram commit; reboot
```

- **Esperado:** Ethernet y `ssh root@192.168.50.1` como en r5. Entrega `ssh root@192.168.50.1 rd28-diag > diagA.txt`.
- Comprueba también: `logread | grep rd28-bootcheck` y `fw_printenv | grep flag_`. Después del arranque debe quedar `flag_boot_success=1` y `flag_try_sys2_failed=0`; r5 dejó un 1 pendiente. Es la **primera escritura** de OpenWrt en el entorno de U-Boot; si el registro dice "nothing written", avisa antes del paso B.
- Si r7‑diag **no** arranca, flashea **`noload`** (mismo paso A con el archivo `-noload-`):
  - si `noload` arranca, el culpable es un cambio de diagnóstico (pstore, ramoops o `earlycon`);
  - si tampoco arranca, el problema no es ath11k y hace falta UART (sección 5).

### Paso B — cargar el Wi‑Fi a mano (BDF c1), con la salida en el PC

```sh
ssh root@192.168.50.1 'rd28-wifi-load' | tee diagB-c1.txt
```

- **Si termina bien:** entrega `diagB-c1.txt` (memoria antes y después, `iw phy` con las potencias). **No actives ningún AP** hasta comparar las potencias con las de stock.
- **Si la sesión se corta:** `rd28-wifi-load` activa `vm.panic_on_oom=1`, así que un OOM se convierte en pánico, queda en pstore y el equipo se reinicia en caliente en 1 s. Espera a que OpenWrt vuelva y entrega `ssh root@192.168.50.1 rd28-diag > diagB-c1-pstore.txt`; pstore debería mostrar el pánico, el OOM o el oops, y las muestras de memoria por segundo (`rd28-mem`).
- **Cada fallo consume un intento del U-Boot.** Si la escritura de bootcheck del paso A no funcionó, o si los fallos se repiten, U-Boot puede volver a **stock** en lugar de a OpenWrt. Eso es seguro: repite el paso A.
- Si se queda colgado sin reiniciar más de 2 minutos, apaga y enciende. pstore puede perderse con el corte de corriente.

### Paso C — según el resultado de B

| Resultado de B | Siguiente prueba |
|---|---|
| Error `err_smem_ver` o `ANTENNACHAIN` | **arranque limpio** (sin ath11k cargado): `rd28-bdf c2` y después `rd28-wifi-load`. No uses `rmmod` tras un fallo del Q6. En initramfs el cambio a c2 se pierde al reiniciar, así que repítelo en cada arranque |
| OOM o reinicio sin aviso | flashear la variante **lowmem** (paso A con el archivo `-lowmem-`) y repetir B |
| Todo bien | medir la memoria con clientes conectados (umbral: `MemAvailable` ≥ 25 MB) |

### Paso D — volver a stock

`fw_setenv flag_last_success 0 && fw_setenv flag_boot_rootfs 0 && reboot`. Si OpenWrt no arranca, U-Boot vuelve solo.

## 5. UART (diagnóstico temprano)

- 115200 8N1, **3,3 V TTL** (no uses RS‑232 ni 5 V). GND, TX y RX; **no conectes VCC**.
- En stock la consola está en `serial@78af000` (GPIO 20/21), y el entorno tiene `uart_en=1` y `bootdelay=5`.
- r7 añade `earlycon`: los mensajes del kernel salen por UART desde el inicio, incluido el pánico.
- Abrir el equipo y localizar los pads de UART es una operación física. Hazla solo si el usuario lo autoriza; no hace falta soldar si se usan puntas o pines a presión.
- Captura completa desde el encendido: `U-Boot … bootmiwifi … Starting kernel … [ 0.000000] … hasta el fallo`.

## 6. Qué devolver (en local)

`diagA.txt`, `diagB-*.txt`, los volcados de pstore (`/tmp/rd28-pstore/*`) y, si existe, el registro UART completo.
