# Informe de compatibilidad y riesgos — Xiaomi RD28 (AX3000 NE)

Rama: `claude/rd28-mainline` · Base: OpenWrt `main` fijado en la revisión indicada en `revisions.txt` de cada release (por defecto `c3911edfb70a827f6bd136573628031ef2217b5d`, kernel 6.18, objetivo `qualcommax/ipq50xx`).

## 1. Auditoría del port original (resumen)

| # | Hallazgo | Gravedad | Corrección |
|---|---|---|---|
| 1 | `make ... \| tee` sin `pipefail`: un `make` fallido se marcaba como éxito | Alta | `shell: bash` (`-eo pipefail`) y verificación de imágenes obligatoria |
| 2 | `feeds install -a` instalaba todos los paquetes, lo que provocaba las dependencias recursivas Qt5/Qt6 | Alta | Solo los feeds `packages` y `luci`, instalando paquetes concretos |
| 3 | DTS en `files/arch/arm/boot/dts/qcom-ipq5018-rd28.dts` (arquitectura `arm` de 32 bits, nombre incorrecto) | Alta | `target/linux/qualcommax/dts/ipq5018-rd28.dts` (arm64, `DEVICE_DTS_DIR := ../dts`) |
| 4 | Nodos del kernel QSDK de Xiaomi (`dp1`, `dp2`, `ess_switch`, `wifi0`, `qcom,ath11k-calibration-variant`) inexistentes en mainline | Alta | Reescritura con `gmac0`/`gmac1`, `&wifi`/`&wifi1` y `qcom,calibration-variant` |
| 5 | QCN6122 descrito como PCIe | Alta | Radio AHB multi-PD (userPD 2) mediante `ipq5018-qcn6122.dtsi` |
| 6 | MAC codificadas (`50:88:11:…`) | Media | Lectura de ART/bdata con validación en `02_network`; ninguna MAC fija |
| 7 | Paquete `ipq-wifi-xiaomi_rd28` inexistente en `DEVICE_PACKAGES` | Alta | Eliminado. `ath11k-firmware-ipq5018-qcn6122` **no incluye datos de placa**, así que el Wi‑Fi queda bloqueado hasta tener el BDF de stock (no se copian los de otro equipo) |
| 8 | `patch_openwrt.py` buscaba un caso `*)` que no existe en `02_network`: no añadía la red y no daba error | Media | `scripts/apply-rd28.py` con anclajes obligatorios |
| 9 | Calibración copiada a `caldata.bin` (ath11k no lee esa ruta) y offset de 5 GHz 0x28000 | Alta | Rutas `cal-ahb-c000000.wifi.bin` / `cal-ahb-b00a040.wifi.bin`, offsets 0x1000 / 0x26800 (los que usan todos los IPQ5018 de mainline, Xiaomi incluidos) |
| 10 | Contraseña root del router en texto plano en un repositorio público | **Crítica** | Eliminada del código; **hay que cambiarla en el router** porque sigue en el historial |
| 11 | La descripción del repo dice «Cortex-A7»; el IPQ5018 es Cortex-A53 de 64 bits | Baja | Documentado |

## 2. Estado por función

Leyenda: ✅ compilado y razonado · ⚠️ compilado pero depende de datos no verificados · ❌ no disponible

