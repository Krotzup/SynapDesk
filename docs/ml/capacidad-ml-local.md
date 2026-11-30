# Medición local de capacidad ML y acceso a Gemini

## Capacidad en un proceso Linux

El 29-11-2026 se midieron el clasificador V2 `20261129222637` y
MiniLM multilingüe, revisión `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`.
El ensayo usó contenedores locales Linux amd64, Python 3.12.16,
scikit-learn 1.9.1, joblib 1.6.0, Torch 2.14.0+cpu, sentence-transformers
5.1.2 y transformers 4.57.1. Cada proceso tuvo 1 CPU, 2 GiB de límite
de memoria y un hilo de cómputo. El modelo y el caché se montaron en modo
de solo lectura y el contenedor se ejecutó sin red.

La primera inferencia se midió después de cargar el modelo. Luego se
midieron 30 llamadas secuenciales y 20 llamadas en cinco tandas de cuatro
simultáneas. Cada perfil usó la misma entrada sintética y un proceso nuevo.
El perfil combinado ejecuta clasificación y embeddings en cada llamada.

| Perfil | RSS base / carga / pico (MiB) | Carga (ms) | Primera (ms) | Secuencial p50 / p95 (ms) | Concurrente p50 / p95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Clasificador | 23,18 / 171,31 / 185,69 | 7.869,73 | 131,01 | 30,66 / 57,17 | 56,65 / 93,17 |
| Embeddings | 23,12 / 736,55 / 833,68 | 80.047,67 | 9.941,86 | 252,87 / 429,78 | 513,89 / 1.085,46 |
| Combinado | 22,84 / 754,68 / 855,18 | 10.725,19 + 105.019,40 | 5.355,44 | 135,32 / 209,19 | 392,79 / 615,49 |

**Latencias.** Se ejecutó una sola corrida por perfil. El estado de la caché y
la carga del equipo pueden variar entre corridas, por lo que estas latencias
no permiten comparar perfiles. Para compararlos, repetir cada perfil bajo las
mismas condiciones y reportar la mediana por métrica.

Los embeddings solos y el perfil combinado superan el límite de **512 MB** del
Web Service Free. Ese plan ofrece **0,1 CPU**. El clasificador aislado queda
por debajo del límite de memoria.
Queda por medir FastAPI completo con sesión, base de datos y carga
representativa antes de habilitarlo.
[Planes de cómputo de Render](https://render.com/docs/compute-plans)

### Reproducción

Usar Linux con los requisitos de backend, ML y recuperación instalados.
En la imagen de medición se instaló la variante CPU de Torch 2.14.0 antes de
resolver los requisitos ML y semánticos fijados. Preparar el modelo de
embeddings en caché y montar el Joblib de confianza y las fuentes del
repositorio en solo lectura. Ejecutar cada perfil en un proceso nuevo
con los límites indicados. La CLI usa el adaptador del backend para verificar
el SHA-256 antes de cargar el Joblib.

```bash
export PYTHONPATH=backend:.
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -m herramientas.medir_capacidad_ml classifier --artifact "$ARTEFACTO" --sha256 "$HUELLA"
python -m herramientas.medir_capacidad_ml embeddings
python -m herramientas.medir_capacidad_ml combined --artifact "$ARTEFACTO" --sha256 "$HUELLA"
```

## Acceso y cuotas de Gemini

América confirmó en Google AI Studio que el proyecto **SynapDesk Gemini**
figuraba en el nivel **Free** el **30-11-2026**. Los límites observados para
`gemini-3.5-flash-lite` coinciden con el registro del **17-11-2026**.

| Cuota | Uso máximo mostrado en los últimos 28 días | Límite al 30-11-2026 |
| --- | ---: | ---: |
| Solicitudes por minuto (RPM) | 10 | 15 |
| Tokens de entrada por minuto (TPM) | 7,61 mil | 250.000 |
| Solicitudes por día (RPD) | 30 | 500 |

AI Studio muestra los límites por proyecto. Volver a consultarlos al
programar la prueba de generación.
[Límites de Gemini](https://ai.google.dev/gemini-api/docs/rate-limits)

El 29-11-2026 el endpoint de metadatos autenticado devolvió
`models/gemini-3.5-flash-lite`, versión `3.5-flash-lite-07-2026`, con soporte
de `generateContent` y `countTokens`. La consulta confirmó el acceso al
modelo mediante la API.
[Referencia de modelos](https://ai.google.dev/api/models)

Para repetir la consulta de metadatos, cargar la clave del proyecto en la
variable de entorno `GEMINI_API_KEY`.

En Windows (PowerShell):

```powershell
if (-not $env:GEMINI_API_KEY) { throw 'Falta GEMINI_API_KEY' }
$uri = 'https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite'
Invoke-RestMethod -Uri $uri -Headers @{ 'x-goog-api-key' = $env:GEMINI_API_KEY } |
    Select-Object name, version, supportedGenerationMethods
```

En Linux o macOS (Bash o Zsh, con `curl` y `python3`):

```bash
(
  : "${GEMINI_API_KEY:?Falta GEMINI_API_KEY}"
  uri='https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite'
  metadata=$(
    printf 'x-goog-api-key: %s\n' "$GEMINI_API_KEY" |
      curl --disable --fail --silent --show-error --header @- "$uri"
  ) || exit
  printf '%s\n' "$metadata" | python3 -c '
import json
import sys

metadata = json.load(sys.stdin)
fields = ("name", "version", "supportedGenerationMethods")
print(json.dumps({field: metadata[field] for field in fields if field in metadata}, indent=2))
'
)
```

Esta solicitud solo obtiene metadatos del modelo. La configuración para generar
respuestas y los requisitos para enviar datos están en el
[contrato de recomendaciones RAG](../contratos/recomendaciones-rag-v1.md).

### Prueba puntual de generación

El 30-11-2026 a las 12:28 de Santiago se ejecutó una solicitud al proyecto
**SynapDesk Gemini** con `gemini-3.5-flash-lite`, el prompt `SYS-RAG-002`
y el [caso sintético R01](../../ml/prototypes/rag/README.md). Se usó el
evaluador del piloto con contexto preparado, un tiempo de espera de 30 s
y sin reintentos.

| Caso | Latencia | Tokens de entrada | Tokens de salida | Tokens totales | Resultado |
| --- | ---: | ---: | ---: | ---: | --- |
| R01 | 1,877 s | 372 | 34 | 406 | Borrador con la cita esperada. Cero errores en una solicitud. |

Esta observación verifica que el proyecto puede generar un borrador para
R01. Para estimar latencias representativas o fijar límites globales y
por usuario se requiere una muestra más amplia.
