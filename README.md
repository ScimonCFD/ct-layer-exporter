<p align="center">
  <img src="docs/images/banner.svg" alt="CT Layer Exporter — from CT volumes to build layers" width="100%">
</p>

<p align="center">
  <strong>Del volumen CT a las capas de fabricación, con una comparación visual en cada paso.</strong><br>
  Visor 3D · Cortes CT · Pulsos LPBF · Calibración por dos referencias
</p>

<p align="center">
  <a href="https://github.com/ScimonCFD/ct-layer-exporter/actions/workflows/windows.yml"><img alt="Windows build" src="https://github.com/ScimonCFD/ct-layer-exporter/actions/workflows/windows.yml/badge.svg"></a>
  <img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&amp;logoColor=white">
  <img alt="Desktop GUI" src="https://img.shields.io/badge/Desktop-PySide6-41CD52">
  <img alt="Languages" src="https://img.shields.io/badge/Idiomas-ES%20%C2%B7%20EN%20%C2%B7%20IT-168c94">
</p>

<p align="center">
  <a href="https://github.com/ScimonCFD/ct-layer-exporter/releases/latest"><strong>Descargar para Windows</strong></a>
  &nbsp;·&nbsp; <a href="#cinco-pasos-de-principio-a-fin">Cómo usarlo</a>
  &nbsp;·&nbsp; <a href="docs/manual.es.md">Manual completo</a>
  &nbsp;·&nbsp; <a href="docs/windows.md">Instalación y compilación</a>
</p>

---

**CT Layer Exporter** permite explorar una muestra escaneada, identificar qué posición Z corresponde a cada capa de impresión y exportar sus cortes. Las posiciones de láser de los logs ayudan a comparar la geometría planificada con el CT.

Se trabaja con tres vistas simultáneas: **el objeto 3D**, **el corte CT del plano seleccionado** y **los puntos de una capa del log**. Dos cortes reconocibles definen la numeración; una tercera capa permite revisar el ajuste.

![Tres vistas y comprobación de una capa con datos reales](docs/images/workflow-check.png)

<sub>Captura de la aplicación en Linux con datos reales. El flujo es el mismo en Windows. Las rutas personales se han sustituido por rutas de ejemplo; la correspondencia física se comprueba visualmente.</sub>

## Cinco pasos, de principio a fin

| Paso | Qué haces | Qué obtienes |
|:--:|---|---|
| **1 · Cargar CT** | Abres el proyecto `.vgl` y eliges el volumen de la muestra. | Un objeto 3D navegable y sus dimensiones físicas. |
| **2 · Logs y muestra** | Seleccionas los logs, el total de capas y la región de la muestra en la máquina. | La reconstrucción de puntos por capa, limitada a esa muestra. |
| **3 · Referencias** | Buscas dos cortes reconocibles, asignas sus números de capa y aplicas la numeración. | El origen, el sentido y el espaciado regular entre capas. |
| **4 · Comprobar** | Seleccionas otra capa y comparas el corte calculado con sus puntos del log. | Una comprobación visual independiente de las dos referencias. |
| **5 · Exportar** | Revisas las referencias, eliges la carpeta y exportas. | PNG, TIFF de 16 bits, correspondencias y metadatos. |

Puedes usar **Anterior / Siguiente** o ir directamente a un paso. Volver atrás conserva la calibración. El progreso y **Cancelar** siempre están visibles.

<details>
<summary><strong>Ver las pantallas de logs, referencias y exportación</strong></summary>

### Seleccionar la muestra en los logs

![Zona de la muestra y generación de figuras](docs/images/workflow-logs.png)

### Identificar las dos referencias

![Calibración usando dos cortes reconocibles](docs/images/workflow-references.png)

### Revisar y exportar

![Resumen de referencias y opciones de exportación](docs/images/workflow-export.png)

</details>

## Instalar en Windows

**Windows 10/11 de 64 bits. No hace falta instalar Python ni VGSTUDIO MAX.**

