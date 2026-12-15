# Informe de compatibilidad y riesgos — Xiaomi RD28 (AX3000 NE)

Rama: `claude/rd28-mainline` · Base: OpenWrt `main` fijado en `c3911edfb70a827f6bd136573628031ef2217b5d` (kernel 6.18), objetivo `qualcommax/ipq50xx`.

Desde r5, el diseño se contrastó con datos reales de una unidad, extraídos por Qwen en solo lectura el 13/12/2026: el DTB en ejecución, el U-Boot, su entorno, ART, el volumen kernel y los BDF de stock. Los volcados **no** se publican; en el repositorio solo están los dos BDF genéricos (`firmware/xiaomi_rd28/`).

## R10. Candidato a firmware definitivo (mainline)

Fuentes:
- el informe de Qwen `D-comparison-r10.md` y sus registros en bruto (`D-*-measure.txt`);
- el volcado `page_owner` de 5 minutos (`D-po-5min`);
- el código fuente de ath11k (backports 7.2 + parches), de `kernel/dma` y de `fs/ubifs` de 6.18.67.

Etiquetas: **[medido]** = dato del equipo; **[código]** = verificado leyendo el código; **[hipótesis]** = pendiente de medir.

### R10.1 Lectura independiente de la tabla D de Qwen

- **Una sola muestra por variante, en reposo, a los ~135 s y sin clientes.** El ruido entre muestras es de unos 8 MB:
  - `tz4m` reserva 511 páginas más (2 MiB) **[medido]**, pero su MemAvailable sale 7–8 MB más baja;
  - `base` con 16384 da 29,2 MB en `D-minfree-ab` y las variantes neutras 37–39 MB.
  - Por tanto, las diferencias de `rxfix`, `monlazy` y `fwmode2` (±2 MB) **no son significativas**.
- **Lo único con mecanismo del tamaño correcto: los pools DMA [medido].**
  - Sin 0828 (`rxfix`, `monlazy`, `fwmode2`, `tz4m`), `pool_size_dma` sube de 2 a **4 MiB** al cargar el Wi‑Fi.
  - Con 0828 (`cpool2m`) se queda en **2 MiB**.
  - Con 0828 + 512K (`cpool512k`), los tres pools se quedan en **512 KiB** con las radios y los AP activos, sin errores DMA.
  - Ahorro: 8 MiB → 1,5 MiB. Encaja con los +6 MB de `cpool512k`.
- **`tz4m`:** coste real 2 MiB, no 7–8. No hay evidencia de que TrustZone use la parte que OpenWrt deja libre (sin corrupciones en r7–r9). Se descarta.
- **`rxfix` contra la caída de MemAvailable:** es **[hipótesis]**. R9.2 mostró que la mayor parte de esa caída era la reserva de `min_free_kbytes`. `rxfix` entra por **corrección**: dos fugas de búfer, DMA, límites y seguridad 4‑addr.

### R10.2 Decisiones de r10

| Cambio | Decisión | Base |
|---|---|---|
| RX fixes v4 (11) | **Integrado** | Corrección; la cadena aplica entera sobre lowmem **[código]**; arranque OK en r9 **[medido]** |
| 0828 (cargador Q6 con `GFP_KERNEL`) | **Integrado** | `pool_size_dma` 2 MiB con 0828 frente a 4 sin él **[medido]** |
| `coherent_pool=512K` | **Integrado** | Pools planos a 512 KiB **[medido]**. Los pools se duplican solos si bajan de su tamaño base (`atomic_pool_work_fn`) **[código]**. Ninguna asignación coherente atómica en ath11k **[código]**. Queda la prueba con tráfico (HANDOFF) |
| Monitor diferido | **Integrado** | Sin incompatibilidades (aplica tras `rxfix`) **[código]**; ahorro esperado < 1 MB **[hipótesis]** |
| Lock CE de AHB (nuevo, portado) | **Integrado** | Corrige una carrera al repartir los CE de la radio IPQ5018 entre CPU. La QCN6122 usa `enable_irq`/`disable_irq`, sin registro compartido **[código]** |
| Modo de memoria 2 del firmware | **No**; se queda el modo 1 | IPQ5018 y QCN6122 tienen `fixed_mem_region = true`: el firmware usa la región reservada y el modo no cambia la RAM de Linux **[código]**, como confirma la medida plana **[medido]**. `coldboot_cal` ya está desactivado en ambos, así que el parche 903 en modo 2 solo reduce recursos internos del firmware. El modo 1 es el más validado (r7–r9) |
| `tz4m` | **No** | Coste de 2 MiB sin necesidad demostrada |
| `pageowner` | **No** (solo diagnóstico) | Cuesta unos 4,8 MiB solo en el registro de pilas **[medido]** |
| Reparto de IRQ (`irq_split`) | Disponible, **desactivado** por defecto | Bajo tráfico la CPU0 estaba un 80 % ociosa **[medido]**: aquel test no estaba limitado por CPU. Queda como A/B |
| `min_free_kbytes` | 16384 por defecto; 8192/4096/2048 seleccionables con reversión automática | Un fallo real de recarga RX deja "page allocation failure" en el log (`dev_alloc_skb` = `GFP_ATOMIC` sin `__GFP_NOWARN`) **[código]**. Solo cuentan los fallos posteriores al cambio |