| Función | Estado | Notas |
|---|---|---|
| Arranque (kernel, DTB, FIT `config@mp03.3`) | ⚠️ | Falta confirmar que el U-Boot de Xiaomi acepta la configuración FIT y que no exige firma |
| Particiones NAND | ⚠️ | Vienen de la tabla SMEM (`qcom,smem-part`); no se copian offsets de otros equipos |
| Ethernet WAN (GE PHY interno → `eth0`) | ⚠️ | Según las notas del DT de stock; sin confirmar con el mapa de puertos |
| Ethernet LAN (SGMII → `eth1`, fixed-link 1G) | ⚠️ | Si detrás hay un switch QCA8337 o un PHY con autonegociación, hay que ampliar el DTS |
| Wi-Fi 2,4 GHz (IPQ5018) | ❌ (esta release) | Falta `board-2.bin`. La descripción en el DTS, el firmware y la extracción de caldata (ART 0x1000) están listos |
| Wi-Fi 5 GHz (QCN6122) | ❌ (esta release) | Falta `board-2.bin`. userPD 2 con `boot-args` del MP03.3 (GPIO 15); caldata en ART 0x26800 |
| Conservación de las calibraciones originales | ✅ | Se leen de ART en tiempo de ejecución; ART es de solo lectura |
| MAC propias | ⚠️ | ART 0x0/0x6 validadas, con `bdata ethaddr` como alternativa; si no hay ninguna válida, el kernel asigna una aleatoria |
| LuCI (español) | ✅ | `luci`, `luci-i18n-base-es`, `luci-i18n-firewall-es` |
| DHCP / DNS / cortafuegos / redirección de puertos | ✅ | dnsmasq + firewall4 (por defecto en OpenWrt) |
| WireGuard | ✅ | `kmod-wireguard`, `wireguard-tools`, `luci-proto-wireguard` |
| PPPoE | ✅ | `ppp-mod-pppoe` |
| Bolivia | ✅ | `America/La_Paz` (`<-04>4`); país `BO` en las radios mediante hotplug |
| Canales 149–165 | ⚠️ | Permitidos en BO según wireless-regdb; el BDF o la calibración pueden restringirlos |
| Persistencia | ⚠️ | UbiFit con `rootfs_data`; depende de que la ranura UBI sea la correcta |
| sysupgrade | ⚠️ | Solo reescribe la ranura desde la que arrancó; no escribe el entorno de U-Boot. Bloqueado desde initramfs (r4) |
| LED | ❌ | Omitidos hasta confirmar los GPIO (el DTS original decía PWM en GPIO 0/1, sin verificar) |
| `fw_printenv` / `fw_setenv` | ❌ | Sin `/etc/fw_env.config` hasta validar el offset de `0:appsblenv` |
| BDF propio (`ipq-wifi-xiaomi_rd28`) | ❌ | Requiere los `bdwlan*` de stock (lo entrega Qwen) |

## 3. Riesgos pendientes (por orden de impacto)

1. **Arranque seguro o firma del FIT en el U-Boot de Xiaomi.** Si existe, ninguna imagen arrancará. Mitigación: probar primero initramfs por TFTP o en la ranura inactiva.
2. **Topología de Ethernet.** Si es errónea, el initramfs puede no ser accesible por red. Mitigación: en initramfs, los dos puertos están en la LAN.
3. **Retorno automático de ranura del U-Boot de Xiaomi**, sin verificar en el RD28. Recomendación: UART.
4. **Offsets de ART.** Son los estándar de QSDK, sin confirmar con un volcado. Si son incorrectos, la radio no se inicializa o lo hace con potencia incorrecta. No es destructivo, porque ART solo se lee.
5. **`config@mp03.3`.** Si el U-Boot pide otro nombre de configuración FIT, el arranque falla. Se corrige con el volcado del kernel de stock.
6. **Datos de placa Wi‑Fi ausentes.** Hasta tener los `bdwlan*` de stock y generar `board-2.bin` (variante `Xiaomi-RD28`), ninguna radio funcionará.
7. **Ranura A/B.** OpenWrt aún no puede escribir el entorno de U-Boot (`fw_env.config` sin validar) ni marcar `flag_boot_success`. Si el U-Boot de Xiaomi cuenta arranques, podría volver al firmware de stock tras varios reinicios. Prueba de 5 o más reinicios en el HANDOFF.
8. **Memoria copiada del MP03.3 (CMCC):** `qcom,ath11k-fw-memory-mode = <1>`, `qcom,bdf-addr` (0x4c400000 / 0x4d100000), `qcom,m3-dump-addr` y la región `q6_region` del dtsi. Hay que contrastarlos con la memoria (256 MB) y los nodos `reserved-memory` del DT de stock.
9. **Imágenes compiladas contra `main`.** Una revisión de desarrollo cambia rápido. Está fijada por SHA para que la compilación sea reproducible.

## 4. Reproducibilidad

- La revisión de OpenWrt está fijada por SHA (entrada `openwrt_ref` del workflow).
- Los feeds `packages` y `luci` se fijan al último commit anterior a la fecha del commit de OpenWrt. Los SHA quedan en `revisions.txt`.
- La configuración final (`final.config`, `final.diffconfig`) y el diff aplicado al árbol (`openwrt-rd28.diff`) se publican en el artefacto de registros.
