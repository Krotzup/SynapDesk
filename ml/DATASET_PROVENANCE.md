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

El cotejo comparó valores exactos de `type`, `queue`, `priority`,
`business_type` y `tag_1` a `tag_3`, conservando los conteos de las
combinaciones repetidas. Los primeros 1.391 registros locales coinciden con
todo el grupo inglés de Kaggle. Los 848 restantes coinciden con todo el grupo
alemán. La comparación de metadatos respalda esa selección.

| Bloque de origen | Registros | Coincidencia única por metadatos | Metadatos repetidos dentro del bloque | Coincidencia en la posición `indice_original` |
| --- | ---: | ---: | ---: | ---: |
| Inglés | 1.391 | 973 | 418 | 0 |
| Alemán | 848 | 631 | 217 | 1 |
| Total | 2.239 | 1.604 | 635 | 1 |

La correspondencia por metadatos es única para 1.604 registros dentro de su
bloque de origen. Para los otros 635 se necesitan identificadores o evidencias
adicionales para distinguir candidatos. `indice_original` no sirve como
posición directa en esta edición del CSV.

Los 2.239 registros locales declaran `language=es` y `origen=traducido`.
El CSV local conserva `subject`, `body`, `answer` y las siete columnas
cotejadas. El origen de `indice_original`, el método y la fecha de traducción
de los textos, y el orden exacto previo al guardado siguen sin verificarse.
Para reproducir el original local byte a byte se necesita el proceso histórico
de traducción y ordenación.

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

Los tres resultados corresponden a insumos exploratorios. La copia histórica
de `tickets_esp.csv` sí coincide con el SHA-256 documentado en esta ficha.
En una muestra de diez registros ingleses con coincidencia única de
metadatos, `Helsinki-NLP/opus-mt-en-es` (revisión
`5bc4493d463cf000c1f0b50f8d56886a392ed4ab`) reprodujo los diez asuntos y
uno de los diez cuerpos con el recorte a 512 caracteres del script. Esta
evidencia identifica una configuración compatible con los asuntos de la
muestra. Sigue pendiente verificar cómo se prepararon los cuerpos, las
respuestas y el orden del archivo de 2.239 registros.

## Repetir el cotejo

Descargar la versión 8 de Kaggle y extraer el CSV 4k. Ejecutar desde la raíz
con el original local verificado y ajustar las rutas según corresponda:

```text
python ml/audit_dataset_provenance.py --source-csv ml/data/raw/dataset-tickets-multi-lang3-4k.csv --local-csv ml/data/raw/tickets_esp.csv
```

La herramienta verifica ambos SHA-256 y emite solo conteos y nombres de
columnas. Los CSV y los cruces por fila permanecen fuera de Git.

## Licencia y distribución

Los [metadatos vigentes de Kaggle](https://www.kaggle.com/api/v1/datasets/view/tobiasbueck/multilingual-customer-support-tickets)
declaran [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) para la
ficha del dataset. La ficha consultada identifica la versión 14 como última
versión. [Hugging Face](https://huggingface.co/datasets/Tobi-Bueck/customer-support-tickets)
declara [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) para
su propia publicación.

Antes de redistribuir el derivado local, confirmar las condiciones aplicables
a la edición cotejada, acreditar la fuente, indicar las modificaciones y
revisar los datos sensibles. Para identificar el origen, registrar a Tobias
Bueck, el enlace a la versión 8 de Kaggle y el nombre del CSV 4k. Mantener los
datos y derivados fuera de Git.
