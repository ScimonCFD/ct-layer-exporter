[← Volver al README](../README.md)

# CT Layer Exporter

Aplicación de escritorio para visualizar un volumen CT, extraer cortes por capa de fabricación y comparar su geometría con las posiciones demandadas registradas por la máquina LPBF.

## Instalación y ejecución

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Necesita una sesión gráfica. El repositorio contiene únicamente código; cada usuario aporta sus CT, logs y calibración. No necesita VGSTUDIO MAX instalado.

## Uso

La barra superior muestra cinco pasos. Use **Anterior / Siguiente** o pulse un paso directamente. Cada paso agrupa sus controles en el panel izquierdo y muestra una instrucción. Navegar conserva el objeto, la Z y la calibración. Los tres visores se mantienen juntos. La barra de progreso y **Cancelar** permanecen visibles durante cualquier operación.

1. **Cargar CT:** elegir un `.vgl` y seleccionar el volumen completo compatible. Mantener `[vg-data]` junto al proyecto. Al leerlo se genera la superficie 3D y se calculan los límites X/Y de solo lectura.
2. **Logs y muestra:** indicar el número total de capas, elegir la carpeta de logs y revisar la ROI en coordenadas de máquina. Opcionalmente generar las figuras de pulsos para todas las capas.
3. **Referencias:** elegir una capa del log y recorrer Z hasta reconocer su corte CT. Asignar el número de capa y guardar la referencia 1. Repetir con otra capa, guardar la referencia 2 y pulsar **Aplicar numeración de capas**. Ambas referencias determinan el paso regular y el sentido. Los parámetros de altura y contraste están disponibles en este paso.
4. **Comprobar:** elegir una tercera **Capa a comprobar**, distinta de las referencias. Este control mueve el corte CT a su Z calculada y selecciona esa misma capa del log. Comparar las formas en los paneles segundo y tercero. **Vista previa** permite generar la comparación adicional; una superposición solo es válida si hay alineación X/Y configurada. Si hace falta, volver al paso 3 y ajustar las referencias. La aplicación no declara una coincidencia automática.
5. **Exportar:** revisar el resumen de numeración y las referencias, elegir la carpeta de salida y pulsar **Exportar capas**. Se procesan siempre las capas 1 a N. Las posiciones fuera del CT se registran en el CSV sin imagen. Cada ejecución crea una carpeta nueva con PNG, TIFF de 16 bits, configuración, correspondencias y estado final; opcionalmente genera comparaciones.

El modo geométrico sin referencias sigue disponible en el paso 3: coloca la capa 1 al inicio del CT según el sentido seleccionado. Cambiar de paso no activa ni sustituye una calibración. **Guardar configuración / Cargar configuración** están disponibles bajo los controles de navegación.

Arrastrar con el botón izquierdo desde cualquier parte del visor 3D permite girar la pieza. La rueda acerca o aleja. Ajustar el umbral y pulsar **Actualizar visor 3D** si hace falta. Sin una alineación cargada, los cortes usan coordenadas de escena CT; una configuración puede aportar la transformación CT → máquina.

El visor 3D usa datos reducidos únicamente para dibujar. La extracción usa el volumen original e interpolación lineal. El umbral 3D no segmenta ni modifica los cortes exportados.

## Idioma

El selector **Idioma / Language / Lingua**, en la parte superior, permite cambiar entre **Español**, **English** e **Italiano** sin reiniciar la herramienta ni modificar la Z, las referencias, los límites o la exportación en curso. Traduce controles, avisos y progreso. Las figuras nuevas usan el idioma seleccionado al iniciar su generación; los archivos ya exportados se conservan.

La preferencia se guarda en `ct_export/ui_preferences.json` dentro del espacio de trabajo y se recupera al abrir la herramienta. Se puede cambiar su ubicación con `CT_EXPORT_UI_PREFERENCES` o forzar un idioma de inicio con `CT_EXPORT_UI_LANGUAGE=es`, `en` o `it`. La preferencia es independiente de la configuración geométrica del CT.

## Calibrar la numeración con cortes reconocibles

La pestaña **Objeto 3D · corte CT · pulsos** muestra tres paneles simultáneos: el objeto con su plano amarillo, la imagen extraída directamente del CT en esa misma Z y los puntos reconstruidos del log de una capa elegida. La barra Z y el campo **Escribir Z del plano (mm)** mueven el plano y el corte juntos. **Ir a Z**, **Z mín** y **Z máx** permiten elegir una posición directamente. En el paso 4, cambiar **Capa a comprobar** actualiza el plano y el CT según la numeración actual y selecciona el log de esa capa.

