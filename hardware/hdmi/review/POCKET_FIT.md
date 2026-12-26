# Encaje con Analogue Pocket · Revisión con J1 acodado

El [plano oficial de Analogue](https://images.analogue.co/desktop_technicaldrawing.196a68ccaf8e9391193885fe21888da0.png?w=1920&q=90&fit=max&cs=origin&auto=format&s=6de24e4a611f9903af29cf54a206e571) indica 88,5 × 149,5 × 22 mm. La anchura útil, la profundidad de la ranura y la posición del asiento del cartucho carecen de cotas en ese dibujo. El render del proyecto usaba 88 × 149 × 22 mm y una ranura supuesta de 61 mm.

## Cambios

El [JST S2B-PH-K-S](https://www.lcsc.com/product-detail/C173752.html) queda en la cara trasera de la PCB con la boca orientada hacia los contactos del cartucho. El pin 1 pasó de (52, 44) a (54,5, 40,25) mm. El pin 2 queda en (52,5, 40,25) mm. J3 pasa a la cara posterior conservando los cuatro taladros. Ambos se suministran montados. Se verificaron las orientaciones con los STEP de J1, J3 y J9 exportados por KiCad.

La carcasa prescinde del saliente delantero de 10,5 mm. La lengüeta mide 60,5 × 7,8 mm en sección. El cuerpo trasero de 73 mm empieza a 26,1 mm de la base. La tapa de batería se instala desde atrás. El grosor en la zona de la batería es 24,9 mm, incluyendo la tapa. En la visera superior llega a 27,9 mm. La anchura de la entrada posterior es de 70,3 mm y su longitud es de 50,5 mm para un paquete nominal de 68 × 50 × 7 mm.

## Simulación

Ejecutar `python3 tools/check_pocket_fit.py` desde la raíz con NumPy y manifold3d. Se ensayan los sólidos de las tres piezas, la placa y las envolventes declaradas en el generador. La simulación supone la base a 86 mm del borde inferior de la consola y entrada recta. La ranura del modelo presenta un labio de 1,8 mm en los primeros 26 mm. El segundo escenario omite ese labio.

| Escenario hipotético | Intersección | Holgura lateral por lado | Margen hacia el fondo | Separación de las alas |
|---|---:|---:|---:|---:|
| Ancho 61 mm, fondo 9,8 mm, unión 5,8 mm | 0 mm³ | 0,25 mm | 0,10 mm | 0,70 mm |
| Ancho 63 mm, fondo 12 mm, unión 3,9 mm | 0 mm³ | 1,25 mm | 4,20 mm | 2,60 mm |

## Prueba física pendiente

El modelo no certifica la ranura. La base de los jacks MIDI coincide con el borde superior teórico de la consola. Probar sin forzar la inserción y revisar contactos, botones y tolerancias. No se ha simulado el cable HDMI conectado. La pared lateral de la consola podría impedir su acceso con el cartucho insertado. Comprobar también el acceso a SW1.

Imprimir front, back y lid. Los dos cuerpos del archivo pair no incluyen la tapa. Verificar la salida de audio, el enchufe JST, los radios de curvatura y el aislamiento. Se reservan 4 mm junto a la boca de J1 para la parte expuesta del enchufe, con un paso hacia la cámara posterior. Usar una maqueta inerte de la batería para comprobar el espacio. El cierre usa superficies planas para unión y requiere validar la fijación. No hay tornillos pasantes.
