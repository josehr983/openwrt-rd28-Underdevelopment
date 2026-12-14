# Xiaomi RD28 — datos de placa ath11k

| Archivo | Origen en el firmware de stock | Radio | SHA256 (stock 2.5) |
|---|---|---|---|
| `bdwlan.b24` | `/lib/firmware/IPQ5018/WIFI_FW/bdwlan.b24` | IPQ5018 2,4 GHz | `631c79d6a82d8ac4182ac641fbaa2e171951c45baedde920a3c1161f9df68db9` |
| `bdwlan.b60` | `/lib/firmware/IPQ5018/WIFI_FW/qcn6122/bdwlan.b60` | QCN6122 5 GHz | `d3fe1b9e7684a3f96b2e151852138bcc6ee13ec1223a36db0fcc00d7f8a0e794` |

- Son los archivos genéricos de la imagen de stock, idénticos en todas las unidades RD28; no contienen MAC ni datos de la unidad.
- Su formato es WLAN.HK 2.5. `scripts/make-board2.py` los lleva al 2.7 que exige el firmware ath11k de OpenWrt:
  - **IPQ5018:** byte de esquema 0x45c 03→00 y checksum en 0x0A (XOR16 = 0xFFFF).
  - **QCN6122 c1** (por defecto): lo mismo. Las filas de potencia de 5 GHz del RD28 ya tienen las 14 columnas.
  - **QCN6122 c2** (alternativa, `rd28-bdf c2`): c1 + huecos de la tabla de sub-banda en 0x2760 rellenados con valores propios del RD28, sin superar el máximo de stock.
- La regla se validó reproduciendo byte a byte los BDF publicados del RD03v2 (`scripts/verify-bdf-lift.py`). La única parte de aquella conversión que usaba datos de otro router (las tablas de sub-banda del CMCC MR3000D-CI) **no** se aplica al RD28.
- La calibración individual de cada unidad no está aquí: vive en ART (0x1000 y 0x26800) y se carga en tiempo de ejecución.