1. Recorrer Z hasta reconocer un corte, por ejemplo la marca «7» de la capa 766.
2. Indicar **Este corte corresponde a la capa** y pulsar **Guardar referencia 1**.
3. Buscar otro corte reconocible, indicar su número y pulsar **Guardar referencia 2**.
4. Pulsar **Aplicar numeración de capas**. El programa calcula el paso y el sentido usando ambas referencias.
5. Verificar una tercera capa con los logs.

La referencia se vincula al corte CT realmente visible. Mientras se calcula otro corte, se impide asignarlo. Dos números iguales o dos posiciones Z iguales se rechazan. **Calibrar con cortes CT…** lleva a estos mismos paneles.

El ajuste es lineal: `Z = Z_A + (capa − capa_A) × (Z_B − Z_A)/(capa_B − capa_A)`. Determina el desplazamiento, el sentido y el paso efectivo en Z; no registra por sí solo X/Y ni confirma identidad física. Las capas fuera del intervalo A/B son extrapoladas. La interfaz avisa si parte del rango 1–N sale del volumen.

Al aplicarlo, **Paso para exportar** cambia a **Usar dos cortes identificados**. La altura total/N queda como información, no reemplaza la calibración. El espesor esperado no se modifica. **Guardar configuración** conserva ambas referencias; cambiar de objeto las desactiva. **Quitar calibración de capas** vuelve a la distribución geométrica por la extensión CT.

Durante la exportación, la barra muestra porcentaje y capas procesadas sobre el total, por ejemplo `42% · 322/766 capas procesadas`. Avanza cuando termina cada capa, después de guardar sus imágenes y su comparación si corresponde. Las capas fuera del CT también cuentan como procesadas porque quedan registradas en el CSV sin imagen. Mientras se prepara el volumen se muestra un indicador de actividad; al cancelar se conserva el progreso parcial.

## Figuras de pulsos por capa y tercer panel

El tercer panel tiene un selector **Capa del log** independiente de la Z del CT. Al cambiarlo, se genera su figura automáticamente; **Mostrar pulsos** permite actualizarla. El número también aparece en **Este corte corresponde a la capa**, pero cambiarlo no guarda una referencia ni modifica la numeración. Explore la Z y compare formas antes de pulsar **Guardar referencia**. Las figuras permanecen en coordenadas de máquina; no se aplica una alineación automática con el CT.

En el **paso 2 · Logs y muestra**, seleccione la carpeta de logs y revise la zona de la muestra. Los límites iniciales vienen de `GCodeProcessorV2/intertrack_delta_t.py`: X `[-42.2, -26.7]`, Y `[39, 46]` mm. Estos cuatro límites son el filtro de los logs; los límites del volumen CT siguen siendo automáticos. La zona se conserva al guardar la configuración. Para otra muestra se debe seleccionar su zona, ya que su posición en la plataforma no puede deducirse solo del CT.

**Generar figuras de todas las capas** genera las capas 1 a N sin necesitar cargar un CT. Usa la carpeta de salida del paso 5 y crea un subdirectorio `pulsos_<fecha>` con:

- `layer_XXXX_roi_points.png`: una figura con límites y escala constantes para todas las capas.
- Un JSON por figura con capa, zona, número de puntos y archivo fuente.
- `layers.csv`: índice con estados `ok`, `empty_roi` o `missing_log`.
- `settings.json`: parámetros utilizados.

La barra muestra el progreso y **Cancelar** conserva las figuras completas y el índice parcial. **Abrir última exportación** abre el resultado. Para los datos originales se pueden reutilizar las coordenadas NPZ extraídas existentes si cubren toda la zona solicitada; en los demás casos se leen los logs TSV. La lectura de un log grande puede tardar.

Aquí «pulsos» designa las muestras de `Demand X/Y` con `Demand laser power (mean) > 0`, filtradas por la zona. No se unen puntos de capas distintas ni se infiere la geometría real fundida o el número de eventos físicos de pulso a partir de estas posiciones.

## Correspondencia con las capas

En el modo geométrico sin referencias:

```text
Z_CT = Z_inicio_CT + sentido × (capa − 1) × paso_elegido
XY_máquina = rotación(XY_CT) + traslación
```

En este modo, la capa 1 se coloca en el primer plano del volumen CT (o en el último si el sentido es −Z). Con dos referencias se usa el ajuste lineal descrito arriba; la capa 1 puede quedar fuera del CT. Se usan los límites de los centros de vóxel, no una detección del primer material fabricado. La vista previa permite inspeccionar cualquier capa entre 1 y N.

El panel muestra la **extensión Z del CT**, el **número total de capas**, la **altura por capa calculada** y la **altura esperada** introducida por el usuario. Para N capas con sus centros en ambos extremos, el paso calculado es `extensión Z / (N − 1)`.

