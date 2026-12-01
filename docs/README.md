# Documentación de SynapDesk

La documentación técnica y funcional mantenida junto al código se organiza de la siguiente manera:

```text
docs/
├── arquitectura/   Diseño, límites, flujos y diagramas del sistema.
├── adr/            Registros de decisiones arquitectónicas.
├── contratos/      Acuerdos entre frontend, backend y Machine Learning.
├── gestion/        Convenciones, alcance y seguimiento técnico.
└── ml/             Matriz MLOps propuesta, evaluación y fichas de entrega.
```

Los documentos deben actualizarse dentro del mismo pull request que modifica la decisión o el comportamiento correspondiente.

Documentos iniciales:

- [Estructura del repositorio](arquitectura/estructura-repositorio.md)
- [Estrategia de entornos](arquitectura/entornos.md)
- [Estrategia inicial de staging](arquitectura/staging.md)
- [Estrategia Git](gestion/estrategia-git.md)
- [Definición de Terminado](gestion/definicion-terminado.md)
- [Modelo inicial del dominio](arquitectura/modelo-dominio.md)
- [Contrato inicial entre frontend y backend](contratos/frontend-backend.md)
- [Contrato inicial entre backend y Machine Learning](contratos/backend-ml.md)
- [Contrato API de autenticación V1](contratos/autenticacion-v1.md)
- [Estructura del frontend](arquitectura/estructura-frontend.md)
- [Diseño visual del frontend](arquitectura/diseno-frontend.md)
- [Contrato experimental de embeddings y recuperación](contratos/embeddings-recuperacion.md)
- [Recuperación semántica V1 y estados de búsqueda](contratos/recuperacion-semantica-v1.md)
- [Recomendaciones RAG V1 y revisión humana](contratos/recomendaciones-rag-v1.md)
- [Persistencia relacional inicial](arquitectura/persistencia-inicial.md)
- [Alcance y validación de las mejoras semánticas](gestion/mejora-recuperacion-semantica.md)
- [Matriz MLOps propuesta](ml/matriz-mlops.md)
- [Evaluación RAG EA3](ml/evaluacion-rag-ea3.md)
- [Ficha de entrega del clasificador](ml/ficha-clasificador.md)
- [Propuesta de mapeos del clasificador](ml/mapeos-clasificador.md)
- [Verificación y ratificaciones del PR #60](gestion/verificacion-pr60.md)
