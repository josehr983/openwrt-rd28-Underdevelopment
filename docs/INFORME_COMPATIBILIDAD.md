# Informe de compatibilidad y riesgos — Xiaomi RD28 (AX3000 NE)

Rama: `claude/rd28-mainline` · Base: OpenWrt `main` fijado en `c3911edfb70a827f6bd136573628031ef2217b5d` (kernel 6.18), objetivo `qualcommax/ipq50xx`.

Desde r5, el diseño se contrastó con datos reales de una unidad, extraídos por Qwen en solo lectura el 13/12/2026: el DTB en ejecución, el U-Boot, su entorno, ART, el volumen kernel y los BDF de stock. Los volcados **no** se publican; en el repositorio solo están los dos BDF genéricos (`firmware/xiaomi_rd28/`).

## R7. Fallo de r6 y compilación de diagnóstico r7

### R7.1 Comparación r5 / r6 (artefactos publicados y registros del CI)

| Elemento | r5 | r6 | Resultado |
|---|---|---|---|
| Kernel (FIT del sysupgrade, sin initramfs) | `927628b1d463…` | `927628b1d463…` | **idéntico** |
| DTB embebido | `fd0c58102c95…` (24518 B) | igual | **idéntico** |
| Configuración FIT, carga, entrada, compresión, arquitectura | `config@mp03.3`, gzip, arm64 | igual | idéntica |
| Bootargs (DTB + U-Boot) | igual | igual | idénticos |
| `.config` | — | + `IMAGEOPT`, `PREINITOPT`, IP de preinit 192.168.50.1, `DEFAULT_LAN_IP_FROM_PREINIT` | solo IP |
| Árbol OpenWrt | — | `platform.sh` (protección de ranura; solo actúa en sysupgrade) | sin efecto en el arranque |
| Rootfs | BDF 2.5 | BDF 2.7 (+ c1/c2), `rd28-bootcheck` (S99), `rd28-bdf` | **los BDF son lo único que cambia antes de la red** |

Diff real de los rootfs de los dos sysupgrade publicados (1280 frente a 1288 archivos, hash por archivo):
- **cambian:**
  - `board-2.bin` y `board.bin` de IPQ5018 y QCN6122;
  - `etc/uci-defaults/90-rd28-bolivia` (habilita bootcheck);
  - `lib/preinit/00_preinit.conf` y `etc/board.d/99-lan-ip` (IP);
  - `lib/upgrade/platform.sh`;
  - metadatos de `apk` (clave por compilación);
- **se añaden:**
  - `etc/init.d/rd28-bootcheck` y `etc/rc.d/S99rd28-bootcheck`;
  - `usr/sbin/rd28-bdf`;
  - `usr/share/rd28-bdf/*`.

- **Conclusión:** no hay regresión de kernel, DTB, FIT ni bootargs.
- En r5 el Q6 abortaba al leer el BDF 2.5 (`err_smem_ver`), así que ath11k nunca reservaba los anillos DMA. En r6 el BDF es válido y ath11k sigue adelante a los ~16 s, antes de netifd.
- Con 183 MB de RAM y el rootfs del initramfs en RAM, un OOM o un oops ahí provoca un pánico y un reinicio en 1 s (`PANIC_ON_OOPS=y`, `PANIC_TIMEOUT=1`). Tras varios intentos, U-Boot vuelve a stock. Es justo lo observado.
- **Sin UART ni pstore esto sigue siendo una hipótesis.** r7 está pensada para confirmarla.

### R7.2 Variantes de r7

- **`noload` (control):**
  - r6 con **solo** la autocarga de ath11k eliminada; mismo kernel y DTB que r6. El CI compara el hash del FIT del kernel con el de r6 (`927628b1…`).
  - Si `diag` no arrancara, `noload` separa la causa: ¿ath11k o los cambios de diagnóstico (pstore, ramoops, `earlycon`)?
