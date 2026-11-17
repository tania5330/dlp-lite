# Importar «Hibrido-2» en LangFlow

Modelo ganador **movido** desde `checkpoints/Hibrido-2/full` a `production_model`
(única copia física; ``langflow_export/`` solo contiene estas notas).

## 1. Construir el nodo de inferencia
En LangFlow, añade un componente **HuggingFace / Custom Component** con este código:

```python
from transformers import AutoModelForTokenClassification, AutoTokenizer, pipeline

MODEL_PATH = "production_model"  # ruta relativa a motor_ia/

_tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH)
_model = AutoModelForTokenClassification.from_pretrained(MODEL_PATH)
_ner = pipeline("ner", model=_model, tokenizer=_tokenizer,
                aggregation_strategy="simple", device=-1)

def detect(text: str):
    return [
        {"type": e["entity_group"], "score": round(float(e["score"]), 4),
          "start": e["start"], "end": e["end"], "snippet": e["word"]}
        for e in _ner(text)
    ]
```

## 2. Fijar el flow y el endpoint
- Expón `detect(text)` como salida del flow y publica el flow.
- Copia el **UUID del flow** a la variable de entorno `LANGFLOW_FLOW_ID` del motor de IA.
- El motor llama a `POST {LANGFLOW_URL}/api/v1/run/{LANGFLOW_FLOW_ID}`.

## 3. Métricas de referencia del modelo exportado
- F1-macro CV (ai4privacy es): 0.017706739938188817
- F1 en entidades críticas: 0.01933520576462208
- F1-macro test externo (mapa-eur-lex-pii): 0.010833333333333334