1. Abre [la última versión](https://github.com/ScimonCFD/ct-layer-exporter/releases/latest).
2. Descarga `CT-Layer-Exporter-1.0.0-Windows-x64-Setup.exe`.
3. Ejecuta el instalador y abre **CT Layer Exporter** desde el menú Inicio.

La instalación es por usuario y permite crear un acceso directo en el escritorio. También hay una edición **Portable.zip**: descomprímela por completo y abre `CTLayerExporter.exe`.

El programa empieza sin ningún CT precargado. Cada usuario aporta sus archivos. El instalador no incluye escaneos, logs ni configuraciones de la muestra. Los resultados de la edición instalada se guardan por defecto en `%USERPROFILE%\CT Layer Exporter\ct_export`; puedes elegir otra carpeta desde el paso 5.

Consulta [la guía de Windows](docs/windows.md) para compilar el instalador, verificar su checksum o localizar sus archivos.

## Lo que puedes hacer

- **Explorar en 3D:** arrastra desde cualquier parte del visor para girar; usa la rueda para acercar o alejar.
- **Elegir un corte:** escribe una Z en milímetros, mueve la barra o pulsa **Z mín / Z máx**. El plano y el CT se actualizan juntos.
- **Comparar con la impresión:** cambia la capa del log sin mover la Z mientras buscas una referencia. En el paso 4, la capa a comprobar actualiza tanto el corte calculado como el log.
- **Generar todas las figuras de pulsos:** un PNG por capa con la misma escala, además de un índice CSV y sus fuentes.
- **Ajustar la visualización:** cambia el contraste sin modificar las intensidades de los TIFF exportados.
- **Retomar el trabajo:** guarda y carga la configuración de la muestra.
- **Cambiar de idioma:** español, inglés o italiano, sin perder la Z ni las referencias. La preferencia se recuerda.

## Cómo se sitúan las capas

Si identificas la capa `A` en `Z_A` y la capa `B` en `Z_B`, el programa calcula:

```text
paso = (Z_B − Z_A) / (B − A)
Z(capa) = Z_A + (capa − A) × paso
```

**«Referencia 1» es la primera referencia guardada; no significa capa 1.** El número real se indica en **«Este corte corresponde a la capa»**.

Por ejemplo, identificar las capas **101 a 0,35 mm** y **766 a 20,10 mm** produce un paso de aproximadamente **29,699 µm**. Las posiciones anteriores y posteriores se extrapolan con ese mismo paso. Si una capa queda fuera del CT, se registra en el CSV sin fabricar una imagen vacía ni renumerar las demás.

También puedes usar el modo geométrico por extensión o un espesor esperado. Estos modos distribuyen las capas según una suposición; no identifican por sí solos las capas físicas.

## Tus archivos de entrada

| Fuente | Formato admitido |
|---|---|
| **CT** | Proyecto VGL con volumen completo UInt16, cortes XY gzip, paso uniforme y transformación de escena. Conserva su carpeta `[vg-data]`. |
| **Logs** | TSV `Packet data for layer N, laser 4.txt`, con `Demand X`, `Demand Y` y `Demand laser power (mean)`. |
| **Configuración** | JSON guardado por la herramienta; incluye rutas, ROI y referencias. |

El lector **no es un importador universal de VGL**: no interpreta máscaras de análisis, rejillas nativas oblicuas ni todos los formatos de volumen. Los objetos incompatibles se omiten con una explicación. Consulta [los formatos y límites](docs/manual.es.md#formatos-admitidos).

### Una ROI para la muestra, no para toda la plataforma

Los puntos del tercer panel se filtran por un rectángulo en **coordenadas de máquina**, independiente de las coordenadas del CT. Los valores iniciales de esta investigación son X `[-42.2, -26.7]`, Y `[39, 46]` mm. **Revísalos para cada muestra**: el programa no deduce la ROI automáticamente del escaneo.

Aquí «pulsos» designa las posiciones demandadas con potencia registrada mayor que cero. Son datos del log, no una medición del material consolidado. La calibración de Z no registra automáticamente X/Y; una superposición requiere una transformación CT → máquina adecuada.

## Qué se guarda

```text
capas_<fecha>/
├── PNG/                     Cortes visibles con el contraste elegido
├── TIFF16/                  Intensidades remuestreadas de 16 bits
├── comparaciones/           CT + puntos + superposición, si hay log y se solicita
├── configuracion.json       Fuentes, geometría y referencias
├── correspondencias.csv     Número de capa → Z, archivos y estado
└── estado.json              Resultado completo, cancelado o fallido
```

La generación de puntos crea una carpeta `pulsos_<fecha>/` con figuras, metadatos JSON por capa, `layers.csv` y `settings.json`. Los logs ausentes y las zonas sin pulsos tienen estados distintos. Cancelar conserva lo que ya se ha escrito.

## Ejecutar desde el código

Se recomienda **Python 3.11 de 64 bits** y una sesión gráfica.

```bash
git clone https://github.com/ScimonCFD/ct-layer-exporter.git
cd ct-layer-exporter
python -m venv .venv
```

Activa el entorno:

```bash
# Linux / macOS
source .venv/bin/activate
```

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

Después:

```bash
python -m pip install -r requirements.txt
python app.py
```

El instalador de Windows usa `launcher.py`, que prepara carpetas de usuario escribibles. Para desarrollo puedes abrir `app.py` directamente. Las rutas y las opciones de caché se detallan en el [manual](docs/manual.es.md#configuración-local-opcional).

## Desarrollo y pruebas

```bash
python -m unittest discover -s tests -p 'test_*.py'
```

Las pruebas cubren remuestreo CT, calibración, transformaciones, filtrado de logs, exportación parcial, navegación del flujo y cambio de idioma. El flujo de [GitHub Actions](https://github.com/ScimonCFD/ct-layer-exporter/actions/workflows/windows.yml) ejecuta las pruebas en Windows, empaqueta la aplicación y comprueba tanto el ejecutable portátil como la instalación y desinstalación.

**Construcción de Windows:** [guía de empaquetado](docs/windows.md) · **Uso detallado:** [manual en español](docs/manual.es.md)