### R10.3 Dónde está la RAM (volcado `page_owner` a los 5 min, variante `pageowner`, pool de 2M) **[medido]**

Hay 135,6 MB en páginas asignadas rastreadas. Las partidas principales:

| Partida | MB | Comentario |
|---|---|---|
| Caché de páginas de squashfs (readahead) | ~30 | Recuperable; cuenta en MemAvailable |
| Búferes RX de los Copy Engines de ath11k (`ath11k_ce_rx_post_buf`, CE1/CE2/CE5) + cabeceras `sk_buff` | ~17,6 | Esperable por tamaño de anillo: ~6 MB (1056 entradas por radio × 2). El exceso apunta a retención de páginas page_frag de 32 KiB **[hipótesis]**. CE5 es pktlog (512 entradas por radio) |
| Descriptores de enlace DP (`ath11k_dp_link_desc_setup`) | 10,2 | `dma_alloc_coherent` |
| Pools DMA atómicos | 8 | → 1,5 con r10 |
| Búferes del anillo de estado del monitor | ~6,2 | Por el mismo motivo que los CE **[hipótesis]** |
| Anillo de recarga RX (refill) | 6,1 | Perfil lowmem |
| Registro de pilas de `page_owner` | 4,8 | Solo en esa variante |
| Compresor zstd de UBIFS | **4** | `ubifs_compressors_init` reserva dos streams de 2 MiB al arrancar **[código]** |
| Módulos (vmalloc) | 3,8 | |
| JIT de BPF | 2 | Un pack de 2 MiB al compilar el primer filtro |
| Anillos RX de stmmac (page_pool) | 2 | Ethernet |

**Candidatos para r10.1** (no entran en r10, que ya compila; se decidirán con el volcado de 1 h):

1. **Quitar zstd de UBIFS: −4 MB [código].**
   - Riesgo: en 6.18 UBIFS **elige zstd por defecto** al formatear (`get_default_compressor`), así que el overlay de r9/r10 está en zstd.
   - Pasar a un kernel sin zstd exige `sysupgrade -n`. Conservando la configuración, el overlay no montaría: arranca con overlay en RAM y se recupera con `firstboot`.
2. **Quitar USB/ext4:** `kmod-usb3`, `dwc3`, `e2fsprogs`, `kmod-fs-ext4` y `losetup`.
   - El DT de stock tiene `usb3@8A00000` **disabled**: el RD28 no tiene USB **[medido en el DT]**.
   - Ahorra unos 0,7 MB de módulos (ext4 444 KiB, xhci 140, jbd2 72, dwc3 52) y flash.
3. **Reducir CE5 (pktlog, 512 entradas por radio)** si no se usa pktlog. Hay precedente en el perfil 256M de NSS‑EDMA, pero no se ha medido aquí.
4. **JIT de BPF** (`net.core.bpf_jit_enable=0`): −2 MB si ningún filtro necesita velocidad **[hipótesis]**.

### R10.3b `page_owner` 5 min → 1 h y correcciones de r10.1 **[medido]**

- **Total rastreado:** 135 580 → 137 196 KiB, **+1,6 MB en 55 min** en la misma sesión de arranque.
- **El crecimiento se concentra en un solo sitio:** +2 208 KiB en búferes page_frag de los CE de la radio **IPQ5018 (2,4 GHz)** (`ath11k_ahb_ce_tasklet` → `ath11k_ce_per_engine_service`). Además, +128 KiB en el anillo de estado del monitor.
- Los CE de la QCN6122 (5 GHz, `ath11k_pcic_ce_tasklet`) **no crecen**.
- **Con dos puntos no se distingue** una fuga lineal (~2 MB/h, que llevaría al OOM en aproximadamente un día) de una retención de páginas de 32 KiB que se estabiliza **[hipótesis]**. Lo de RX fixes 7/14 y 9/14 está en el camino REO/DP, no en el de CE, así que r10 no lo ataca.
- La medida de `base` de Qwen (MemAvailable 37,2 MB, pool DMA 4 MiB) cae en el mismo grupo que las variantes con pool de 2M.

**r10.1** = r10 + tres correcciones justificadas por ese volcado:

1. **UBIFS sin zstd (−4 MB) [código + medido].**
   - `ubifs_compressors_init` reserva dos streams zstd de 2 MiB al arrancar, se use o no.
   - Contrapartida: en 6.18 UBIFS formatea con zstd si existe (`get_default_compressor`), así que un overlay escrito por r9/r10 no lo lee r10.1. **Instalación solo con `sysupgrade -n`.**
   - Los overlays que cree r10.1 serán LZO y cualquier kernel futuro los lee.
