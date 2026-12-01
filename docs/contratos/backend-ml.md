# Contrato inicial entre backend y Machine Learning

## Estado y referencia

**Comportamiento del clasificador ratificado para la demostración local. La revisión formal de esta actualización documental sigue pendiente.**

Desde el [PR #60](https://github.com/Krotzup/SynapDesk/pull/60) existe un adaptador optativo con
carga por proceso, predicción persistente y representación en el detalle.
La [integración de pendientes](entrega-pendientes-v1.md#clasificación) especifica
rutas, activación, probabilidades por objetivo y mapeos explícitos. El
[artefacto V2](../ml/ficha-clasificador.md#candidato-verificado-en-testing-local)
está acreditado en testing local. El [cotejo de las diez decisiones](#estado-de-las-diez-decisiones)
registra la evidencia vigente y las decisiones del equipo.

El clasificador del [PR #13](https://github.com/Krotzup/SynapDesk/pull/13) se incorporó a `main` mediante `0d37072`; el [contrato documental #14](https://github.com/Krotzup/SynapDesk/pull/14), mediante `55fb431`. La revisión inicial del 29 de octubre de 2026 describía `5c99424`. Esta actualización del 5 de noviembre distingue el código integrado de las opciones experimentales de la rama de mejoras del clasificador.

La revisión del 1 de diciembre de 2026 incorpora la
[ratificación de Felipe](https://github.com/Krotzup/SynapDesk/pull/75#issuecomment-7309247989)
para la demostración ante la comisión. Las propuestas históricas y los
requisitos de una futura operación productiva se identifican con su alcance.

| Clasificación | Significado en esta revisión |
| --- | --- |
| `IMPLEMENTATION_OBSERVED` | Comportamiento contrastado por lectura de código versionado; no implica ejecución independiente. |
| `CONTRACT_APPROVED` | Acuerdo funcional aprobado explícitamente por el equipo; no se asigna este estado a propuestas por aparecer en el código. |
| `PENDING_DECISION` | Decisión de integración todavía pendiente; el contrato continúa provisional. |
| `PROPOSAL_PENDING_TEAM_DECISION` | Propuesta del frontend o del equipo que no constituye un campo público obligatorio. |

### Evidencia técnica utilizada

Las referencias relativas permiten contrastar la implementación correspondiente a la revisión de este documento. Para reproducir una entrega se debe fijar su commit, artefacto, hashes y entorno, sin asumir que una rama de trabajo está aprobada:

- [Inferencia y preprocesamiento compartido](../../ml/predict_ticket.py), [normalización](../../ml/text_preprocessing.py) y [salida uniforme](../../ml/prediction_output.py).
- [Reglas de prioridad](../../ml/ticket_rules.py) y [entrenamiento](../../ml/train_ticket_classifier.py).
- [Pruebas ML](../../tests/ml/), [README](../../ml/README.md) y [muestra sintética](../../ml/samples/tickets_esp_sintetico.csv).
- [Evaluación experimental](../../ml/CLASSIFIER_EVALUATION.md) y [exportación/procedencia del dataset](../../ml/CORRECCIONES_PRIORIDAD.md).

## Propósito y alcance

Acordar la entrada, salida, adaptación al dominio, versionado, validaciones y manejo de errores entre FastAPI y el clasificador de tickets.

El baseline del PR analiza el asunto y cuerpo de un ticket y produce tres salidas:

- tipo de ticket;
- prioridad estimada;
- cola o área responsable sugerida.

Este contrato no cubre embeddings, pgvector, recuperación semántica, RAG ni generación de recomendaciones mediante LLM. Las características TF-IDF del clasificador no son los embeddings documentales que se almacenarán con pgvector.

Las predicciones asistirán al agente y no modificarán automáticamente los valores validados del ticket.

## Decisiones técnicas respaldadas por el PR

| Elemento | Implementación observada | Alcance de la decisión |
| --- | --- | --- |
| Entradas | `subject` y `body` | Información disponible al crear un ticket |
| Objetivos | `type`, `priority`, `queue` | Tres clasificadores independientes |
| Framework | scikit-learn | Baseline actual; no exige PyTorch ni TensorFlow |
| Vectorización | `TfidfVectorizer` | Unigramas y bigramas de palabras en los tres objetivos, más `char_wb` de 3 a 5 en prioridad por defecto |
| Clasificador | `SGDClassifier(loss="log_loss")` | Una pipeline por objetivo |
| Balanceo | `class_weight="balanced"` | Configuración del baseline |
| Serialización | Joblib | Artefacto `.joblib` con pipelines y metadatos |
| Inferencia | Función Python y comando de consola | No hay endpoint ML ni integración FastAPI implementados |
| Identificación | `modelName`, `modelVersion` | Nombre y versión devueltos por la inferencia |
| Evaluación | Macro F1, Weighted F1 y reporte por clase | Resultados del modelo separados de resultados con reglas |
| Exclusión de entradas | `answer` no se utiliza | Evita usar una respuesta que no existe al crear el ticket |

Configuración adicional observada: `max_features=120000`, `ngram_range=(1, 2)`, `min_df=2`, `sublinear_tf=True`, `strip_accents="unicode"`, `alpha=1e-5`, `max_iter=1000` y `tol=1e-3`.

El entrenamiento usa una proporción de prueba de `0.2` y semilla predeterminada `42`, aplicada también al clasificador. Usa `GroupShuffleSplit` por texto preparado; ante grupos insuficientes o entrenamiento con menos de dos clases falla sin alternativa que separe filas del mismo grupo. La evaluación experimental añade `GroupKFold` y ajustes internos, separados del entrenamiento habitual. La [evaluación vigente](../../ml/CLASSIFIER_EVALUATION.md) respalda usar caracteres solo en prioridad por defecto. `--words-only` conserva la opción de reproducir el baseline histórico. La configuración del artefacto registra los objetivos que usan caracteres y la salida nativa de inferencia conserva su formato.

Estos parámetros describen el experimento, no umbrales definitivos de calidad ni un compromiso de conservar el algoritmo en todas las versiones.

## Arquitectura de integración vigente

El [adaptador del #60](../../backend/app/clasificacion.py) se ejecuta dentro del
backend. Carga el Joblib una vez por proceso tras verificar el SHA-256 y ejecuta
inferencias con el artefacto autorizado. El frontend se comunica con el backend.

Flujo vigente:

1. El backend valida y registra el ticket.
2. El adaptador transforma `title` y `description` a `subject` y `body`.
3. Se ejecutan las pipelines del artefacto autorizado.
4. El backend valida las salidas y las adapta al dominio cuando exista un mapeo aprobado.
5. El backend persiste la predicción, la versión y los metadatos permitidos.
6. El frontend recibe únicamente la representación pública acordada.

Para la demo se ratificó el intento de inferencia síncrono tras guardar el
ticket. El registro y la gestión del ticket se conservan ante un fallo de ML.
Los límites de operación productiva se recogen en el punto 9.

## Entrada: dominio y componente ML

| Campo del backend | Campo de ML | Regla |
| --- | --- | --- |
| `title` | `subject` | Texto no vacío |
| `description` | `body` | Texto no vacío |
| `ticketId` | No se envía actualmente | El backend conserva la asociación con el ticket |
| `requestId` | No se envía actualmente | El backend conserva la trazabilidad de la operación |

Entrada textual del componente ML:

```json
{
  "subject": "No puedo acceder al correo corporativo",
  "body": "Outlook rechaza mi contraseña y necesito recuperar el acceso."
}
```

La función actual es `predict(model_path, subject, body, business_rules=None)`. Recibe una ruta de artefacto además del texto; esa ruta será configuración interna del backend y nunca un parámetro libre enviado por el frontend.

`ticketId` y `requestId` serán metadatos de la operación gestionados por el backend. No deben exigirse como campos devueltos por un modelo que actualmente no los recibe. En una futura ejecución asíncrona, el trabajo deberá transportarlos explícitamente.

### Preprocesamiento y validación

El formato textual actual es:

```text
Asunto: <subject>
Descripcion: <body>
```

Entrenamiento e inferencia reutilizan `build_text` y `normalize_text` de `ml/text_preprocessing.py`: normalizan espacios y secuencias literales `\n`. La inferencia rechaza tipos no textuales y campos simultáneamente vacíos tras normalizar antes de cargar Joblib. No se eliminan palabras de urgencia para alinear textos con etiquetas.

La validación debe comprobar el contenido antes de agregar los prefijos. Un texto formado únicamente por `Asunto:` y `Descripcion:` no se considerará contenido válido. **`RESOLVED_IN_OBSERVED_IMPLEMENTATION`:** el entrenamiento normaliza `subject` y `body` y descarta las filas donde ambos están vacíos antes de construir el texto. La prueba versionada de preparación incluye una fila con ambos campos vacíos y comprueba el filtrado; se verificaron el código y la existencia de esa prueba, no su ejecución en esta tarea. El filtrado conserva filas con al menos uno de los dos campos no vacío; esto no sustituye la validación propuesta del backend, que exige ambos campos.

El backend conservará el título y descripción originales. No se traducirá ni se alterará su significado. Los límites de longitud quedan pendientes de acuerdo. Los identificadores, contraseñas, credenciales y adjuntos no serán características del clasificador.

## Salida nativa del componente ML

El comando de inferencia produce una estructura como la siguiente. El ejemplo está abreviado; omite los metadatos uniformes descritos debajo. Los valores numéricos son ilustrativos, no una ejecución verificada:

```json
{
  "modelName": "synapdesk_tfidf_sgd_ticket_classifier",
  "modelVersion": "20261005163000",
  "businessRulesEnabled": false,
  "predictions": {
    "clasificacion_sugerida": {
      "label": "incident",
      "confidence": 0.71,
      "top3": [
        { "label": "incident", "confidence": 0.71 },
        { "label": "request", "confidence": 0.18 },
        { "label": "problem", "confidence": 0.08 }
      ],
      "decision": "model"
    },
    "prioridad_estimada": {
      "label": "medium",
      "confidence": 0.65,
      "top3": [
        { "label": "medium", "confidence": 0.65 },
        { "label": "high", "confidence": 0.20 },
        { "label": "low", "confidence": 0.10 }
      ],
      "decision": "model"
    },
    "area_responsable": {
      "label": "it_support",
      "confidence": 0.62,
      "top3": [
        { "label": "it_support", "confidence": 0.62 },
        { "label": "technical_support", "confidence": 0.25 },
        { "label": "service_outages_and_maintenance", "confidence": 0.13 }
      ],
      "decision": "model"
    }
  }
}
```

### Reglas del formato

- `modelName` y `modelVersion` serán cadenas no vacías.
- El artefacto baseline deberá incluir los tres objetivos declarados. La ausencia inesperada de uno es un error de salida, no una predicción válida con valor vacío.
- Cada objetivo incluirá `label` y `decision`.
- Sin intervención de reglas, el baseline utiliza `predict_proba`; la confianza estadística por objetivo debe ser finita y estar dentro de `[0, 1]`. Cuando interviene una regla, `confidence` es `null` y la probabilidad original, si existe, se conserva en `model_confidence`; no se asigna probabilidad estadística a la etiqueta impuesta.
- `top3` contendrá hasta tres clases diferentes del catálogo del objetivo, ordenadas por probabilidad estadística descendente. La regla de urgencia no lo modifica; su primera etiqueta puede diferir de la etiqueta final impuesta por la regla.
- La suma de `top3` puede ser menor que `1` si existen más de tres clases.
- Una futura versión sin probabilidades requerirá actualizar el contrato; no se inventarán valores de confianza.
- La muestra del entrenamiento y la inferencia comparten `top3` y el formato definido por `prediction_output.py`.
- `modelVersion` es actualmente una marca temporal UTC con formato `YYYYMMDDHHMMSS`, no una versión semántica. Debe conservarse como texto y asociarse al artefacto exacto.

Los valores numéricos de `confidence` son estimaciones del modelo, no garantías ni porcentajes de acierto individual demostrados. El valor `null` en una decisión por regla no equivale a cero ni a certeza total. Los umbrales `0.75` y `0.50` propuestos en el PR no se adoptan como política aprobada.

La salida nativa conserva camelCase en la envoltura y snake_case en los metadatos internos. Cada objetivo devuelve siempre diez claves: `label`, `confidence`, `top3`, `decision`, `decision_source`, `confidence_source`, `model_label`, `model_confidence`, `rule` y `trigger`, con `null` cuando no aplican. El [adaptador del #60](../../backend/app/clasificacion.py) convierte esta salida a la representación pública descrita a continuación.

## Correspondencia con el dominio y frontend

| Objetivo del dataset | Salida ML | Campo del dominio | Estado |
| --- | --- | --- | --- |
| `type` | `clasificacion_sugerida.label` | `predictedType`, `predictedCategory` | El tipo se conserva y, con el mapeo ratificado vacío, la categoría queda en `null`. |
| `priority` | `prioridad_estimada.label` | `predictedPriority` | Valores `low`, `medium`, `high`. |
| `queue` | `area_responsable.label` | `suggestedQueue`, `predictedArea` | La API conserva la cola y asigna el área solo para las tres correspondencias ratificadas. |
| Metadato del artefacto | `modelName` | `modelName` | Directo |
| Metadato del artefacto | `modelVersion` | `modelVersion` | Directo |
| Metadatos del backend | No los devuelve ML | `id`, `ticketId`, `createdAt` | Generados o asociados por el backend |
| Probabilidad por objetivo | `confidence` de cada objetivo | `confidences.type`, `confidences.priority`, `confidences.queue` | El campo global legado `confidence` permanece en `null`. |

### Tipo no equivale necesariamente a categoría

El PR documenta tipos como `incident`, `request`, `problem` y `change`. No demuestra que el modelo clasifique categorías temáticas como red, hardware o software.

Para la demo, `CLASSIFIER_CATEGORY_MAPPING` se mantiene vacío según la
ratificación del [#71](https://github.com/Krotzup/SynapDesk/pull/71).
La API devuelve `predictedCategory: null` y conserva `predictedType`, que se
muestra en el detalle. `CLASSIFIER_AREA_MAPPING` asocia `it_support` y
`technical_support` con Soporte, y `service_outages_and_maintenance` con
Infraestructura. Las demás colas conservan `suggestedQueue` y devuelven
`predictedArea: null`. El detalle muestra el área cuando hay correspondencia.

### Catálogo vigente de prioridad

América Figueroa confirmó explícitamente el 10 de noviembre de 2026 que
`critical` desaparezca también del dominio. El catálogo se limita a `low`,
`medium` y `high` en ML, frontend y persistencia; se retiraron `critical` y la
regla que la imponía por señales léxicas. El CSV original y V2 no contienen esa
clase y no requieren cambios adicionales.

La migración `0003_retirar_prioridad_critical`, posterior a la persistencia de
autenticación ya integrada, convierte los tickets existentes de `critical` a
`high` e instala la restricción de tres valores. Se conserva la migración
inicial como antecedente. El downgrade restaura el catálogo anterior sin
reconstruir etiquetas convertidas. La migración requiere aplicación explícita;
se verificó únicamente en `db_test` y no se aplicó en desarrollo ni producción.

### Confianza por objetivo

El [modelo de dominio](../arquitectura/modelo-dominio.md) inicial contemplaba
un único `confidence`. ML produce una confianza por objetivo. La API pública
conserva los campos camelCase del [contrato frontend–backend](frontend-backend.md),
los UUID como texto y las fechas UTC gestionadas por el backend.

La integración del #60 persiste y devuelve `confidences.type`,
`confidences.priority` y `confidences.queue`, con el campo global
`confidence` en `null`. El detalle muestra el porcentaje de prioridad y lo
identifica como estimación. Para la demo se ratificó mantener esta presentación
sin umbral de confianza ni puntuación global.

### Antecedentes de las propuestas del frontend

La confianza por objetivo ya está implementada en la API y el detalle muestra
la de prioridad. La propuesta de mostrar una prioridad impuesta por regla
quedó superada con la retirada de `urgent_priority`. Los estados
`pending`, `available` y `unavailable` siguen como propuesta histórica
`PROPOSAL_PENDING_TEAM_DECISION` y carecen de efecto en el DTO vigente.

## Retirada de la regla de urgencia

La prioridad procede del modelo. Se eliminaron las funciones que imponían
`critical`; el detector léxico solo permanece para la auditoría del dataset.
`--enable-business-rules` y la activación programática producen error.
`--disable-business-rules` sigue disponible por compatibilidad.

La inferencia rechaza artefactos con prioridades fuera de `low`, `medium`,
`high`. Los artefactos antiguos que habilitan reglas también se rechazan por
defecto; pueden usarse con desactivación explícita únicamente si su catálogo
es compatible. `businessRulesEnabled` siempre es `false`. Se conservan las diez
claves internas por objetivo: `decision` y `decision_source` valen `model`,
`rule` y `trigger` son `null`, y las probabilidades siguen siendo del modelo.

Las referencias a reglas en revisiones y métricas históricas no describen la
implementación vigente. No se aprueban nuevas reglas ni campos públicos.

## Artefacto, dependencias y entrega reproducible

El PR genera localmente:

| Archivo | Uso |
| --- | --- |
| `ml/artifacts/ticket_classifier_es/ticket_classifier.joblib` | Pipelines y metadatos del clasificador |
| `ml/artifacts/ticket_classifier_es/metrics.json` | Resultados y configuración del experimento |
| `ml/artifacts/ticket_classifier_es/sample_prediction.json` | Ejemplo del entrenamiento, no equivalente exacto al formato de inferencia |
| `ml/artifacts/ticket_classifier_es/prepared_tickets.csv` | Dataset preparado; no necesario para servir inferencia |

El artefacto contiene `model_name`, `model_version`, `targets`, `models`, `config`, `runtime` y `dataset`. La procedencia de un derivado incluye su propio hash, el del original y las correcciones ya aplicadas. Las clases reales deberán verificarse en cada pipeline, no solo mediante ejemplos del README. La validación de anotaciones no certifica calidad, licencia, calibración ni aprobación del modelo.

América deberá entregar, además del código:

- artefacto autorizado, ubicación accesible y checksum;
- versión exacta de Python y dependencias utilizadas;
- catálogo de clases de los tres objetivos;
- identificación, procedencia y licencia del dataset;
- métricas reales de la misma ejecución que produjo el artefacto;
- preprocesamiento compartido;
- instrucciones reproducibles de entrenamiento e inferencia;
- muestra sintética o mecanismo autorizado para verificar el pipeline sin publicar datos sensibles;
- limitaciones conocidas y pruebas automatizadas.

ML usa Python 3.12 como referencia. `requirements.txt` fija versiones exactas de pandas, scikit-learn, Joblib, NumPy, SciPy y threadpoolctl; artefactos y métricas registran el entorno efectivo. No es un bloqueo universal de dependencias transitivas ni una verificación automática de compatibilidad al cargar Joblib. Esa comprobación sigue siendo responsabilidad de la integración.

El dataset completo y los artefactos generados están excluidos de Git; la muestra sintética indicada en las referencias sí está versionada. No se usarán `git add -f` ni notebooks como sustituto del mecanismo de distribución. Solo se cargarán artefactos de procedencia autorizada; no se aceptarán archivos `.joblib` cargados por usuarios finales.

El entrenamiento deberá ejecutarse fuera de las peticiones HTTP. El backend tampoco deberá descargar o entrenar silenciosamente un modelo cuando no encuentre el artefacto.

## Datos y métricas del experimento

La descripción histórica del PR declara 2.239 filas originales y 2.237 después de eliminar duplicados. La versión anterior del contrato del clasificador indicaba además 13.070 filas de entrenamiento y 3.268 de prueba, cifras incompatibles con ese total; ese archivo ya no está en el árbol del clasificador observado. Se conserva aquí la discrepancia como antecedente pendiente de aclaración, no como un contrato vigente del PR #13.

No se adoptan esas cantidades contradictorias. Los conteos definitivos deberán proceder de `metrics.json`, incluidos `rows_after_filter`, `train_rows` y `test_rows` por objetivo. La separación individual por objetivo debe documentarse; no se asumirá un único conjunto de evaluación común.

Métricas históricas reportadas en el PR y conservadas como antecedente, no reproducidas en esta revisión. El README observado mantiene los mismos valores de tipo, prioridad del modelo y área pese al cambio de separación; no se verificó que procedan de una ejecución del commit actual. La fila con reglas corresponde al reporte anterior, cuya regla usaba high. No se atribuyen estos números a la regla critical ni al nuevo esquema de evaluación:

| Salida evaluada | Macro F1 | Weighted F1 |
| --- | ---: | ---: |
| Tipo de ticket | 0,7131 | 0,7120 |
| Prioridad: solo modelo | 0,6658 | 0,6859 |
| Prioridad: con reglas | 0,6602 | 0,6793 |
| Cola/área | 0,7108 | 0,6479 |

Estas métricas no demuestran que exista una clasificación temática de categoría ni constituyen umbrales de aceptación aprobados. En el reporte histórico la regla no mejoraba el F1 de prioridad; no se extrapola esa comparación al código actual. Se requieren métricas y particiones de la misma ejecución que produjo cada artefacto.

**`RESOLVED_IN_OBSERVED_IMPLEMENTATION` para el caso cubierto:** la separación prioriza grupos por texto preparado mediante `GroupShuffleSplit`; la prueba versionada incluye un texto repetido con etiquetas distintas y comprueba que no aparezca en ambos subconjuntos. Esto corrige el camino principal que antes podía repartir textos equivalentes entre entrenamiento y evaluación. La evidencia de esta revisión es estática: código y prueba existentes, sin ejecución independiente.

La implementación vigente eliminó la alternativa `train_test_split` y comparte preprocesamiento. Los conteos y métricas actuales se documentan en `ml/README.md`; la tabla anterior se conserva únicamente como antecedente histórico del primer experimento. No debe utilizarse para evaluar las variantes actuales ni sustituir los reportes ligados al dataset y configuración efectivos.

### Problemas técnicos que permanecen pendientes

| Tema | Evidencia y límite actual |
| --- | --- |
| Preprocesamiento y ranking | FastAPI llama al predictor compartido. El ranking `top3` forma parte de la salida nativa de ML. |
| Carga del artefacto | La CLI independiente carga por invocación. FastAPI carga una vez por proceso y verifica la huella antes de deserializar. |
| Dependencias | El #73 acredita las versiones exactas del manifiesto en el ensayo local. Falta verificar el entorno de destino. |
| Métricas | El #73 vincula métricas y matrices al artefacto V2. Quedan por acordar criterios de aceptación operativa. |
| Separación | Por grupos sin fallback por filas; revisar conteos, catálogos y ausencia de textos compartidos en cada entrega. |

## Persistencia y validación humana

El backend será el único responsable de escribir las predicciones en PostgreSQL. ML no modificará tickets ni accederá directamente a las tablas del dominio.

Se conservarán la asociación con el ticket, fecha UTC, nombre y versión del artefacto, resultados originales, confianzas por objetivo y configuración de reglas. La representación física de los detalles adicionales deberá acordarse antes de implementar la migración.

La operación no cambiará automáticamente `category`, `priority`, `area`, asignación, estado o resolución del ticket. La aceptación de una sugerencia requerirá una acción autorizada y trazable según el contrato funcional correspondiente.

La predicción se identifica por ticket y una huella del texto, el artefacto
y los mapeos. Al repetir la solicitud con la misma huella se recupera la
predicción guardada. Los tiempos máximos y la política de recuperación de
fallos se revisan en el punto 9.

## Validaciones del adaptador

El backend deberá verificar:

- configuración y procedencia del artefacto;
- versión compatible y catálogos disponibles;
- título y descripción válidos antes de inferir;
- respuesta con los tres objetivos esperados;
- etiquetas pertenecientes al catálogo de cada objetivo;
- números finitos en el rango acordado;
- coherencia de etiqueta, confianza y ranking según el origen de decisión: ante regla, validar `confidence: null`, `confidence_source: "not_applicable"` y conservar `model_label`, `model_confidence` y ranking estadístico, sin exigir que el primer puesto coincida con la etiqueta impuesta;
- reglas deshabilitadas mientras no estén aprobadas;
- ausencia de metadatos sensibles en las respuestas públicas;
- mapeos al dominio aprobados antes de escribir campos públicos.

Los textos y resultados no deberán registrarse indiscriminadamente en logs.

## Errores y degradación controlada

La revisión inicial propuso el siguiente formato de error. Los códigos
vigentes del adaptador se indican después del ejemplo:

| Código interno propuesto | Situación | Tratamiento |
| --- | --- | --- |
| `ML_INVALID_INPUT` | Texto inválido | Rechazar inferencia y conservar coherencia con la validación del ticket |
| `ML_MODEL_UNAVAILABLE` | Artefacto ausente o no cargable | Mantener disponible la gestión de tickets y registrar fallo |
| `ML_VERSION_UNSUPPORTED` | Versiones o esquema incompatibles | No usar el artefacto; corregir configuración |
| `ML_INFERENCE_FAILED` | Excepción durante inferencia | No inventar una predicción |
| `ML_INVALID_OUTPUT` | Objetivos, etiquetas o probabilidades inválidos | No persistir como resultado válido |
| `ML_RULES_NOT_APPROVED` | Reglas activadas sin acuerdo | Rechazar esa configuración de inferencia |
| `ML_TIMEOUT` | Tiempo máximo excedido | Aplicar el mecanismo de ejecución y cancelación acordado |

Los nombres del PR `ML_MODEL_NOT_FOUND`, `ML_PREDICTION_FAILED` y `ML_MODEL_VERSION_MISMATCH` deberán traducirse a los códigos acordados si se utilizan en el componente ML.

Para errores que se expongan por la API se seguirá el formato del [contrato frontend–backend](frontend-backend.md):

```json
{
  "error": {
    "code": "ML_MODEL_UNAVAILABLE",
    "message": "La clasificación automática no está disponible temporalmente.",
    "details": null,
    "requestId": "4762428a-c356-44d7-8f43-e48fc16e393a"
  }
}
```

Este ejemplo no define el código HTTP ni convierte automáticamente una creación exitosa de ticket en un error HTTP. La exposición de ausencia de predicción, procesamiento pendiente y fallo deberá acordarse con el frontend.

Los códigos de esta tabla corresponden a propuestas iniciales. La integración
vigente usa `CLASSIFICATION_UNAVAILABLE` cuando el servicio o la predicción
fallan y conserva el ticket ya registrado. La recuperación y los tiempos
máximos se mantienen en el punto 9.

## Pruebas mínimas antes de integrar

- Validación de columnas requeridas y textos vacíos en el dataset: existen código y prueba versionados del filtrado, sin ejecución independiente en esta revisión.
- Preprocesamiento equivalente entre entrenamiento e inferencia.
- Mismo texto preparado no compartido entre entrenamiento y evaluación: existe prueba agrupada; verificar las particiones de cada ejecución sin introducir fallback por filas.
- Carga del artefacto autorizado y rechazo de versiones incompatibles.
- Inferencia válida con tres objetivos y catálogos verificables.
- Reglas explícitamente deshabilitadas en el adaptador inicial.
- Salidas sin objetivos, clases desconocidas, `NaN`, infinito o confianza fuera de rango.
- Correspondencia de `title`/`description` con `subject`/`body`.
- Conservación de `ticketId`, `requestId`, fecha y versión por el backend.
- Ausencia de escritura automática sobre decisiones humanas.
- Ticket conservado cuando ML falla.
- Pruebas con y sin reglas, incluida negación, antes de proponer su activación.

La comprobación con `py_compile` valida sintaxis, no reemplaza estas pruebas ni reproduce las métricas del modelo.

## Responsabilidades

| Integrante/componente | Responsabilidades |
| --- | --- |
| América / ML | Dataset, licencia, preprocesamiento, pipelines, artefacto, catálogos, métricas, dependencias, pruebas y ejemplos reproducibles |
| Felipe / backend | Adaptador, validación, asociación con tickets, configuración, errores, persistencia, trazabilidad y pruebas de integración |
| Valentina / frontend | Presentación de predicciones y sus limitaciones; cambios coordinados de tipos y estados de carga/error |
| Equipo | Semántica tipo/categoría, mapeo cola/área, criterios de prioridad, futuras reglas de negocio, confianza pública y aprobación del contrato |

## Estado de las diez decisiones

La revisión D4 conserva la numeración del
[contrato del PR #14](https://github.com/Krotzup/SynapDesk/pull/14). La
evidencia de código y de ensayos acredita el alcance indicado en cada fila.
La [ratificación de Felipe](https://github.com/Krotzup/SynapDesk/pull/75#issuecomment-7309247989)
cubre la demostración local. La aprobación formal de este cambio documental
se registra mediante la revisión del PR.

| N.º | Decisión | Evidencia y estado |
| --- | --- | --- |
| 1 | Tipo y categoría | **Ratificado para la demo.** `CLASSIFIER_CATEGORY_MAPPING` queda vacío, `predictedCategory` se devuelve en `null` y el detalle muestra `predictedType`. [PR #71 fusionado](https://github.com/Krotzup/SynapDesk/pull/71) |
| 2 | Cola y área | **Ratificado para la demo.** `it_support` y `technical_support` se asignan a Soporte, y `service_outages_and_maintenance` a Infraestructura. Las demás colas devuelven `predictedArea: null`. La API conserva `suggestedQueue`. |
| 3 | Catálogo de prioridad y migración | El catálogo `low`, `medium`, `high` está implementado. La [migración 0003](../../backend/migraciones/versiones/0003_retirar_prioridad_critical.py) se verificó en testing. **Acreditado en testing; queda aplicarla explícitamente al entorno de destino.** |
| 4 | Retirada de `urgent_priority` | El predictor rechaza artefactos con la regla retirada activa y devuelve `businessRulesEnabled=false` en la inferencia. La prueba con el V2 acreditó la inferencia en testing. **Verificado.** [Predictor](../../ml/predict_ticket.py) · [PR #73](https://github.com/Krotzup/SynapDesk/pull/73) |
| 5 | Confianza por objetivo | **Ratificado para la demo.** El backend persiste y devuelve tres confianzas por objetivo y `confidence: null`. El detalle muestra el porcentaje de prioridad sin aplicar un umbral. [Contrato de entrega](entrega-pendientes-v1.md#clasificación) · [Interfaz](../../frontend/src/components/tickets/TicketPrediction.tsx) |
| 6 | Preprocesamiento y `top3` | FastAPI invoca `TicketClassifier.predict`, que usa el preprocesamiento compartido y calcula `top3` en ML. El adaptador persiste la representación pública con etiqueta y confianza por objetivo; `top3` queda en la salida interna. **Verificado para el DTO actual.** [Adaptador](../../backend/app/clasificacion.py) · [Salida de ML](../../ml/prediction_output.py) |
| 7 | Procedencia, licencia, artefacto y entorno | El #70 identifica Kaggle v8, acredita su licencia y reproduce el CSV. El #73 acredita las huellas, las dependencias y la inferencia del V2 `20261129222637` en testing. **Artefacto autorizado para la demo local en el equipo de América.** [Procedencia](../../ml/DATASET_PROVENANCE.md) · [Ficha](../ml/ficha-clasificador.md#candidato-verificado-en-testing-local) · [Alcance de la autorización](https://github.com/Krotzup/SynapDesk/pull/76#issuecomment-7309262444) |
| 8 | Conteos, particiones y métricas | La evaluación comparativa usó 2.237 filas preparadas, cinco particiones agrupadas y la misma huella que la comparación histórica. La ficha registra la reserva de 448 tickets por objetivo del artefacto #73, cuyas métricas se cotejaron con las matrices de confusión. **Evidencia documentada; la separación histórica no se reprodujo de forma independiente en el #73.** [Evaluación](../../ml/CLASSIFIER_EVALUATION.md#comparación-adicional-con-complementnb-sobre-v2) · [Revisión del #73](https://github.com/Krotzup/SynapDesk/pull/73#pullrequestreview-6106010475) |
| 9 | Ejecución, límites, recuperación e idempotencia | **Felipe ratificó la ejecución actual para la demo.** El backend guarda el ticket antes de intentar la inferencia y permite seguir gestionándolo si el clasificador falla o está deshabilitado. La predicción es informativa, conserva los campos confirmados y las solicitudes repetidas reutilizan la predicción para la misma huella. [Alta](../../backend/app/api/adaptadores_tickets.py) · [Predicciones](../../backend/app/api/predicciones.py) |
| 10 | Aprobación del adaptador y del contrato | **Felipe ratificó el adaptador para la demo local.** El #73 acredita la verificación del SHA-256, inferencia real con agente y administrador, persistencia en PostgreSQL, idempotencia y conservación de los datos del ticket. [Revisión del #73](https://github.com/Krotzup/SynapDesk/pull/73#pullrequestreview-6106010475) |

La demo conserva el flujo síncrono actual y la generación explícita desde el
detalle. Quedan para una eventual operación productiva el plazo máximo de
la petición, la cancelación, la recuperación ante fallos y las decisiones de
latencia, concurrencia y capacidad. La
[medición del clasificador aislado](../ml/capacidad-ml-local.md#capacidad-en-un-proceso-linux)
sirve de referencia para medir la petición completa con carga representativa.

## Criterios de aceptación

La revisión documental recoge los acuerdos para la demo y sus evidencias.
Los criterios de integración funcional también orientan una futura validación
en el entorno de destino.

### Aprobación documental

- Felipe y América acuerdan entrada y salida nativas.
- El equipo resuelve los mapeos al dominio sin equiparar conceptos diferentes silenciosamente.
- La política de reglas y probabilidades queda explícita.
- Se acuerdan metadatos, errores y responsabilidades.
- Se identifica un único documento autoritativo y se aprueba mediante PR.

### Aprobación de la integración funcional

- El artefacto se carga en un entorno reproducible fuera del notebook.
- Se dispone de catálogos y métricas verificables de la misma versión.
- El backend cumple los mapeos y validaciones aprobados.
- Se preservan predicciones originales y decisiones humanas.
- Se verifica la degradación controlada ante fallo del modelo.
- Pasan las pruebas mínimas y se documentan resultados y limitaciones.

La habilitación operativa requiere el acuerdo registrado y la verificación en
el entorno de destino según los criterios de integración funcional.
