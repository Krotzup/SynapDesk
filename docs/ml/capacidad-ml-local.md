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

Los embeddings solos y el perfil combinado superan el límite de **512 MB** del
Web Service Free. Ese plan ofrece **0,1 CPU**. Se ejecutó una corrida por
perfil con 1 CPU. Las latencias pueden variar por caché y carga del equipo
entre corridas. El clasificador aislado queda por debajo del límite de memoria.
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

El 29-11-2026 el endpoint de metadatos autenticado devolvió
`models/gemini-3.5-flash-lite`, versión `3.5-flash-lite-07-2026`, con soporte
de `generateContent` y `countTokens`. La consulta de metadatos no generó
contenido. La comprobación del plan y los límites activos del proyecto
requiere una sesión en AI Studio.
[Referencia de modelos](https://ai.google.dev/api/models)

Siguen pendientes el nivel del proyecto, RPM, TPM y RPD efectivos, y la
medición de latencia, tokens y errores de generación con datos permitidos.
Con esos valores el equipo podrá fijar los límites globales y por usuario.
[Límites de Gemini](https://ai.google.dev/gemini-api/docs/rate-limits)