2. **Sin USB/ext4:** el DT de stock tiene `usb3@8A00000` *disabled*. Se quitan `kmod-usb3`, `dwc3`, `e2fsprogs`, `kmod-fs-ext4` y `losetup` (unos 0,7 MB de módulos medidos en r7, más flash).
3. **`rd28-memlog`:** una línea cada 10 min en `/tmp/rd28-memlog` y `rd28-memlog slope` (kB/h). Mide la pendiente del crecimiento de los CE de 2,4 GHz sin `page_owner`.
   - **Criterio:** si en 6–24 h la pendiente se mantiene cerca de −2 MB/h con el mismo número de clientes, es una fuga y se investigará el camino CE de AHB (r11).
   - Si se aplana, es retención acotada.

### R10.4 Parches upstream revisados (lore, desde noviembre de 2026)

- **Integrados:** RX fixes v4, monitor diferido y lock CE de AHB.
- **Descartado:** "invalidate the REO queue SSN" (solo afecta a malla 802.11s).
- **Para después de r10** (grandes, sin fusionar, sin medir aquí):
  - serie RX v2 (page_pool);
  - TSO/scatter-gather en TX con encapsulación Ethernet (v3, 9 parches);
  - AQL/airtime fairness (v7, 10 parches);
  - "merge the TCP segments in the REO reap".
  - Son los candidatos de rendimiento para acercarse a 800 Mbps, pero cada uno exige su propia medida.

### R10.5 Ambos núcleos: IRQ, RPS y afinidad

- **[medido]** Todas las IRQ caen en la CPU0, porque el GIC entrega a la primera CPU de la máscara. eth0/eth1 ya tienen RPS hacia la CPU1; las interfaces Wi‑Fi no.
- **Opciones, de menor a mayor riesgo:**
  1. `rd28-irqaffinity split`: los IRQ de la QCN6122 (5 GHz) a la CPU1. Seguro respecto al lock CE **[código]**.
  2. RPS en `phy*-ap0`.
  3. Repartir los CE de la radio IPQ5018: solo con el lock CE, ya incluido en r10.
- **Matiz:** eth1 ya hace RPS hacia la CPU1, así que mover allí el 5 GHz puede **apilar** carga en la CPU1. Por eso es una A/B y no un valor por defecto.

### R10.6 Throughput bajo, independientemente del iperf3 del iPhone

**[medido]** En la descarga medida, la CPU0 estaba al 18,8 % de softirq y un 80,8 % ociosa: **el límite no era la CPU**. Candidatos por orden de verificación:

1. **El cliente y la herramienta:** iperf3 en iOS es poco fiable, como el propio Qwen observó.
2. **Enlace radio real durante la prueba:** `iw dev phy1-ap0 station dump` (tx/rx bitrate, MCS, NSS, reintentos y señal) mientras corre iperf3 con un portátil.
3. **Potencia y regulación:** canal 157 HE80 a 26 dBm (BO); comparar con stock en el mismo canal.
4. **Agregación:** A-MPDU/A-MSDU (`station dump`, `iw … get txq`).
5. **Ruta por cable:** `ethtool -S eth1` (errores en el enlace de 2,5G al switch) y pausa/flow control.
6. **CPU** solo cuando las anteriores estén descartadas.

### R10.7 Tailscale: RAM y almacenamiento

- **Almacenamiento [medido]:**
  - `rootfs_1` = 30 MiB (kernel, rootfs y `rootfs_data` en el mismo UBI). La imagen r9 ocupa 15,5 MB, así que el overlay libre ronda 12–13 MB (estimación, falta `df` en el equipo).
  - La partición `overlay` de 57,5 MiB es de stock y **no** se usa.
  - El paquete del feed (1.106.4) compila `tailscale`/`tailscaled` combinados con `ts_include_cli` y diez `ts_omit_*`. Su tamaño en arm64 **no está medido**.
- **Vías para que quepa:**
  1. Incluirlo en el squashfs (xz comprime más que el overlay).
  2. Más `ts_omit_*` (p. ej. SSH, Taildrop y Funnel, si no se usan).
  3. Quitar USB/ext4 (R10.3).
  4. Instalarlo en RAM solo para probar.
- **RAM [hipótesis]:**
  - El RSS de `tailscaled` no está medido en este equipo.
  - `GOMEMLIMIT` (p. ej. 20 MiB) y `GOGC` bajo en el init limitan el heap de Go.
  - Con r10, el margen en reposo es de MemAvailable ≈ 37–43 MB con `min_free` 16384, o más si se valida un valor menor.
