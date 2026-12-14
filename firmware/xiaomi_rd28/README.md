# Xiaomi RD28 — datos de placa ath11k (BDF genéricos de stock)

| Archivo | Origen en el firmware de stock | Radio | SHA256 |
|---|---|---|---|
| `bdwlan.b24` | `/lib/firmware/IPQ5018/WIFI_FW/bdwlan.b24` (= `bdwlan.bin`) | IPQ5018 2,4 GHz (board-id 0x24) | `631c79d6a82d8ac4182ac641fbaa2e171951c45baedde920a3c1161f9df68db9` |
| `bdwlan.b60` | `/lib/firmware/IPQ5018/WIFI_FW/qcn6122/bdwlan.b60` (= `bdwlan.bin`) | QCN6122 5 GHz (board-id 0x60) | `d3fe1b9e7684a3f96b2e151852138bcc6ee13ec1223a36db0fcc00d7f8a0e794` |

- Son archivos de la imagen de firmware de solo lectura, idénticos en todas las unidades RD28. Se comprobó que **no contienen** ninguna MAC del equipo ni la OUI de Xiaomi.
- La **calibración individual** de cada unidad **no** se publica. Vive en la partición ART del router (0x1000 a 2,4 GHz y 0x26800 a 5 GHz) y OpenWrt la lee en tiempo de ejecución (`/etc/hotplug.d/firmware/11-ath11k-caldata`).
- `scripts/make-board2.py` empaqueta cada BDF en un `board-2.bin` con el nombre `bus=ahb,qmi-chip-id=0,qmi-board-id=255,variant=Xiaomi-RD28` (más el nombre sin variante como respaldo), con la misma convención que el resto de placas IPQ5018/QCN6122 de OpenWrt.
