# RD28-NSS — rama experimental independiente

Rama `claude/rd28-nss`. Se compila sobre **kuncy7/openwrt-nss-edma** (rama `c3po-tag-8021q`), no sobre OpenWrt main.

- **Árbol fijado:** `5b38de02a196ddc12170a6826cdc9997ce388f71` (2026‑12‑11), kernel 6.18.66.
- **Feeds:** packages, luci y `kuncy7/nss-packages` (`ipq50xx-rebase`), fijados por la fecha de ese commit.
- **Separación:** workflow, etiquetas (`rd28nss-…`), cachés y artefactos propios. No toca la rama `claude/rd28-mainline` ni sus releases.
- **Estado:** solo compilación. Nada de esta rama se ha probado en el router.

## Por qué un DTS distinto (`ipq5018-rd28-nss.dts`)

El hardware descrito es el mismo que en la rama principal (pines y switch tomados del DT de stock). Lo que cambia son las convenciones del árbol NSS-EDMA. Para adoptarlas se siguieron sus dos placas validadas más parecidas al RD28:

- **Xiaomi CR880x:** IPQ5018 + QCN6122, 256 MB.
- **Mi Router AX3000T v2:** 256 MB, switch DSA por `2500base-x` en gmac1.

| Punto | Rama principal (r8) | RD28-NSS | Fuente |
|---|---|---|---|
| Multi‑PD | `qcom,rproc = <&q6_wcss_pdN>`, `bdf-addr`, `m3-dump-addr` | `qcom,rproc = <&q6v5_wcss>`; QCN6122 con `memory-region` propias (0x4d200000, m3 0x4df00000) | CR880x |
| Regiones Q6 | `q6_region` 48 MiB | IPQ5018 0x4c400000 (13 MiB), QCN6122 0x4d200000 (13 MiB); mismo bloque 0x4b000000–0x4e000000 | `ipq5018-qcn6122.dtsi` del árbol |
| `nss_region` | (no existe) | 8 MiB en 0x40000000 (el árbol usa 16 MiB) | stock `nss@40000000` 8 MiB |
| `tz_region` | 2 MiB (variante `tz4m` en r8) | 4 MiB | stock `tz@4ac00000` 4 MiB |
| Modo de memoria del firmware | 1 (variante `fwmode2` en r8) | 2 | stock `qcom,tgt-mem-mode = <2>`, CR880x |
| `coherent_pool` | 2M (512K con 0828 en r8) | 512K: este árbol ya no tiene el cargador MPD que usaba el pool atómico | CR880x, AX3000T v2 |
| Perfil de memoria de ath11k | parche LKML lowmem | perfil 256M propio del árbol, elegido en tiempo de ejecución según la RAM | `nss-extra/ath11k/999-998` |
| Propiedad de la variante BDF | `qcom,calibration-variant` | `qcom,ath11k-calibration-variant` | CR880x |

Se conservan sin cambios:
- los BDF 2.7 (`board-2.bin` con variante `Xiaomi-RD28`), su calibración (ART) y las MAC desde ART;
- la protección de ranura de `platform.sh`, `rd28-bootcheck`, la carga tardía de Wi‑Fi con cerrojo, pstore/ramoops y `earlycon`;
- la IP 192.168.50.1.

## Etapas (cada una solo avanza si la anterior pasó en el router)

| Etapa | Contenido | Criterio para pasar |
|---|---|---|
| **nss0** (esta) | Árbol NSS-EDMA sin runtime NSS. Ethernet por `stmmac` (`DWMAC_IPQ5018`) y YT9215 con su etiqueta nativa `yt921x` | Arranca desde `rootfs_1`; LAN/WAN/SSH/LuCI; ambas radios con el perfil 256M y el modo 2; `MemAvailable` medido con `rd28-memsnap` como en r8 |
| **nss1** | Núcleo NSS (`nss-tools-dwmac`: `qca-nss-drv` LOW, firmware 12.2‑156, perfil pbuf MP_256) y ECM solo para WAN (eth0, sin DSA) | `nssinfo` activo; enrutado LAN↔WAN acelerado sin pérdida de memoria; `drv_nss_skb_count` estable |
| **nss2** | Etiquetador `tag_8021q` para el YT9215 (como `qca-8021q`, `rtl8365mb-8021q` y `an8855-8021q` de este árbol), seleccionable en tiempo de ejecución con la etiqueta nativa por defecto. Solo se prueba que compile hasta que nss1 pase | Tráfico de los puertos LAN por la ruta NSS; VLAN y aislamiento correctos |
| **nss3** | Wi‑Fi offload (`ATH11K_NSS_SUPPORT`) | Throughput Wi‑Fi hacia el objetivo de 800 Mbps sin OOM |

El etiquetador del YT9215 es trabajo de kernel nuevo (driver DSA y etiquetador). En este árbol no existe para ningún switch Motorcomm. Corrección (r9, diagnóstico en vivo): `eth0` **no** es una boca. El GE PHY va soldado al PHY4 del YT9215, como en el CR880x, así que no sirve de acceso de gestión independiente. Las cuatro bocas cuelgan de `eth1`.
- Un fallo del plano conmutado deja sin Ethernet. La recuperación es por failsafe o por el fallback de U-Boot a stock.
- Usar `eth0` como segundo conducto CPU (puerto 4 del switch como CPU, como `ethernet-port@5` del CR880x) es una etapa posterior: necesita soporte multi‑CPU en `yt921x`.

## Riesgos conocidos de nss0

- **Puerto CPU del switch:** el YT9215 con `stmmac` (y no `nss-dp`) en `2500base-x` usa la misma ruta que el AX3000T v2 con el AN8855. Con el YT9215 no se ha probado.
- **Pausa en el enlace de 2,5G:** el AX55 y el AX3000T la activan en el `fixed-link`. Aquí no se activa hasta medir pérdidas.
- **Huecos sin reservar:** el árbol no reserva 0x4e000000–0x4e100000 (`rsvd1`/`rsvd2` de stock), igual que la rama principal.