- **Propuesta:** compilar el paquete aparte en r10.1, medir el tamaño, instalar en RAM y medir el RSS con `rd28-memsnap`. Integrarlo solo si queda margen.

### R10.8 Funciones que conserva r10

- **Red:** 4 bocas (`lan1` = boca 1 junto a RESET … `lan4`), todas LAN por defecto.
  - WAN DHCP o PPPoE con `rd28-wan set lanN dhcp|pppoe` o en LuCI (`luci-proto-ppp`, `ppp-mod-pppoe`).
- **Wi‑Fi:** Wi‑Fi 6 en las dos bandas con WPA2/WPA3 `sae-mixed` (`wpad-basic-mbedtls`).
- **Administración:**
  - LuCI en español por **HTTPS** (`luci-ssl`, redirección desde HTTP).
  - SSH solo en la LAN; aviso al entrar si root no tiene contraseña. No se fija ninguna contraseña en la imagen.
- **Servicios:** WoL (`etherwake` + `luci-app-wol`) y TUN (`kmod-tun`).
- **Protecciones de arranque:**
  - carga tardía de ath11k con cerrojo (`rd28-wifi`);
  - pstore;
  - protección de ranura en `sysupgrade`;
  - `rd28-bootcheck`.
- **Stock:** la ranura stock (`rootfs`, mtd18) no se toca nunca.

## R9. Diagnóstico en vivo de r7 y corrección del mapa de puertos

El 14/12/2026 se diagnosticó por SSH un RD28 con r7‑`lowmem` (initramfs, 3 h encendido, dos AP activos y **0 clientes**).
- Solo lectura, salvo una prueba de `vm.min_free_kbytes` de unos 25 s que terminó restaurado en 16384.
- No se escribió nada en flash ni en el entorno de U-Boot.
- Los datos en bruto quedan en local; incluyen MAC, por eso no van al repositorio.

### R9.1 `eth0` no es una boca: bucle a través del switch (error de diseño desde r5)

**Evidencia en vivo:**
- `eth0` y `lan5` (puerto 4 del YT9215) enlazan los dos a 100 Mbps.
- Sus contadores son espejo exacto: rx de eth0 = tx de lan5 = 987 313 bytes y 13 087 paquetes en cada sentido.
- En initramfs ambos estaban en `br-lan` y el STP del bridge tenía `eth0` en BLOCKING (estado 4). Era un bucle, contenido solo por STP.

**Evidencia de stock** (`/etc/config/port_map`):
- 4 bocas, "de arriba abajo 1–4": boca 1 = PHY3, boca 2 = PHY2, boca 3 = PHY1, boca 4 = PHY0.
- La boca 1 sale por `cpu_port 4` → `eth0` y las demás por `eth1`. Todas son `lan`; Xiaomi detecta la WAN por software.
- Es el mismo diseño que la placa de referencia CMCC MR3000D‑CI de OpenWrt: PHY4 del switch ↔ GE PHY, con `qcom,dac-preset-short-cable`.

**Consecuencias en r5–r8:**
- El DTS declaraba el puerto 4 como boca "lan5" y `board.d` ponía `wan = eth0`.
- En una instalación permanente, la WAN habría quedado **dentro de la LAN**: el GE PHY está unido por el switch a las bocas puenteadas. Además, ningún módem conectado a una boca habría llegado a una WAN real.
- **No instales r8 de forma permanente.**

**Corrección r9:**
- DTS: 4 bocas `lan1` (arriba) … `lan4` (abajo); el puerto 4 no se declara.
- `&ge_phy { qcom,dac-preset-short-cable; }`.
- `board.d`: `ucidef_set_interface_lan "lan1 lan2 lan3 lan4"`, **sin WAN por defecto**. Es lo seguro para la primera instalación; la WAN se asigna a una boca en LuCI.
- `uci-defaults` ya no mete `eth0` en `br-lan`.
- El CI comprueba las tres cosas.
- Usar `eth0` como segundo conducto CPU, como hace NSS‑EDMA en el CR880x, requiere soporte multi‑CPU en `yt921x`; queda pendiente.
- **Confirmado en el equipo (14/12/2026):**
  - El PC del diagnóstico está en la **boca 1**: numeración grabada en la carcasa, junto al botón RESET.
  - Las bocas 2–4 estaban vacías.
  - En vivo, el único puerto de usuario con enlace era el puerto 3 del switch (PHY3), es decir, `lan1` en r9.
  - Coincide con `port_map` (boca 1 = PHY3).
  - Las bocas 2–4 (PHY2/1/0) salen de `port_map` y aún no se han comprobado una por una.

### R9.2 Memoria: lo que es contabilidad y lo que es uso real

Medido en la instantánea:

| Dato | Valor |
|---|---|
| MemTotal | 182 328 kB |
| MemFree | 31 324 kB |
| MemAvailable | **9 700 kB** |
| Shmem (rootfs del initramfs) | 31 440 kB |
| Slab | 24 548 kB (no recuperable: 18 644 kB) |
| AnonPages | 5 680 kB |
| VmallocUsed | 8 008 kB |
| Suma de marcas `high` de las zonas | 24 704 kB |

