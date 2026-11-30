# Propuesta de mapeos del clasificador

América propone estas equivalencias para revisión de Felipe y del equipo.
Las áreas citadas se usan en los datos de ejemplo de la interfaz. El equipo
debe confirmar su catálogo y su responsabilidad operativa antes de habilitar
un mapeo. [Ejemplos de tickets](../../frontend/src/mocks/tickets.ts)

## Tipo y categoría temática

El catálogo de V2 contiene `change`, `incident`, `problem` y `request`.
Cada tipo puede aparecer en varias categorías temáticas. Por ejemplo, un
incidente puede afectar conectividad, hardware o aplicaciones. Se propone
mantener `CLASSIFIER_CATEGORY_MAPPING={}` para los cuatro tipos y mostrar
`predictedType`. La categoría seguirá requiriendo confirmación humana o un
clasificador entrenado con etiquetas temáticas.

## Cola y área responsable

El conteo se obtuvo del V2 preparado, con 2.237 tickets tras eliminar dos
duplicados. Sirve para dimensionar el alcance de la propuesta. La frecuencia
de una cola en entrenamiento no mide cuántos tickets se enrutarán en operación.

| Cola del modelo | Tickets | Área propuesta | Criterio |
| --- | ---: | --- | --- |
| `it_support` | 270 | Soporte | Atención TI general. |
| `technical_support` | 738 | Soporte | Punto de entrada para diagnóstico técnico. |
| `service_outages_and_maintenance` | 82 | Infraestructura | Propuesta sujeta a que esa área atienda caídas y mantenimiento de servicios. |
| `product_support` | 385 | Por definir | El catálogo debe distinguir soporte general y soporte de aplicaciones. |
| `customer_service` | 362 | Por definir | Falta identificar un área responsable para esta cola. |
| `billing_and_payments` | 172 | Por definir | El catálogo de ejemplo no identifica un área de facturación. |
| `returns_and_exchanges` | 102 | Por definir | El catálogo de ejemplo no identifica un área de devoluciones. |
| `sales_and_pre-sales` | 69 | Por definir | El catálogo de ejemplo no identifica un área comercial. |
| `human_resources` | 30 | Por definir | El catálogo de ejemplo no identifica un área de personal. |
| `general_inquiry` | 27 | Por definir | La etiqueta es demasiado amplia para asignar un área. |

Si el equipo confirma las tres equivalencias, los valores propuestos
corresponderán a 1.090 de los 2.237 registros preparados (48,73 %).

```dotenv
CLASSIFIER_CATEGORY_MAPPING={}
CLASSIFIER_AREA_MAPPING={"it_support":"Soporte","technical_support":"Soporte","service_outages_and_maintenance":"Infraestructura"}
```

El backend conserva el tipo y la cola del modelo en `predictedType` y
`suggestedQueue`. Devuelve `null` en `predictedCategory` o `predictedArea` cuando
falta el mapeo y entrega las tres confianzas por objetivo. La interfaz actual
muestra la confianza de prioridad y omite la cola sugerida. Para las siete colas
sin mapeo, que reúnen 1.147 de los 2.237 registros de V2, el detalle mostraría
«Área estimada: Sin correspondencia definida» si se activaran las equivalencias
propuestas. El backend conserva los valores confirmados del ticket. Felipe
deberá verificar el catálogo y aprobar las equivalencias del entorno de destino.
[Contrato de entrega](../contratos/entrega-pendientes-v1.md)