El selector **Paso para exportar** elige explícitamente entre el paso calculado, el esperado y el ajustado con dos cortes identificados. Por defecto, una sesión nueva usa el calculado para repartir todas las capas sobre el volumen. Las configuraciones antiguas conservan su paso esperado. El campo **Paso efectivo de exportación** indica cuál se utilizará. Un aviso muestra diferencias absolutas y porcentuales cuando el paso calculado y el esperado no coinciden (tolerancia numérica de 0,001 µm). El valor esperado no se sobrescribe. Ambos valores, el modo elegido, las referencias y la extensión se guardan en los metadatos.

Usar el paso calculado es una distribución geométrica estimada, no una medición del espesor real. Usar el esperado conserva ese espesor y puede dejar capas fuera del CT. La interfaz indica la cobertura y los cortes fuera del volumen quedan registrados sin imagen.

Una sola muestra puede tener aire, soportes o recortes en el volumen. Este origen automático es una suposición configurable: no demuestra que el límite del volumen sea la capa física 1. No se deduce automáticamente la identidad física de la muestra ni el sentido de fabricación. La coincidencia geométrica puede ser ambigua en piezas simétricas. Las salidas documentan que la correspondencia configurada no está validada independientemente.

Los puntos del log son posiciones demandadas; no prueban por sí solos que se haya consolidado material en esas posiciones. Las comparaciones usan coordenadas numéricas, no capturas de figuras.

La extensión X/Y usa la envolvente del volumen completo transformado, incluidos posibles márgenes de aire, no una segmentación del material. La aplicación no deduce automáticamente la posición de esa muestra en la plataforma de fabricación. Sin alineación CT → máquina, las superposiciones con los logs no están registradas. Las configuraciones antiguas conservan su transformación, pero sus recortes X/Y manuales se sustituyen por la extensión completa del objeto.

## Formatos admitidos

- VGL con un volumen UInt16 en una secuencia de archivos gzip, un corte XY completo por archivo, paso uniforme y transformación de objeto a escena.
- Logs TSV `Packet data for layer N, laser 4.txt`, con columnas `Demand X`, `Demand Y` y `Demand laser power (mean)`.
- Los objetos con máscaras de análisis se excluyen: este lector no interpreta sus máscaras y no debe sustituirlos silenciosamente por el volumen completo.
- No es un lector universal de VGL. No admite STL, todas las codificaciones CT, escenas con rejillas nativas oblicuas ni reproducción del render/anotaciones de VGSTUDIO.
- El orden de bytes es configurable; puede no estar especificado en el proyecto original.

Los planos fuera del volumen quedan registrados en el CSV sin imagen. Si falta el log, el corte CT puede exportarse y la ausencia se registra. Cancelar conserva los resultados parciales y su estado; no modifica las fuentes.

## Configuración local opcional

**Guardar configuración** produce un JSON que incluye fuentes, total de capas, origen CT, paso elegido y transformación XY. Las configuraciones antiguas pueden cargarse, pero sus campos de primera/última capa y referencia manual se sustituyen por el rango 1 a N y el origen CT. Esos archivos contienen rutas locales y no deben subirse al repositorio.

Variables de entorno opcionales:

| Variable | Uso |
|---|---|
| `CT_EXPORT_WORKSPACE` | Carpeta de trabajo inicial |
| `CT_EXPORT_PROJECT` | Proyecto precargado en el campo de ruta |
| `CT_EXPORT_PRESET` | JSON local que se carga al iniciar |
| `CT_EXPORT_CACHE` | Directorio de caché de volúmenes; por defecto, directorio temporal del usuario |
| `CT_EXPORT_NATIVE_CACHE` | Caché NPY existente opcional |
| `CT_EXPORT_CACHE_MANIFEST` | Metadatos de la caché existente: `project`, `grid`, `spacing`, `files`; se cotejan antes de reutilizarla |

En el JSON se pueden configurar también `reference_figures` (figuras `layer_NNNN_roi_points.png`) y `extracted` (NPZ del análisis previo). Sin esos datos se leen directamente los TSV. Las figuras y las cachés no se incluyen aquí.

## Pruebas

```bash
python -m unittest discover -s tests -p 'test_*.py'
```

Comprueban interpolación con un campo analítico, rotación y traslación, referencia Z, sentido de avance, planos fuera del volumen, cancelación, logs ausentes, protección contra sobrescritura y transformación de la superficie 3D. Para una prueba de interfaz sin escritorio puede usarse `QT_QPA_PLATFORM=offscreen`; para el uso normal hace falta una sesión gráfica.