**Prueba de `min_free_kbytes`** (`rd28-minfree-ab`, cada valor 5 s, mismo momento):

| min_free_kbytes | MemFree | MemAvailable | Σ high |
|---|---|---|---|
| 16384 (original) | 33 272 | 12 032 | 24 704 |
| 8192 | 37 756 | 28 804 | 12 416 |
| 4096 | 41 752 | 38 944 | 6 272 |
| 2048 | 44 312 | 45 224 | 3 200 |
| 16384 (restaurado) | 44 108 | 22 868 | 24 704 |

Se separan dos efectos:

1. **Contabilidad.** Unos 21,5 MB de la caída de `MemAvailable` son la reserva de las marcas de agua (Σ high pasa de 24 704 a 3 200 kB). Esa memoria nunca faltó.
2. **`MemFree` subió unos 11 MB y se quedó arriba** al restaurar 16384: `MemAvailable` pasó de 12,0 a 22,9 MB con el mismo valor.
   - La causa **no está probada**.
   - La candidata son las listas de páginas por CPU (PCP). Con 16384 su tope es de 2560 páginas por CPU, unos 10 MB cada una; tras la prueba tenían unas 500 páginas por CPU.
   - Falta el recuento anterior a la prueba, así que hay que repetirlo en squashfs: medir el recuento PCP, cambiar el valor y volver a medir.

- **Margen real** con 0 clientes: 31–44 MB libres. De lo usado, 31 MB son el rootfs en RAM del initramfs, que en squashfs no existe.
- No se recomienda bajar `min_free_kbytes` sin una prueba larga con tráfico: la reserva protege las asignaciones atómicas del refill RX de ath11k.
- La afirmación de R8.7 de que "Tailscale no cabe" se rebaja a **"no medido en squashfs"**.

**Pools DMA (medido):**
- `pool_size_dma` = 4 MiB, `pool_size_kernel` = 2 MiB y `pool_size_dma32` = 2 MiB: **8 MiB en total**. El pool `GFP_DMA` se duplicó.
- Encaja con lo que corrige 0828: el cargador MPD pide sus segmentos con `GFP_DMA` atómico, y los pools nunca se encogen.
- El techo del ahorro de `cpool512k` es de unos **6,5 MiB** (8 → 1,5), no los 4,5 estimados en R8.2.

**Slab:** este kernel no tiene `/proc/slabinfo` (`CONFIG_SLUB_DEBUG` desactivado), así que los 24,5 MB de Slab no se pueden repartir por caché. r9 añade `CONFIG_SLUB_DEBUG=y` (sin depuración activa) solo a la variante `pageowner`.

### R9.3 CPU e interrupciones

- **Todas** las IRQ de hardware (eth0, eth1 y las dos radios: CE, anillos DP y `DP_EXT_IRQ`) se atienden en la CPU0.
- Desde el arranque, TASKLET suma 1 062 633 en la CPU0 y 0 en la CPU1; NET_RX, 396 933 frente a 63 773. La CPU1 solo recibe trabajo por RPS (`rps_cpus` = 2 en eth0/eth1).
- `cpufreq`: una sola frecuencia disponible, 1 008 000 kHz (schedutil). No hay escalado que ajustar.
- r9 añade `rd28-irqaffinity show|split|reset`, solo en tiempo de ejecución y sin uso por defecto. `split` lleva las IRQ de la QCN6122 (GIC 448–460) a la CPU1.
- Con 0 clientes **no se puede medir** el efecto sobre el throughput: es una prueba A/B para el HANDOFF.
- También se vio `ath11k b00a040.wifi: tx completion for unknown msdu_id 0` (dos veces en 3 h, radio de 5 GHz).

## R8. Investigación de memoria y rendimiento; compilación de medida r8

r7 resolvió el arranque. Con el perfil lowmem funcionan las dos radios (HE80 MCS11, 1200,9 Mbps de enlace). Quedan tres problemas medidos por Qwen:

- El throughput bridged es de 35–36 Mbps.
- `MemAvailable` baja de 38,5 MB a menos de 10 MB en reposo con los AP activos.
- softirq y TASKLET se concentran en la CPU0.

Esta sección separa cada posible mejora, dice qué está **verificado offline** y qué es **estimación**, y asigna a cada una una variante de r8 para medirla contra `base`. Ningún ahorro de esta sección se ha medido en el router; no se suman.

### R8.1 Parches ath11k evaluados (aplicados sobre backports 7.2 + los 46 parches ath11k de OpenWrt + lowmem)

