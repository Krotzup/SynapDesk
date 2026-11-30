# Procedencia y licencia del dataset de tickets

## Fuente cotejada

Los metadatos de los 2.239 registros de `tickets_esp.csv` coinciden con los
grupos inglés y alemán del archivo de 4.000 tickets de Tobias Bueck. Se
verificaron los bytes del CSV contra la descarga de la versión 8 de Kaggle.

| Campo | Valor verificado |
| --- | --- |
| Publicador | `tobiasbueck` |
| Edición cotejada | [Customer IT Support - Ticket Dataset, versión 8 de Kaggle](https://www.kaggle.com/datasets/tobiasbueck/multilingual-customer-support-tickets/versions/8) |
| Archivo | `dataset-tickets-multi-lang3-4k.csv`, 4.000 registros, UTF-8 sin BOM |
| SHA-256 | `9aae7120cf459fc27561febe29c7757c6d222bfebff50e8baa868991e57b87d1` |

La referencia histórica de Hugging Face identifica otro archivo,
`aa_dataset-tickets-multi-lang-5-2-50-version.csv`. Se verificó el SHA-256
`f187c090e59581c2bbf3aa1377c8db4dd647464ecf2ae51bf8966e42e0ed6bc0`
en la revisión completa `255c10d9cd3f9a3e3c128323efb1888e26077dd7`. Ese
archivo contiene 28.587 registros, carece de la columna `business_type` y
ninguno de los 2.239 registros locales tiene una combinación idéntica de
`type`, `queue`, `priority` y `tag_1` a `tag_3` en ese CSV.
[Archivo histórico verificado](https://huggingface.co/datasets/Tobi-Bueck/customer-support-tickets/blob/255c10d9cd3f9a3e3c128323efb1888e26077dd7/aa_dataset-tickets-multi-lang-5-2-50-version.csv)

## Cadena local de transformación

| Etapa | Identidad y alcance |
| --- | --- |
| Original local | `tickets_esp.csv`, 2.239 registros y 13 columnas, SHA-256 `ade38dba719f54bfd06d3fcd12a4c6ff031887eca5545a98c74fac97b10db11a`. |
| Entrenamiento V2 | `tickets_esp_entrenamiento_v2.csv`, 2.239 registros, SHA-256 `a3792862678c009ca66dad41aeb3e1fbc0a55d4213fd3c39e5cd2e6586e6740a`. Conserva los textos del original local y aplica 143 decisiones confirmadas de prioridad, de las cuales 62 cambian la etiqueta. |

Se recuperó el script histórico `traducir_dataset_local.py` de Semana 7
(SHA-256 `2747a1b3e71bdc339feae4b9da0af9981b32d1e0b68cd95e56c53e7c09c1d9e5`).
El archivo de progreso final `tickets_es_conjunto.csv` y la copia usada
por el ejecutable, `tickets_esp.csv`, coinciden byte a byte y comparten
el SHA-256 del original local de la tabla.

1. El script usa los 812 tickets de `tickets_es.csv` para contar cuántos
   ejemplos faltan por cola para llegar a 2.500. Selecciona desde el CSV
   4k con `sample` y `random_state=42`. En esta edición, el cupo permite
   incluir los 4.000 registros del CSV de origen.
2. Concatena las colas en orden de primera aparición y reinicia el índice.
   `indice_original` señala esa posición en la muestra reordenada.
3. Traduce primero los 1.391 registros ingleses y luego los 848 alemanes,
   respetando el orden de la muestra dentro de cada idioma.
4. MarianMT usa `Helsinki-NLP/opus-mt-en-es` y
   `Helsinki-NLP/opus-mt-de-es`. Procesa `subject`, `body` y `answer`
   en lotes de 16 y aplica un límite de 400 caracteres antes de tokenizar,
   además del límite de 400 tokens en tokenización y generación.
5. Conserva `type`, `queue`, `priority`, `business_type` y `tag_1`
   a `tag_3`. La salida registra `language=es` y `origen=traducido`.
   Guarda avances cada cinco lotes en `tickets_es_conjunto.csv`.

Se repitió la selección y se verificaron los **2.239** índices, el orden y
los siete campos de metadatos, fila por fila. Este cotejo resuelve las 635
correspondencias que quedaban ambiguas al comparar solo metadatos. También se
regeneraron los asuntos, cuerpos y respuestas de dos registros por idioma.
Los doce textos coincidieron exactamente con la salida guardada. La prueba
local usó las revisiones `5bc4493d463cf000c1f0b50f8d56886a392ed4ab` (inglés)
y `0c0187af74abb222c9d53a672e41dec7dc867b3f` (alemán) de los modelos en caché.

El 30-11-2026 terminó la reproducción completa desde cero en CPU con el
script de Semana 7 y esas dos revisiones. Se regeneraron **2.239 registros**
(1.391 en inglés y 848 en alemán) y los **6.717 campos de texto** coincidieron
con el archivo histórico. El CSV completo coincide byte a byte, incluidos los
índices, el orden y los metadatos. Ambos archivos tienen SHA-256
`ade38dba719f54bfd06d3fcd12a4c6ff031887eca5545a98c74fac97b10db11a`.
El entorno usó Python 3.12.4, pandas 2.3.3, Torch 2.14.0+cpu y
Transformers 5.17.0.

### Experimentos de preparación conservados

Se conservan scripts y archivos intermedios de experimentos con tres
resultados distintos:

- Un experimento con MarianMT de Helsinki-NLP agrega `subject_es` y `body_es`
  a los 28.587 registros del CSV de Hugging Face. Se verificó que las columnas
  de origen conservadas coinciden con esa edición.
- Otro experimento trabaja con un CSV de 699 registros. El archivo de entrada
  preservado para MarianMT tiene la misma huella que el usado en un ensayo
  separado con Argos Translate.
- El filtro de la versión 8 de Kaggle reproduce byte a byte un archivo de
  812 registros originalmente en español con SHA-256
  `fea2c3edfe8d6b3ea82e955e1ce6e5b07b7d7c2aa12b66d12a706730dd3d2532`.

Los ensayos con el límite de 512 caracteres correspondían a otro script.
El flujo recuperado de Semana 7 usa el límite de 400 y conserva las
traducciones de ambos idiomas en su archivo de progreso.

## Repetir el cotejo

Descargar la versión 8 de Kaggle, extraer el CSV 4k e instalar las
dependencias de `ml/requirements.txt`. Ejecutar desde la raíz con el
original local verificado y ajustar las rutas según corresponda:

```text
python ml/audit_dataset_provenance.py --source-csv ml/data/raw/dataset-tickets-multi-lang3-4k.csv --local-csv ml/data/raw/tickets_esp.csv
```

La herramienta verifica ambos SHA-256, repite el orden de la muestra y el
cotejo de índices y metadatos. Emite solo conteos y nombres de columnas.
Los CSV y los cruces por fila permanecen fuera de Git.

### Repetir la traducción histórica

Usar una carpeta local nueva con copias verificadas de
`traducir_dataset_local.py`, del CSV 4k de Kaggle y de `tickets_es.csv`
(la selección original de 812 registros en español). Preparar en caché
las dos revisiones de MarianMT indicadas arriba y ejecutar el script con
esos modelos fijados. La carpeta de ejecución debe estar vacía de
`tickets_es_conjunto.csv` para que el script no retome un checkpoint.

Al terminar, cotejar los índices, el orden y los metadatos de ambos
checkpoints. Comparar por separado los campos `subject`, `body` y `answer`
y calcular el SHA-256 de los bytes de salida.
Registrar las versiones de Python, pandas, Torch y Transformers, el
dispositivo, los conteos por campo y si la huella coincide con la original.
Publicar solo las huellas y los conteos agregados.

## Licencia y distribución

La versión 8 de Kaggle figura con [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
en el registro oficial de versiones de
[Meta Kaggle, edición 2413](https://www.kaggle.com/datasets/kaggle/meta-kaggle/versions/2413?select=DatasetVersions.csv).
La fila de `DatasetVersions.csv` identifica `DatasetId=5268504`,
`Id=10323677`, `DatasourceVersionId=10629857`, `VersionNumber=8` y fecha
de creación 2024-12-29. El identificador `10323677` coincide con el del
ZIP de la [descarga oficial de la versión 8](https://www.kaggle.com/api/v1/datasets/download/tobiasbueck/multilingual-customer-support-tickets?datasetVersionNumber=8).
La fila registra 6.873.542 bytes sin comprimir, la longitud del CSV cotejado.

La [ficha vigente de Kaggle](https://api.kaggle.com/v1/datasets/view/tobiasbueck/multilingual-customer-support-tickets)
también declara CC BY 4.0. [Hugging Face](https://huggingface.co/datasets/Tobi-Bueck/customer-support-tickets)
declara [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) para
su propia publicación.

Antes de redistribuir el derivado local, acreditar a Tobias Bueck con el
enlace a la versión 8 de Kaggle y el nombre del CSV 4k, identificar la
licencia CC BY 4.0, indicar las modificaciones y revisar los datos
sensibles. Mantener los datos y derivados fuera de Git.
