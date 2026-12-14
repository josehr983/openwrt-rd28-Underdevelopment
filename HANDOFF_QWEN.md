# HANDOFF para Qwen — Xiaomi RD28 / OpenWrt r10 (CANDIDATO a firmware definitivo)

**Desarrollo:** Claude (rama `claude/rd28-mainline`). **Pruebas físicas:** Qwen.

> **Estado:**
> - r10 es **una sola compilación**: r9 `base` más lo que r9 validó.
>   - RX fixes v4 (11 parches).
>   - Búferes de monitor diferidos.
>   - Lock de CE de AHB.
>   - Parche 0828 del cargador Q6.
>   - `coherent_pool=512K`.
> - Se mantiene el modo de memoria 1 del firmware y TrustZone a 2 MiB. No lleva `page_owner`.
> - **Respaldo:** r9 `base` (release `rd28-20261214-r9`).
> - Análisis y decisiones: `docs/INFORME_COMPATIBILIDAD.md`, sección **R10**, que separa lo medido de lo pendiente.
> - **Nada de r10 se ha probado aún en el equipo.**
> - **Antes de empezar:** termina y entrega la prueba `pageowner` de 1 hora (volcados de 5 min y 1 h y `D-po-growth.txt`). r10 no se instala hasta entonces.

## Release a probar: r10 (pendiente)

La tabla con enlaces y SHA256 se completa cuando termine la compilación de r10 en el CI.

## 0. Reglas (sin cambios)

1. **No escribas nunca** en `0:sbl1`, `0:mibib`, `0:bootconfig*`, `0:qsee*`, `0:devcfg*`, `0:cdt*`, `0:appsbl*`, `0:art`, `0:training`, `bdata`, ni en la partición `overlay` de stock (mtd20). Solo se escriben `rootfs_1` (mtd19) y el entorno de U-Boot.
2. **El selector de ranura es `flag_last_success`**: `0` = stock (`rootfs`), `1` = OpenWrt (`rootfs_1`).
3. IP: **192.168.50.1**. Bocas: `lan1` = boca 1 (junto a RESET) … `lan4` = boca 4.
4. **Privacidad:** no publiques ART, `bdata`, el entorno, MAC, número de serie, `rand_key` ni contraseñas. Todo se entrega en local.

## 1. Qué cambia para ti en r10

| Tema | r10 |
|---|---|
| LuCI | Por **HTTPS**: `https://192.168.50.1`. HTTP redirige a HTTPS y el certificado es autofirmado: acepta el aviso del navegador |
| SSH | Solo desde la LAN |
| Contraseña | Si root no tiene contraseña, aparece un aviso al entrar. Ponla con `passwd`; no la compartas |
| WAN | Ninguna por defecto. `rd28-wan set lan1 dhcp` (o `pppoe`, con usuario y clave en LuCI) **desde un PC en otra boca**. `rd28-wan off` la quita |
| `min_free_kbytes` | 16384 fijo, salvo que tú lo cambies con `rd28-minfree set 8192/4096/2048`. Vuelve solo a 16384 si aparece un fallo de asignación o un OOM |
| IRQ | `uci set rd28.perf.irq_split=1; uci commit rd28` activa el reparto tras la siguiente carga del Wi‑Fi (desactivado por defecto) |
| Diagnóstico | `rd28-diag` incluye ahora `rd28-minfree`, el reparto de IRQ y la WAN |

## 2. Procedimiento

### Paso A — instalar r10 (el equipo está en `rootfs_1` con r9)

```sh
# desde el PC, con el router en r9 (cualquier variante):
scp openwrt-qualcommax-ipq50xx-xiaomi_rd28-r10-squashfs-sysupgrade.bin root@192.168.50.1:/tmp/
ssh root@192.168.50.1 'sha256sum /tmp/*r10*sysupgrade.bin; wifi down; sysupgrade -T /tmp/*r10*sysupgrade.bin && sysupgrade -n -v /tmp/*r10*sysupgrade.bin'
```