| Serie | ¿Aplica? | Dependencias | Decisión |
|---|---|---|---|
| **Monitor RXDMA diferido** (Sahil Bakshi, v2, 13/12/2026) | Sí, limpio con y sin lowmem | Ninguna. En el RD28 aplica de verdad: IPQ5018 y QCN6122 tienen `rxdma1_enable = true`, así que hoy el anillo de monitor se llena al iniciar cada radio | Variante **`monlazy`**. Con lowmem ese anillo ya es de 128 entradas por radio (4096 sin lowmem), así que el ahorro esperable es pequeño: **estimación ≤ ~0,7 MB** (128 × ~2,6 KiB × 2 radios). Lo de 36,8 MB del autor es con 4096 entradas y 512 MB |
| **RX fixes v4** (J. Bairaktaris, 14 parches; 11 de ath11k) | Los 11 de ath11k, limpios sobre lowmem | Ninguna | Variante **`rxfix`**. Dos corrigen **fugas de búferes RX**: 7/14 (un reap que acaba dentro de una MSDU) y 9/14 (MSDU cuya longitud acaba antes del último búfer). El resto: dirección DMA del reinyectado (10/14), límites de índices del HW (8/14 y 11/14), seguridad 4‑addr (3/14) y checksum (1/14). Que estas fugas expliquen la caída de `MemAvailable` es una **hipótesis**; se mide como pendiente de `MemAvailable` en el tiempo |
| **Serie RX v2** (10 parches: page_pool, tabla de IDs, prefetch…) | **No aplica sola.** Con los RX fixes v4 delante aplica entera, quitando solo el hunk de Kconfig (`select PAGE_POOL`; el kernel de qualcommax ya tiene `CONFIG_PAGE_POOL=y`) | **Depende de RX fixes v4**: 1/10 y 9/10 usan `ath11k_dp_rx_unmap_buf()` (fix 10/14) y 4/10 un accesor del fix 1/14. Es independiente de NSS, pero con offload Wi‑Fi NSS esta ruta RX del host no se usa | **No entra en r8.** Que `git apply` pase no prueba que compile. Falta comprobar si el `pool_size` del page_pool sigue los tamaños de anillo de lowmem (en tiempo de ejecución) o las constantes; el pool retiene páginas de orden 1, así que podría **costar** RAM. El autor mide −5 puntos de CPU a 850 Mbps, lo que no explica 35 Mbps. Además choca textualmente con `monlazy` en `dp_rx.c` |

### R8.2 Auditoría de memoria reservada (DT de stock frente al DTB de r7)

Las regiones `q6_*`, `m3_*` y `etr` de stock están **dentro** de `q6_mem_regions` y no se suman aparte.

| Región | Stock | r7 | Diferencia | Uso comprobado | Decisión |
|---|---|---|---|---|---|
| `nss@40000000` | 8 MiB | — | +8 MiB stock | Heap del núcleo NSS (firmware NSS de stock) | Sin NSS no hace falta. La rama NSS reserva 8 MiB, como stock |
| `tz_apps@4a400000` | — | 4 MiB | +4 MiB r7 | OpenWrt la añade en el parche 0817 ("needed for wifi to work") | **Se mantiene.** Stock no la reserva, pero no hay evidencia para quitarla |
| `uboot/bootloader@4a800000` | 2 MiB | 2 MiB | = | U-Boot | = |
| `sbl@4aa00000` | 1 MiB | 1 MiB | = | SBL | = |
| `smem@4ab00000` | 1 MiB | 1 MiB | = | SMEM (tabla de particiones, estado del Q6) | = |
| `tz@4ac00000` | **4 MiB** | **2 MiB** | +2 MiB stock | TrustZone. El `ipq5018.dtsi` upstream deja 0x4ae00000–0x4b000000 a Linux | Variante **`tz4m`** (cuesta 2 MiB). Es el sentido seguro; NSS-EDMA lo hace en sus placas Xiaomi |
| `q6_mem_regions@4b000000` / `wcss@4b000000` | 48 MiB | 48 MiB | = | Firmware Q6, IPQ5018 y QCN6122, volcados M3 y ETR | = |
| `rsvd1/rsvd2@4e000000` | 1 MiB | — | +1 MiB stock | Desconocido | Sin evidencia de uso no se reserva. Si pstore o el diagnóstico muestran corrupción en esa zona, sería la primera candidata |
| `ramoops@4ff00000` | — | 1 MiB | +1 MiB r7 | pstore (diagnóstico) | Se mantiene mientras haya fallos que investigar |
| **Total en la DDR** | **66 560 KiB** | **60 416 KiB** | | | |

**Pools DMA** (verificado en el código de 6.18, `kernel/dma/pool.c` y `direct.c`):

