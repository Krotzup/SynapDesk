"""Formato interno estable; no define ni modifica el DTO público del backend."""

from numbers import Real

PREDICTION_FIELDS = (
    "label", "confidence", "top3", "decision", "decision_source",
    "confidence_source", "model_label", "model_confidence", "rule", "trigger",
)


def model_prediction(model, text: str) -> dict[str, object]:
    classifier = model.named_steps["classifier"]
    classes = [str(name) for name in classifier.classes_]
    try:
        predicted_label, = model.predict([text])
    except (TypeError, ValueError):
        raise ValueError("El modelo devolvió una salida de predicción inválida.") from None
    label = str(predicted_label)
    if label not in classes:
        raise ValueError("El modelo devolvió una salida de predicción inválida.")

    result = dict.fromkeys(PREDICTION_FIELDS)
    result.update(
        label=label, top3=[], decision="model", decision_source="model",
        model_label=label,
    )
    if hasattr(classifier, "predict_proba"):
        try:
            scores, = model.predict_proba([text])
            probabilities = dict(zip(classes, scores, strict=True))
        except (TypeError, ValueError):
            raise ValueError("El modelo devolvió una salida de predicción inválida.") from None
        if not all(isinstance(score, Real) and not isinstance(score, bool) and 0 <= score <= 1
                   for score in probabilities.values()):
            raise ValueError("El modelo devolvió una salida de predicción inválida.")

        ranked = sorted(probabilities.items(), key=lambda item: item[1], reverse=True)
        confidence = float(probabilities[label])
        result.update(
            confidence=confidence, model_confidence=confidence,
            confidence_source="model",
            top3=[{"label": name, "confidence": float(score)}
                  for name, score in ranked[:3]],
        )
    return result