- **`diag`:**
  - r6 sin autocarga de ath11k (se quita el `AUTOLOAD` de `kmod-ath11k-ahb`; el Q6 no arranca hasta `rd28-wifi-load`);
  - pstore/ramoops en 0x4FF00000 (1 MiB: consola, registros de pánico y `pmsg`);
  - `earlycon`.
- **`lowmem`:** `diag` + el parche LKML *"wifi: ath11k: use low-memory DP ring sizes"* (lkml.iu.edu/2609.3/16452.html).
  - Por debajo de 256 MiB de RAM gestionada, reduce TX completion de 32768 a 2048, RXDMA de 4096 a 1024 y los anillos de monitor de 1024/4096/2048 a 512/128/128.
  - Su autor lo probó en el TP-Link RE700X (IPQ5018 + QCN6122, 256 MiB, mismo firmware 2.7.0.1 y modo de memoria 1, igual que el RD28): las dos radios con carga y 14–37 MiB libres.
  - **Validación offline:** aplica limpio sobre backports 7.2 (hash = `PKG_HASH` de OpenWrt) con los 46 parches ath11k de OpenWrt. Las constantes que cambia no tienen otros usos. Las variables locales que usa existen en cada función y `si_meminfo` está exportado. El CI verifica que está en el ath11k compilado solo en `lowmem`.

### R7.3 Evaluación de kuncy7/openwrt-nss-edma (memoria con 256 MB)

| Medida del proyecto | ¿Aplica sin NSS? | Decisión |
|---|---|---|
| Perfil de memoria de ath11k elegido por RAM (anillos RXDMA más pequeños) | sí | Lo cubre el parche LKML en `lowmem` (mismo objetivo, menos invasivo) |
| `qcom,ath11k-fw-memory-mode = <2>` en ambas radios (256 MB) | sí | **Candidato para r8** si `lowmem` no basta; stock usa `tgt-mem-mode 2`. No se mezcla en r7 |
| `nss_region` de 8 MiB, perfil pbuf MP_256, NSS low, firmware NSS 12.2 | solo con NSS | Para la fase NSS |
| `coherent_pool=512K` | solo con su parche 0828 | No aplicable todavía |
| `vm.min_free_kbytes` (OpenWrt 16384 frente a 2048 en stock) | sí | Candidato para medir; puede liberar unos 14 MB, con riesgo para las asignaciones atómicas de Wi‑Fi |
| Cargar ath11k después de la red (su servicio `nss`) | sí | **Adoptado en r7** (sin autocarga) |

Hacia la meta final (NSS, Tailscale, WoL, 800 Mbit/s por Wi‑Fi): su rama logra unos 850/740 Mbit/s en 5 GHz con 4 flujos en una placa de 256 MB, pero con NSS y su pila de parches. La ruta recomendada es estabilizar primero el Wi‑Fi en el host (r7/r8) y migrar después a esa base NSS.

### R7.4 pstore/ramoops y UART

- **Kernel:** `CONFIG_PSTORE`, `PSTORE_RAM`, `PSTORE_CONSOLE` y `PSTORE_PMSG` compilados dentro.
- **Región:** 0x4FF00000–0x50000000, fuera de las reservas de OpenWrt (0x4A4–0x4AE, WCSS 0x4B0–0x4E0) y de la ventana 0x4E0–0x4E1 que reserva stock.
- **Riesgo residual:** que el SBL o el U-Boot borren esa RAM en un reinicio en caliente. Si pstore llega vacío tras un pánico seguro, la región se moverá.
- **UART:** 115200 8N1 a 3,3 V; `earlycon` añadido.

## 0. r6 — resultados de la prueba física de r5 y correcciones

La prueba física de r5 (Qwen, 14/12) confirmó:
- arranque desde `rootfs_1`;
- Ethernet completo: GE PHY + YT9215, 5 puertos `lanX`;
- SSH y LuCI;
- MAC propias;
- `authenticate=0` (sin arranque seguro).

El Wi‑Fi falló con `err_smem_ver.2.1` / `ANTENNACHAIN_AXIS_Z`: los BDF de stock son de layout WLAN.HK 2.5 y el firmware de OpenWrt es 2.7.0.1.