- `coherent_pool=` dimensiona **tres** pools atómicos: kernel, DMA y DMA32. Con 2M son 6 MiB preasignados, que pueden crecer (medido en r7: el pool DMA creció a 4 MiB, 8 MiB en total; ver R9.2); con 512K, 1,5 MiB.
- El techo del ahorro era de 4,5 MiB según el arranque; con el pool DMA medido a 4 MiB es de unos 6,5 MiB (R9.2). `rd28-memsnap` muestra las líneas `DMA: preallocated …` y `/sys/kernel/debug/dma_pools/*`.
- 512K solo es seguro con **0828**. El parche 0812 de OpenWrt (cargador MPD) pide los segmentos del firmware Q6 con `GFP_DMA` sin `__GFP_DIRECT_RECLAIM`, y `dma_direct_alloc()` los saca del pool atómico.
- **0828** (`patches/cpool/`) los pide con `GFP_KERNEL`:
  - aplica sobre 6.18.67 + 0805 + 0812;
  - los búferes salen entonces del asignador de páginas, como bloques contiguos de `get_order(tamaño del segmento)`, porque en este target no hay CMA (hay `COMPACTION=y`);
  - se liberan tras entregar cada segmento a TZ.
- Riesgo: es una asignación de orden alto en el momento de cargar el Wi‑Fi. Si falla, la carga del Q6 da error y no hay pánico; el cerrojo de `rd28-wifi` protege el siguiente arranque.
- Dos pasos: **`cpool2m`** (solo el parche) y **`cpool512k`** (parche más 512K).

### R8.3 Parámetros de stock comparados (rootfs y DT de stock del RD28)

| Parámetro | Stock Xiaomi | r7 (OpenWrt) | Acción en r8 |
|---|---|---|---|
| Arquitectura | **ARM32**: kernel 4.4.60 `arch=arm` y userland ELF32/EM_ARM | ARM64 (6.18) | Ver más abajo |
| `vm.min_free_kbytes` | **2048** (`sysctl.conf` pisa el 16384 de `init.d/sysctl`) | **16384** | Medida sin compilar: `rd28-minfree-ab` |
| `vm.panic_on_oom` | 2 | 0 (1 solo durante la carga del Wi‑Fi) | = |
| Firmware Wi‑Fi | `qcom,tgt-mem-mode = <2>` y paquete `kmod-qca-wifi-lowmem-profile` | Modo 1 | Variante **`fwmode2`**. El parche 903 de OpenWrt en modo 2 deja 8 vdevs y 128 peers como el modo 1, y quita la calibración coldboot. La mr80x-v2 de OpenWrt ya usa el modo 2 con las mismas direcciones BDF |
| Anillos de monitor (MP_256) | buf 128, dst 128, desc 4096, status 512; `num_monitor 0`; `full_mon_mode 0` | lowmem: buf 128, dst 128, status 512 | Ya equivalente |
| Peers y vdevs | 128 peers, 9 vdevs | Modo 1: 128 peers, 8 vdevs | = |
| Reciclador de skb | `max_skbs` 1024 (MP_512: 512 y 128 de reserva) | No existe en mainline | — |
| `nf_conntrack_max` | 16384 | Valor por defecto de OpenWrt | Sin cambio |
| Módulos | `qca_ol`, `umac`, `wifi_3_0`, `qdf`, `qca-nss-drv/dp`, `qca-ssdk`, `mem_manager` (QSDK) | ath11k y mac80211 upstream | No comparable módulo a módulo |

**ARM32 frente a ARM64.**
- Stock es 32 bits de punta a punta. En 64 bits cada puntero, `sk_buff` y `skb_shared_info` crecen.
- NSS-EDMA mide que un payload de 1984 + 64 bytes pedido con `kmalloc` ocupa 2368 bytes en arm64, que se redondean a 4096: el doble que en 32 bits. Eso afecta a los skb que salen de `kmalloc`.
- En **nuestro** ath11k sin NSS no aplica: los búferes RX (`DP_RX_BUFFER_SIZE` 2048 + 128 de alineación) salen de `__netdev_alloc_skb` → **page_frag**. Ocupan unos 2,6 KiB cada uno, en páginas de 32 KiB, sin redondeo a 4 KiB.
- Bajar el tamaño del búfer RX por debajo de 2048 rompería MSDU de 1500 B más descriptor. No se propone.
- OpenWrt no tiene un target de 32 bits para IPQ50xx (qualcommax es solo arm64). Portarlo sería un subtarget nuevo (ARCH=arm con el DTS arm64, SCM/PSCI de 32 bits, remoteproc multi‑PD en arm32): **fuera de alcance**, y no se cuantifica ahorro.

### R8.4 Caída de `MemAvailable` (38,5 → <10 MB): hipótesis y cómo se mide cada una

