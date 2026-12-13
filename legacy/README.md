# legacy/ — archivos del port original (NO usar)

Se conservan solo como referencia de auditoría. Fueron reemplazados por:

| Original | Problema | Reemplazo |
|---|---|---|
| `qcom-ipq5018-rd28.dts` | Ruta y nombre incorrectos; nodos del kernel QSDK de Xiaomi (`dp1`, `dp2`, `ess_switch`, `wifi0`) que no existen en OpenWrt mainline; QCN6122 descrito como PCIe; MACs codificadas | `target/linux/qualcommax/dts/ipq5018-rd28.dts` |
| `rd28_device_makefile.mk`, `patch_openwrt.py` | Paquete `ipq-wifi-xiaomi_rd28` inexistente; inserción en `02_network` que nunca coincidía (no hay caso `*)`) y fallaba en silencio | `scripts/apply-rd28.py` |
| `11-ath11k-caldata-rd28` | Rutas de firmware que ath11k no lee; offset 5 GHz 0x28000 (mainline usa 0x26800) | caso `xiaomi,rd28` en `11-ath11k-caldata` |
| `openwrt.config` | Sin LuCI/initramfs | `config/rd28.diffconfig` |
| `flash_rd28.py`, `ssh_router.py` | Contenían la contraseña root del router en texto plano (eliminada; **cámbiala en el router**). `flash_rd28.py` hace `ubiformat` con `-O 2048` y pone a 0 los contadores de fallo: no usar | `HANDOFF_QWEN.md` |
| `wsl_build_setup.sh` | `feeds install -a` (origen de las dependencias circulares Qt5/Qt6) | `.github/workflows/build-rd28.yml` |
