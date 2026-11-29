# Ficha de entrega del clasificador

Requisitos registrados el 20-11-2026. La evidencia del candidato verificado se
registra en esta ficha. Sigue pendiente la autorización del entorno destino.

| Campo obligatorio | Evidencia requerida al 20-11-2026 |
| --- | --- |
| Responsable y fuente confiable | América entrega y autoriza el archivo por canal controlado; pendiente |
| Archivo Joblib y versión | Pendiente; no se sustituye por un artefacto de muestra |
| SHA-256 | Pendiente calcular sobre el archivo entregado y contrastar con el valor comunicado por fuente confiable |
| Python y dependencias exactas | Pendiente entorno de ese artefacto; `ml/requirements.txt` fija dependencias del pipeline, no prueba su uso histórico |
| Dataset/manifiesto y licencia | Vincular versión/SHA y autorización con [procedencia](../../ml/DATASET_PROVENANCE.md) |
| Evaluación y particiones | Informe vigente por objetivo/clase, soporte, confusión, semilla y separación por textos; pendiente asociar a esta versión |
| Reglas | `urgent_priority` retirada; inferencia sin reglas; rechazar artefacto que la habilite |
| Catálogos y mapeos | Aprobar tipo→categoría y cola→área; no hay mapeos ratificados disponibles |
| Rendimiento | Carga, inferencia, RSS base/pico y entorno Linux; pendiente medición |
| Aprobaciones | ML sobre fuente/artefacto; equipo sobre mapeos; Felipe sobre adaptador/operación; pendientes |

El SHA identifica bytes, no acredita confianza por sí solo. Joblib puede
ejecutar código al cargar: solo se deserializa el artefacto de fuente autorizada,
en entorno controlado, después de verificar la huella. Registrar entorno exacto
y probar compatibilidad antes de habilitarlo; no entrenar al arrancar la API.

## Contrato de salida y degradación existente

El adaptador conserva `predictedType`, `suggestedQueue`, `predictedPriority`,
`predictedCategory`, `predictedArea`, `confidences` por `type`/`priority`/`queue`
y metadatos `modelName`/`modelVersion`. La confianza global `confidence` es null.
Los valores confirmados del ticket no se sobrescriben.

`CLASSIFIER_CATEGORY_MAPPING` y `CLASSIFIER_AREA_MAPPING` son mapeos explícitos,
sin equivalencias implícitas. Un tipo o cola sin mapeo conserva su etiqueta
predicha y deja categoría/área en null. Prioridad fuera de `low|medium|high`,
etiquetas vacías, objetivos ausentes o probabilidades inválidas producen
`CLASSIFICATION_UNAVAILABLE`; el ticket se conserva. La salida debe contrastarse
con los catálogos del artefacto autorizado durante su revisión de integración.

No existe un umbral aprobado de confianza insuficiente. Se muestran las
confianzas individuales como estimaciones, sin confirmar campos ni aplicar una
regla de negocio automática. Si el equipo exige abstención por objetivo debe
proponerla con evaluación y actualizar el contrato antes de activarla.

La ficha se completa con evidencias de la misma versión, no con valores
inventados ni con métricas de otro artefacto. Véase la [matriz MLOps propuesta](matriz-mlops.md).

## Candidato verificado en testing local

El 29-11-2026 se regeneró el derivado V2 del original local verificado y se
entrenó un candidato nuevo con la configuración vigente. El Joblib, el
manifiesto y las métricas quedan juntos en el directorio privado de salida.
Los datos, el binario y las predicciones de ejemplo permanecen fuera de Git.
Este registro acredita la entrega local para revisión. La autorización en el
entorno destino y la revisión de Felipe siguen pendientes.

| Evidencia | Identificador |
| --- | --- |
| Entrenamiento | `main` en `178ae025846a45e60189cb05e3124c397ddf3c33`, semilla 42, TF-IDF de palabras para tipo y cola, palabras y caracteres para prioridad |
| Versión | `synapdesk_tfidf_sgd_words_chars_ticket_classifier`, `20261129222637` |
| SHA-256 del Joblib | `e00d47c9d544cab3479fcbc2f5d3e11bba19469dc03fa1d39291ab9e65e91e7f` |
| SHA-256 de `artifact_manifest.json` | `952dcbfe9ca5990eaf407d62d954cf6c6659c320ac9344ea4021aa679a342d9a` |
| SHA-256 de `metrics.json` | `b1f900b9a2f3b073b9a3cd1f624bbf9f2f76ce8848cf5118fed5b2f3f30c45d0` |
| SHA-256 de `confusion_matrices.json` | `1d7d140707669c672bd27db8d79fd680376aaa69dda492588a6120863ee5a15f` |
| Dataset | V2, SHA-256 `a3792862678c009ca66dad41aeb3e1fbc0a55d4213fd3c39e5cd2e6586e6740a` |
| Entorno de entrenamiento | Python 3.12.4, pandas 2.3.3, scikit-learn 1.9.1, joblib 1.6.0, numpy 2.3.4, scipy 1.18.1, threadpoolctl 3.7.0 |

Para cada objetivo se usaron 1.789 tickets de entrenamiento y 448 de prueba,
sin textos compartidos. Son datos del mismo V2 usado en la selección previa
del modelo, por lo que las cifras describen este conjunto. `metrics.json`
incluye precisión, recall, F1 y soporte por clase. `confusion_matrices.json`
registra el orden de clases y las matrices calculadas sobre las 448
predicciones reservadas del mismo Joblib.

| Objetivo | Macro F1 | Weighted F1 |
| --- | ---: | ---: |
| Tipo | 0,6835 | 0,6899 |
| Prioridad | 0,6451 | 0,6670 |
| Cola | 0,6500 | 0,5992 |

Para entrenar un candidato equivalente, usar el CSV V2 y su manifiesto juntos.
El entrenamiento registra una versión y una fecha nuevas, así que hay que
verificar el SHA-256 de cada archivo generado.

```text
python ml/train_ticket_classifier.py --input-csv ml/data/raw/tickets_esp_entrenamiento_v2.csv --character-ngram-targets priority --random-state 42 --output-dir ml/artifacts/entrega-clasificador/modelo
```

El [verificador optativo](../../backend/herramientas/verificar_clasificador_artefacto.py)
aprobó los recorridos HTTP de administrador y agente con un ticket sintético,
sesión y CSRF reales en el arnés local y PostgreSQL 17 con pgvector. Comprobó
la predicción al crear el ticket, su lectura, una sola fila en SQL tras pedirla
otra vez y la conservación del ticket original. El ensayo usa mapeos vacíos.

Para repetir la prueba, proporcionar `SYNAPDESK_TEST_CLASSIFIER_PATH` y
`SYNAPDESK_TEST_CLASSIFIER_SHA256` al entorno de testing local. Ejecutar desde
`backend/` con la raíz del repositorio en `PYTHONPATH`, `EJECUTAR_PRUEBAS_BD=1`
y `POSTGRES_TEST_DB` apuntando a la base temporal propia que prepara y migra
el arnés HTTP en el puerto 5433:

```text
python -m pytest herramientas/verificar_clasificador_artefacto.py -q
```