- **Siempre con `-n`**, sin `-F`.
- Tras el reinicio:
  - `cat /etc/rd28-variant` debe dar `r10-r10`;
  - `cat /proc/cmdline` debe tener `coherent_pool=512K` y `ubi.mtd=rootfs_1`;
  - `fw_printenv | grep flag_`;
  - `logread | grep -E "rd28-wifi|rd28-tune"` debe mostrar `radios up`, `latch removed` y `vm.min_free_kbytes=16384`.
- **Recuperación:**
  - si r10 no arranca, U-Boot vuelve a stock tras varios intentos;
  - desde stock: `ubiformat /dev/mtd19 -y -f …-r10-initramfs-factory.ubi` (o el de r9 `base`), luego `nvram set flag_last_success=1; nvram set flag_boot_rootfs=1; nvram commit; reboot`;
  - desde OpenWrt: `sysupgrade -n` con el `…-base-squashfs-sysupgrade.bin` de r9.

### Paso B — funciones (lista de comprobación)

1. **Bocas:** el cable en las bocas 1, 2, 3 y 4 debe enlazar `lan1` … `lan4` (`rd28-wan show`).
2. **WAN:** con el PC en la boca 2, `rd28-wan set lan1 dhcp`. Con el módem en la boca 1 debe haber Internet. Si tienes PPPoE, `rd28-wan set lan1 pppoe` y credenciales en LuCI (no las entregues). Al terminar, `rd28-wan off`.
3. **Wi‑Fi:** las dos bandas con `sae-mixed`. Un cliente WPA3 y uno WPA2.
4. **LuCI** en español por HTTPS. **WoL** desde LuCI (Red > Wake on LAN). **TUN:** `ip tuntap add mode tun dev tun9 && ip link del tun9`.
5. **Arranque:** 3 `reboot` y 2 cortes de corriente; en cada uno, `flag_last_success=1` y el Wi‑Fi arriba.

### Paso C — memoria y pools DMA (la comprobación de 512K)

```sh
ssh root@192.168.50.1 'rd28-memsnap r10-5min'  > E-r10-5min.txt    # sin clientes, 5 min
# tráfico intenso Wi-Fi 5 GHz durante 10 min (paso D), luego:
ssh root@192.168.50.1 'rd28-memsnap r10-load'  > E-r10-load.txt
ssh root@192.168.50.1 'rd28-memsnap r10-1h'    > E-r10-1h.txt
```

**Criterio de 512K:**
- `pool_size_*` se queda en 524288 o crece una sola vez;
- no aparece `Error in dma alloc` ni "page allocation failure";
- las dos radios siguen arriba.

Si falla, vuelve a r9 `base` y avisa.

### Paso D — throughput con un método fiable (sin iperf3 del iPhone)

Usa un portátil por Wi‑Fi 5 GHz y un PC por cable en otra boca.

1. **Wi‑Fi → cable** y **cable → Wi‑Fi**:
   - `iperf3 -c <PC> -t 30 -P 4` y `-R`;
   - en paralelo, `ssh root@192.168.50.1 'rd28-irqwatch 30'` y, a mitad de la prueba, `iw dev phy1-ap0 station dump` (tx/rx bitrate, MCS, señal, reintentos).
2. **Solo radio:** portátil contra el router, `iperf3 -s` en el router; anota también la CPU.
3. **A/B de IRQ:** `rd28-irqaffinity split`, repite la prueba 1 y termina con `rd28-irqaffinity reset`.
4. **Errores del enlace al switch:** `ethtool -S eth1 | grep -iE "err|drop|pause"` antes y después.

### Paso E — `min_free_kbytes` (largo; solo si C y D salieron bien)

```sh
ssh root@192.168.50.1 'rd28-minfree set 8192'
```

- Al menos 6 h con tráfico real.
- `rd28-minfree status` cada pocas horas; debe dar `allocation failures / OOM this boot: 0` y `last revert: none`.
- Si pasa, repite con 4096. Si se revierte solo, entrega `rd28-diag`.
- **No pruebes 2048** sin que 4096 haya pasado.

## 3. Qué devolver (en local)

Los resultados de `pageowner` 1 h, `E-*`, las pruebas de throughput con el `station dump` y `rd28-irqwatch`, la lista del paso B y `rd28-diag` de cualquier fallo.
