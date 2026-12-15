# RD28-NSS (`r11`) — rama experimental independiente

Rama `claude/rd28-nss`. Compilada sobre **kuncy7/openwrt-nss-edma** (rama `c3po-tag-8021q`, commit `5b38de02a196ddc12170a6826cdc9997ce388f71`), kernel 6.18.66 y feeds `packages`, `luci` y `kuncy7/nss-packages` (`ipq50xx-rebase`) fijados a la fecha de ese árbol.

- **Separación:** workflow (`build-rd28-nss.yml`), etiquetas (`rd28nss-…`), cachés y artefactos propios. Conserva intactos `claude/rd28-mainline`, el release estable `rd28-20261214-r10.1` y el router en producción (`192.168.1.254`).

## Integración YT9215S + C-3PO (`yt921x-8021q`)

A diferencia de los switches con drivers ya adaptados en `kuncy7` (`qca8k`, `rtl8365mb`, `an8855`), Motorcomm YT9215S utiliza una cabecera propietaria de 8 bytes (`0x9988`, `tag_yt921x`) que la firmware NSS del IPQ5018 no puede interpretar.

La serie `patches/nss/0959h` y `0959i` implementa la integración completa con el plano NSS en topología **C-3PO (`nss.general.topology='dsa'`)**:

- **`0959h-net-dsa-add-tag-yt921x-8021q.patch`**: registra `DSA_TAG_PROTO_YT921X_8021Q` (`39`) y añade `net/dsa/tag_yt921x_8021q.c` sobre `tag_8021q`, con soporte para puertos aislados (`3072+port`), puentes VLAN-unaware (`3088+n`), subinterfaces 802.1Q (`lan1.200`), puentes VLAN-aware, descarte de `ETH_P_PAUSE` y corrección `READ_ONCE(dp->bridge)` al abandonar el puente.
- **`0959i-net-dsa-yt921x-add-tag-8021q-support.patch`**: deshabilita la cabecera extendida al activar `yt921x-8021q`, abre `PORTn_ISOLATION` del puerto CPU hacia los puertos de usuario, activa filtrado VLAN de entrada/salida, programa `FID = VID` (IVL) para alinear aprendizaje hardware y tablas FDB/MDB, reemplaza entradas dinámicas obsoletas al mover clientes Wi-Fi↔Ethernet y reserva holgura de dos etiquetas 802.1Q en MTU.
- **`scripts/apply-rd28.py`**: registra `yt921x` → `yt921x-8021q` en `/lib/nss/functions.sh` (`nss_dsa_tagger`) y en `/etc/uci-defaults/99-nss-topology` (`c3po_switch_bound`).

## Variantes `r11` y optimizaciones de 256 MiB / estabilidad

| Variante | Alcance | Wi-Fi por defecto | Perfil NSS / ath11k |
|---|---|---|---|
| **nss2** | NSS cableado completo: Ethernet (`qca-dwmac-nss`), Motorcomm (`yt921x-8021q` + `qca-dsa-nss`), NAT (`ecm`), PPPoE (`qca-nss-pppoe`, con o sin VLAN 200), SQM (`qca-nss-qdisc` + `sqm-scripts-nss`), IPv6 | Host (`wifi_offload=0`, compilado con `ATH11K_NSS_SUPPORT`) | `NSS_MEM_PROFILE_LOW`, FW `12.2-156`, perfil runtime `256M` (`tx_comp_ring_size=8192`) |
| **nss3** | Todo `nss2` + Wi-Fi offload en firmware (`wifili`, `ATH11K_NSS_SUPPORT`) | NSS (`wifi_offload=1`) | Igual + `CONFIG_ATH11K_NSS_MEM_PROFILE_256M=y` (omite arrays TX host sin usar y limita colas TX a `4096`) |

Además se incluyen en `r11`:

- **Corrección `-ENOSPC` en 2.4 GHz:** el perfil `256M` en tiempo de ejecución (`999-998`) eleva `tx_comp_ring_size` de `2048` (mainline `lowmem`) a `8192`, `244-ath11k-dp-tx-perf` suprime avisos espurios `-ENOSPC`/`-ENOMEM` en ruta host y `nss3` descarga el tráfico Wi-Fi directamente en NSS.
- **Corrección de `rd28-memlog slope`:** ignora muestras previas a la carga de Wi-Fi (`up < 120` s) para evitar pendientes falsas tras el arranque.
- **Cierre de cerrojo Wi-Fi y compatibilidad NSS:** `/etc/init.d/rd28-wifi` cede el control a `/etc/init.d/nss` (`nss-dwmac-up`) cuando NSS está activo (reintentando `netifd` si una radio queda caída) y permite hasta 2 reintentos si `pstore` no muestra kernel panic ni OOM.
- **Selector `rd28-mode` y diagnóstico `rd28-diag`:** permite alternar entre Dumb AP, doble NAT y PPPoE (con o sin VLAN 200) conservando siempre la IP de rescate `192.168.50.1/24` y `flow_offloading='0'` para ECM.