| Hipótesis | Mecanismo | Medición en r8 |
|---|---|---|
| A. Contabilidad de marcas de agua | `MemAvailable` resta las marcas `high` de cada zona, que salen de `min_free_kbytes` (16384 en r7) | `rd28-minfree-ab`: ajuste en vivo 16384/8192/4096/2048 y restauración. Si baja la reserva hay que vigilar fallos de asignación atómica en el refill RX (`dmesg`) en una prueba larga |
| B. Retención de page_frag | Los búferes RX comparten páginas page_frag de 32 KiB; un skb que vive mucho retiene la página entera (lo describe el parche 1/10 de la serie RX). No aparece en `Slab` | Variante **`pageowner`**: volcado de `/sys/kernel/debug/page_owner` y `scripts/page-owner-summary.py` (pilas por KiB y crecimiento entre dos volcados) |
| C. Fugas de búferes RX | Casos corregidos por RX fixes 7/14 y 9/14 | **`rxfix`** frente a `base`: pendiente de `MemAvailable` a 5 min, 1 h y 6 h con clientes |
| D. Raíz en RAM (initramfs) | `Shmem` de unos 31 MB = el propio rootfs | Medir en squashfs instalado. Las comparaciones entre variantes se hacen siempre en el mismo medio |
| E. Userland (hostapd, LuCI, conntrack) | — | `rd28-memsnap`: RSS por proceso, slab y módulos |

### R8.5 Variantes de r8 (cada una = `base` + un único cambio)

| Variante | Cambio | Qué mide |
|---|---|---|
| `base` | r7 lowmem + carga tardía del Wi‑Fi con cerrojo, herramientas de medida, WoL, iperf3 y ethtool | Referencia |
| `rxfix` | RX fixes v4 (11 parches ath11k) | Hipótesis C |
| `monlazy` | Monitor RXDMA diferido | ≤ ~0,7 MB (estimación) |
| `cpool2m` | 0828 | Que el Q6 cargue con `GFP_KERNEL` (paso previo) |
| `cpool512k` | 0828 + `coherent_pool=512K` | Ahorro real del pool (techo de 4,5 MiB, estimación) |
| `tz4m` | `tz_region` de 4 MiB, como en stock | Estabilidad (cuesta 2 MiB) |
| `fwmode2` | Modo 2 del firmware en las dos radios | Memoria y estabilidad del Q6 frente al modo 1 |
| `pageowner` | `CONFIG_PAGE_OWNER` + `page_owner=on` | Diagnóstico de B. Cuesta RAM (page_ext), así que sus cifras absolutas **no** se comparan con las demás |

El CI comprueba en cada variante que su cambio está presente y que no se ha colado en las demás:
- en las fuentes ath11k compiladas;
- en `mdt_loader.c` del kernel;
- en el `.config` del kernel;
- en el DTB descompilado.

### R8.6 Throughput de 35 Mbps: aislar antes de optimizar

- La prueba bridged iPhone → PC no separa radio, CPU y switch.
- El tráfico LAN↔LAN lo conmuta el YT9215 sin pasar por la CPU. Para cargar la CPU hace falta WAN ↔ LAN enrutado (en r9 la WAN es una boca del switch; ver R9.1), o Wi‑Fi ↔ cable.
- `rd28-irqwatch N` da durante la prueba:
  - el % de CPU por núcleo (usr/sys/irq/softirq);
  - el delta de cada IRQ por CPU, para ver si las de ath11k y la ethernet caen todas en la CPU0;
  - el delta de softirqs, el governor y la frecuencia, y el estado de packet steering.
- La IPQ5018 tiene dos A53 a 1,0 GHz como máximo; los 1008 MHz observados son ese máximo, no un límite.
- Packet steering (`network.globals.packet_steering`) queda como opción a medir, no por defecto.

### R8.7 Otros puntos

- **LuCI 403:** es la respuesta normal sin sesión, con cabecera `X-LuCI-Login-Required: yes` y el formulario de login, comprobado en la imagen r7. `rd28-diag` lo distingue de un 403 real.
- **Wake-on-LAN:** `etherwake` + `luci-app-wol` (es) en r8.
- **Tailscale:** el feed fijado trae 1.106.4, compilado con `ts_include_cli` y varios `ts_omit_*`. Es un binario Go de decenas de MB en flash; su consumo frente a la RAM libre **no está medido en squashfs** (R9.2). **No entra en r8**; solo `kmod-tun`. Se reevaluará cuando `MemAvailable` en reposo quede estable con margen.
- **`nand.sh` con `CI_UBIPART=rootfs_1`** (revisado en el árbol fijado): `nand_upgrade_prepare_ubi` borra y recrea `kernel`, `rootfs` y `rootfs_data` **solo** en el UBI de `rootfs_1`; si `ubiattach` falla, `ubiformat` también actúa solo sobre esa mtd. La ranura de stock (`rootfs`, mtd18) no se toca. Además, la protección de `platform.sh` rechaza el sysupgrade si la ranura de destino contiene `ubi_rootfs` o no está adjunta.
- **Rama NSS:** `claude/rd28-nss`, documentada en `docs/RD28_NSS_PLAN.md` de esa rama.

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
