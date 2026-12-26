# Micro HDMI · Revisión de ingeniería del 26 de diciembre de 2026

**Encaje nominal verificado en dos modelos simplificados.** Ver [comprobación de la Pocket](POCKET_FIT.md) antes de fabricar.

**Pendiente de aprobación para fabricar.** Los resultados siguientes corresponden a los archivos de esta carpeta. El paquete Wi-Fi es distinto.

## 1. Protección ESD

Se verificó en la PCB la conexión de cada línea a su protector y a masa. D10–D17 usan [PESD0201V05](https://datasheet.lcsc.com/datasheet/pdf/e27a3d4a5e6577b6d2b86fc7dd4fb04e.pdf?productCode=C19626253) para TMDS. D18–D21 usan [ESD130-B1-W0201](https://www.infineon.com/assets/row/public/documents/30/49/infineon-esd130-b1-w0201-datasheet-en.pdf) para HPD, SCL, 5 V y SDA. Validar las huellas 0201 con montaje, la respuesta ESD del conjunto y las derivaciones a la cara posterior. CEC y Utility no se usan.

## 2. Alimentación

Se sustituyó F1 por [TPS22948](https://www.ti.com/lit/ds/symlink/tps22948.pdf) con limitación de corriente y protección inversa según la [guía HDMI de TI](https://www.ti.com/lit/an/snva412c/snva412c.pdf). U12 toma USB_VBUS en IN y ON. FLT queda sin monitorizar. C142 es de 1 µF y C143 de 18 nF. No hay elevador desde batería. Medir en J9 la tensión a 55 mA, verificar arranque, protección y retorno con USB desconectado y monitor conectado. Revisar también las rutas USB_VBUS y VBAT heredadas a la corriente máxima del sistema.

J1 a R13 en B.Cu usa 3,30 mm de pista de 0,95 mm y unos 0,84 mm de 0,44 mm. La estimación geométrica baja de 32 a unos 2,6 mΩ a 20 °C usando cobre de 35 µm y resistividad de 0,0172 Ω·mm²/m. No incluye contactos, soldaduras ni tolerancias. La medida de U8 llega a R13 por una rama independiente. Verificar caída, temperatura y lectura de corriente bajo carga.

## 3. Apilado propuesto para cotización

Ocho capas ENIG, espesor nominal de 1,20 mm en PCB y gbrjob. La suma incluye 0,02 mm de máscaras y núcleo central de 0,32 mm. Este núcleo es una propuesta de diseño. No asumir que corresponde al código comercial de la placa Wi-Fi.

Solicitar a fábrica el apilado real, cobre terminado, tolerancias y cálculo de 100 Ω diferenciales para F.Cu sobre In1 y para In2 junto a In1. Confirmar relleno y tapado de vías en pad de 0,15 mm, en particular en J9, y compatibilidad de los contactos de borde. Ver [capacidades de JLCPCB](https://jlcpcb.com/capabilities/pcb-capabilities).

La sección diagonal principal mide 0,105 mm de ancho y 0,2828 mm entre centros. La estimación cuasiestática de un par aislado da 101,6 a 101,9 Ω con mallas de 4 a 1 µm. El ejemplo interior a 0,4 mm entre centros da 100,9 Ω. El modelo omite pares vecinos, vías, discontinuidades, pérdidas y tolerancias. Revisar diafonía, continuidad de planos y retardos antes de liberar la placa.

## 4. Montaje y carcasa

Los STL pasaron las pruebas de malla y de intersección nominal de las envolventes definidas en tools/gen_hdmi_shell.py. La cara frontal de la PCB se supone en el plano de unión. El STEP de J9 mide 6,5 × 7,5 × 2,9 mm. La abertura de 8 mm deja 0,75 mm por lado. La cubierta frontal elevada requiere revisar los soportes de impresión. El SCAD no se compiló.

J1 y J3 se montan en fábrica en la cara posterior. Se eliminó la cubierta delantera de J1. El modelo acodado y la nueva tapa trasera se describen en [la comprobación de encaje](POCKET_FIT.md). J1 usa pin 1 VBAT y pin 2 BAT_N. J3 usa L, R, SNS y GND en orden. Verificar polaridad del arnés antes de conectar la batería. La PCB no tiene pasos para los tornillos heredados. Se eliminaron esas aberturas. Queda por definir y probar la fijación de las tapas y de la placa. Ensayar la muestra con cable, interruptor, aislamiento, holgura de batería, arneses y consola reales.

## 5. Exportación y pruebas

KiCad 10.0.9 dio cero infracciones DRC activas, cero desconexiones y cero discrepancias de esquema. ERC dio cero errores y cuatro avisos heredados de WIFI_ANT y U6. El ZIP contiene 17 archivos con ocho cobres, máscaras, pastas, serigrafías, contorno, taladro y gbrjob. El inventario de 52 líneas incluye 212 componentes y coincide con CPL y PCB. Todos tienen código LCSC. J5 es el borde de la placa y U11 y la antena requieren una operación adicional en fábrica, detallada en [ASSEMBLY.md](ASSEMBLY.md). Verificar disponibilidad, equivalencias y orientación en el visor de montaje antes de pagar.

Para repetir las pruebas ver [instrucciones](../README.md). SHA256SUMS permite comprobar la versión de los archivos desde esta carpeta con `shasum -a 256 -c SHA256SUMS`.