### 0.1 Conversión BDF 2.5 → 2.7 (reproducible y verificada offline)

- **Fuente de la regla:** el firmware de stock del RD03v2 (`miwifi_rd03v2_firmware_31bf9_2.0.28.bin`, MD5 `8ea9ec71…31bf9`, descargado de la CDN de Xiaomi y no redistribuido). Contiene los BDF 2.5 originales con los hashes que fijó ADCDS (`8b7ceace…`, `c4dd29d7…`).
- **Prueba:** `scripts/verify-bdf-lift.py` reproduce **byte a byte** los dos archivos publicados del RD03v2 (PR #161 / PR #6: IPQ5018 `972514d1…`, QCN6122 `5da47b0e…`) con cuatro reglas:

| Regla | Qué hace | En el RD03v2 | En el RD28 |
|---|---|---|---|
| R1 | byte de esquema 0x45c: 03 → 00 | sí | sí |
| R2 | checksum u16 en 0x0A tal que la XOR de todas las palabras LE = 0xFFFF | sí | sí (rutina validada en los 39 BDF de OpenWrt que cumplen el invariante) |
| R3 | filas de potencia HE de 5 GHz: 12 → 14 columnas repitiendo la 12.ª | 84 filas | **0 filas**: el BDF del RD28 ya trae las 14 columnas rellenas |
| R4 | tablas de sub-banda de 5 GHz (0x2714, 0x2760) | **copiadas del BDF del CMCC MR3000D-CI** | **no aplicada**: no se usan datos de otro equipo |

- **Resultado para el RD28:**
  - IPQ5018: `0ef11b0e…` (solo cambian 0x0A y 0x45c).
  - QCN6122 c1: `3555afa9…` (solo 0x0A y 0x45c; ningún valor de calibración ni de potencia alterado).
  - QCN6122 c2: `228653a8…` (c1 + 14 huecos de la tabla de 0x2760 rellenados con el valor RD28 de su izquierda; máximo por fila sin cambios, 0x37).
- El CI comprueba que todos los BDF de la imagen tienen esquema 00 y checksum válido, y que coinciden con los generados.
- **Riesgo residual:** que c1 no baste, si el firmware exige la tabla 0x2760 completa. Para eso está c2 (`rd28-bdf c2`). Si ambos fallan, el `dmesg` dirá qué radio aborta.

### 0.2 Selector de ranura del U-Boot (corregido)

- `flag_last_success` = `os_idx` elige la ranura (0 = `rootfs`, 1 = `rootfs_1`).
- U-Boot reescribe `flag_boot_rootfs` con la ranura que arrancó.
- El `/etc/init.d/boot_check` de stock (extraído del volumen `ubi_rootfs` de la copia de seguridad de la ranura A) marca cada arranque correcto con `flag_boot_success=1`, `flag_try_sys{1,2}_failed=0` y `flag_last_success=flag_boot_rootfs`.
- r6 incorpora `rd28-bootcheck`, que hace lo mismo y además:
  - solo fija `flag_last_success` en un sistema instalado (raíz overlay);
  - solo lo hace si coincide con `ubi.mtd=` de `/proc/cmdline`;
  - escribe solo lo que difiere.

### 0.3 Arranque permanente y UBI

- **H5 (volumen `ubi_rootfs` frente a `rootfs`) no es un problema:**
  - U-Boot pasa `root=mtd:ubi_rootfs`, pero el DTS añade después `root=/dev/ubiblock0_1`, y en el kernel gana el último `root=`.
  - El parche de OpenWrt `491-ubi-auto-create-ubiblock-device-for-rootfs` crea `ubiblock0_1` para el volumen `rootfs` (con `CONFIG_MTD_ROOTFS_ROOT_DEV=y`).
  - El parche 420 (raíz en la MTD llamada `rootfs`, que es la ranura de stock) solo actúa si no hay `root=`, y siempre lo hay.
- **Disposición:** `squashfs-factory.ubi` / sysupgrade crean `kernel` (0), `rootfs` (1) y `rootfs_data` (2). Ocupan 123 de los 240 PEB de la ranura de 30 MiB. U-Boot lee el volumen `kernel` (ya demostrado con r5).
- **Compatibilidad de escritura:**
  - `CONFIG_MTD_UBI_FASTMAP` está desactivado, así que U-Boot no encuentra estructuras que no conozca.
  - El driver QPIC SPI-NAND de mainline leyó en r5 ART, SMEM y UBI escritos por stock con ECC 4 bits / OOB 64, lo que indica que el formato de ECC coincide.
  - La primera escritura desde Linux 6.18 (sysupgrade) es la prueba que falta; por eso stock queda intacto en `rootfs`.
- **sysupgrade:** se permite también desde el initramfs pivotado (método de ADCDS), pero solo hacia una ranura adjunta que no contenga `ubi_rootfs`. El caso RD28 ya no borra volúmenes de stock.

### 0.4 smallbuffers con 256 MB

- **Memoria medida en r5 (initramfs, radios caídas):** 183 MB totales y 68 MB disponibles. El initramfs ocupa unos 15–25 MB de RAM que se liberan en la instalación permanente.
- **OpenWrt mainline no tiene `ath11k-smallbuffers`**; solo existe para ath10k, y el PR #21495 no se integró. Añadir un parche propio de tamaños de anillos DMA en la misma release que el cambio de BDF mezclaría dos variables.
- **Decisión r6:**
  - se mantiene el modo de memoria del firmware 1 (el estándar de OpenWrt para menos de 1 GB);
  - se mide la memoria con las dos radios levantadas (HANDOFF 2.2);
  - umbral de acción para r7: `MemAvailable` < 25 MB u OOM → modo de memoria 2 (precedente: mercusys mr80x‑v2), zram y, si hace falta, reducción de anillos.

### 0.5 IP por defecto

`CONFIG_TARGET_PREINIT_IP=192.168.50.1` con `TARGET_DEFAULT_LAN_IP_FROM_PREINIT`:
- fija la LAN en una configuración nueva (`/etc/board.d/99-lan-ip`) y el failsafe;
- no sobrescribe una IP que el usuario haya cambiado y conserve en un sysupgrade.

## 1. Hallazgos sobre el hardware (dato de stock → decisión)

| Tema | Dato real del RD28 | Decisión en r5 |
|---|---|---|
| RAM | `/memory` = 256 MiB | Modo de memoria ath11k 1 (estándar de OpenWrt para menos de 1 GiB) |
| FIT | U-Boot escogió `fdt@mp03.3` del FIT de stock (coincidencia 95,9 %, la diferencia son ajustes de U-Boot) | `DEVICE_DTS_CONFIG := config@mp03.3` ✅ |
| 64 bits | El U-Boot (ELF ARM de 32 bits) contiene `Jumping to AARCH64 kernel via monitor` | Imagen arm64 viable; mismo caso que otros IPQ5018 con stock de 32 bits |
| UART | `blsp0_uart0`, GPIO20/21 | ✅ |
| NAND | QPIC serial NAND, GPIO4–9, ECC 4/512 | `spi-nand` + `qcom,smem-part` ✅ |
| Particiones | `rootfs` 30 MiB, `rootfs_1` 30 MiB, `overlay` 57,5 MiB, `0:ART`, `0:APPSBLENV`, `bdata` | Ranura A/B intacta; OpenWrt usa una ranura de 30 MiB |
| Reset | GPIO38 activo bajo | ✅ |
| LED | `pwm-rgb`: azul GPIO0, naranja GPIO1 | `gpio-leds` (sin `pwm0` en GPIO0 en el pinctrl de mainline) ⚠️ polaridad |
| Ethernet WAN | dp1 = GE PHY interno (MDIO 7), MAC de etiqueta | `eth0` = WAN ✅ |
| Ethernet LAN | dp2 SGMII+ forzado a 2500 (`switch_mac_mode 0xC`), VLAN 2/3/4 en `eth1`, U-Boot con `yt_smi_switch_*` | Switch **Motorcomm YT9215** en MDIO1 (0x1D), CPU en el puerto 8 a 2500base-x, driver DSA `yt921x` (portado en OpenWrt 6.18, verificado por su autor en IPQ5018 + YT9215S) ⚠️ |
| MAC | ART 0x0 = WAN/etiqueta (`ethaddr`), 0x6 = LAN (`eth1addr`), 0x0C sin uso conocido | Lectura con validación; respaldo desde el entorno de U-Boot |
| Entorno U-Boot | `0:APPSBLENV` offset 0, 0x10000, copia única (CRC32 verificado) | `fw_env.config` ✅ |
| QCN6122 | `boot-args = <2 4 2 18 0 0>`, userpd2 | PCIE1 / GPIO 18 / UPD 2 ✅ (r3–r4 tenían el valor del CMCC, incorrecto) |
| Caldata | ART 0x1000 (2,4 GHz) y 0x26800 (5 GHz), 128 KiB; MAC de radio en 0x0E; regdomain 0x34 = 0; macflag 0x3E = 1 | `caldata_extract` sin parches ✅ |
| BDF | `bdwlan.b24` (IPQ5018) y `bdwlan.b60` (QCN6122), genéricos de la imagen de stock, sin MAC | `board-2.bin` (variante `Xiaomi-RD28`, board-id 255 + 0x24/0x60) y `board.bin` ✅ |

## 2. Direcciones BDF: la discrepancia 0x4C000000 / 0x4C400000

- En el DTB de stock, `qcom,bdf-addr` **no es un valor único**. Es una tabla de 5 entradas indexada por `qcom,tgt-mem-mode`:
  - IPQ5018: `<0 0x4C000000 0x4C000000 0 0>`
  - QCN6122: `<0 0x4D200000 0x4CF00000 0 0>`
  - Stock usa `tgt-mem-mode = 2`, así que las direcciones activas son **0x4C000000 (IPQ5018)** y **0x4CF00000 (QCN6122)**.
- **La auditoría independiente tiene razón:** el valor de stock para IPQ5018 es 0x4C000000. El 0x4C400000 del informe de Qwen no aparece en ninguna entrada. Su 0x4D200000 para QCN6122 es la entrada del modo 1, no la del modo activo.
- **Por qué r5 conserva 0x4C400000 / 0x4D100000 / 0x4DF00000:**
  - En OpenWrt, `qcom,bdf-addr` lo lee el parche ath11k *"Support setting bdf-addr and caldb-addr via DT"* (`of_property_read_u32(..., "qcom,bdf-addr")`). Indica dónde coloca el host el BDF para el **firmware ath11k que trae OpenWrt** (WLAN.HK.2.7.0.1), no para el firmware QSDK de stock (2.5).
  - Las 16 placas IPQ5018 de mainline usan esas mismas direcciones, incluida la mercusys mr80x‑v2 con memoria de modo 2.
  - Las tres caen dentro de la región `q6_region` (0x4B000000–0x4E000000), igual que en stock.
  - Copiar los valores QSDK de stock sería mezclar dos firmwares distintos.
- **Riesgo residual:** si ath11k informa `qmi ioremap error` o el firmware se cuelga al cargar el BDF, se probará el modo 2 (`qcom,ath11k-fw-memory-mode = <2>`) con las mismas direcciones (precedente mr80x‑v2).

## 3. Estado por función

Leyenda: ✅ resuelto con datos reales · ⚠️ compilado, pendiente de prueba física · ❌ no disponible

| Función | Estado | Notas |
|---|---|---|
| Arranque | ⚠️ | FIT, configuración y salto a 64 bits confirmados; **arranque seguro sin verificar** (el U-Boot tiene `do_boot_signedimg` / `is_sec_boot_enabled`) |
| WAN `eth0` | ✅ (r5) | GE PHY interno, enlace verificado |
| LAN `lan1`–`lan5` | ✅ (r5) | YT9215 detectado; enlaces de 1 Gbit/s y 100 Mbit/s verificados; mapa de jacks pendiente |
| Wi‑Fi 2,4 / 5 GHz | ⚠️ (r6) | r5 falló por BDF 2.5; r6 trae BDF 2.7 convertidos del RD28 (sección 0.1) |
| Calibraciones originales | ✅ | Se leen de ART en el router; nunca se publican |
| MAC propias | ✅ | Desde ART, con respaldo en el entorno de U-Boot |
| LuCI (es), DHCP/DNS, firewall4, redirección de puertos | ✅ | |
| WireGuard, PPPoE | ✅ | |
| Bolivia | ✅ | `America/La_Paz`, país `BO`; caldata sin dominio fijado |
| Canales 149–165 | ⚠️ | Permitidos en BO; falta prueba |
| `fw_printenv` / `fw_setenv` | ✅ | `0:APPSBLENV`, 0x10000, copia única (escribir con cuidado) |
| sysupgrade | ⚠️ | Solo la ranura en uso; bloqueado desde initramfs |
| LED | ⚠️ | GPIO0/1; polaridad sin verificar |
| Persistencia de ranura A/B | ⚠️ | Hay que probar que el U-Boot no vuelve a stock tras varios reinicios |

## 4. Riesgos pendientes (por impacto)

1. **Arranque seguro por fusibles:** si está activo, ninguna imagen sin firmar arranca. Pendiente de la comprobación 2.1 del HANDOFF.
2. **Switch YT9215:** la dirección 0x1D, el puerto CPU 8 y no declarar `reset-gpios` se basan en el binding y en el diseño de referencia, no en un dato del DT de stock (que no lo describe). Si falla, solo funciona la WAN (`eth0`); en initramfs está en la LAN, así que el equipo sigue accesible.
3. **Retorno automático a stock:** sin verificar. La recuperación por `fw_setenv` ya funciona.
4. **Board-id real que informa el firmware:** cubierto con nombres 255, 0x24 y 0x60, y `board.bin` como último recurso.
5. **Polaridad de los LED.**

## 5. Auditoría del port original (resumen)

| # | Hallazgo | Corrección |
|---|---|---|
| 1 | `make \| tee` sin `pipefail` daba por buena una compilación fallida | `shell: bash` (pipefail) y verificación de imágenes y de su contenido |
| 2 | `feeds install -a` provocaba las dependencias circulares Qt5/Qt6 | Solo `packages` + `luci`, con paquetes concretos |
| 3 | DTS en ruta y arquitectura incorrectas (arm de 32 bits) | `target/linux/qualcommax/dts/ipq5018-rd28.dts` |
| 4 | Nodos del kernel QSDK inexistentes en mainline; QCN6122 como PCIe | Reescritura completa |
| 5 | MAC codificadas | ART/entorno de U-Boot con validación |
| 6 | Paquete `ipq-wifi-xiaomi_rd28` inexistente | `board-2.bin` generado desde los BDF de stock |
| 7 | `patch_openwrt.py` no aplicaba la red y no daba error | `scripts/apply-rd28.py` con anclajes obligatorios |
| 8 | Offset de caldata a 5 GHz 0x28000 | 0x26800 (verificado byte a byte contra ART) |
| 9 | Contraseña root en texto plano en un repositorio público | Eliminada del código; hay que cambiarla en el router |

## 6. Reproducibilidad

- La revisión de OpenWrt está fijada por SHA. Los feeds se fijan por la fecha de ese commit y sus SHA quedan en `revisions.txt`.
- `config/rd28.diffconfig` y `scripts/apply-rd28.py`, más el diff aplicado (`openwrt-rd28.diff`), se publican en los registros de cada ejecución.
- `scripts/make-board2.py` verifica el SHA256 de los BDF de entrada. El CI comprueba que el `board-2.bin` dentro del squashfs final es idéntico al generado y que el kernel incluye `CONFIG_NET_DSA_YT921X=y`.
