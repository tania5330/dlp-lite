# Selección del mejor modelo · DLP-lite (motor de IA)

Criterio principal: **mayor F1-macro medio en validación cruzada anidada (5×3) sobre ai4privacy (es)**. Desempate: **mayor F1 en entidades críticas** (DNI/NIE, IBAN/cuenta, credenciales, tarjeta). El F1 en `piimb/mapa-eur-lex-pii` es solo informativo.

## Modelo seleccionado: **Hibrido-2**

| # | Modelo | Tipo | F1-macro CV | ± desv. | IC95 | F1 crítico | Test reservado | Externo (mapa) |
|---|--------|------|-------------|---------|------|------------|----------------|----------------|
| 1 | Hibrido-2 | hybrid | 0.0177 | 0.0106 | [-0.0778, 0.1132] | 0.0193 | 0.0215 | 0.0108 |
| 2 | Hibrido-1 | hybrid | 0.0117 | 0.0019 | [-0.0050, 0.0284] | 0.0202 | 0.0232 | 0.0000 |
| 3 | BETO | token_classification | 0.0003 | 0.0004 | [-0.0037, 0.0043] | 0.0000 | 0.0011 | 0.0015 |
| 4 | BardsAI | token_classification | 0.0002 | 0.0003 | [-0.0021, 0.0025] | 0.0000 | 0.0001 | 0.0000 |
| 5 | OpenMed | token_classification | 0.0000 | 0.0000 | [-0.0003, 0.0003] | 0.0000 | 0.0000 | 0.0000 |

## Hiperparámetros elegidos por Optuna

### OpenMed (sub-tarea A, token_classification)
- HF id: `OpenMed/OpenMed-PII-Spanish-ModernMed-Base-149M-v1`
- Mejores hiperparámetros: `{"learning_rate": 4.436022619047799e-05, "batch_size": 32, "epochs": 1, "warmup_ratio": 0.17435348719176416, "weight_decay": 0.09091314579046256}`

### BETO (sub-tarea B, token_classification)
- HF id: `dccuchile/bert-base-spanish-wwm-cased`
- Mejores hiperparámetros: `{"learning_rate": 4.6118889117255116e-05, "batch_size": 16, "epochs": 1, "warmup_ratio": 0.18412329279411152, "weight_decay": 0.0021918950943380145}`

### BardsAI (sub-tarea C, token_classification)
- HF id: `BardsAI/eu-pii-anonimization-multilang-v2`
- Mejores hiperparámetros: `{"learning_rate": 1.2703731978864357e-05, "batch_size": 16, "epochs": 1, "warmup_ratio": 0.16798498043743762, "weight_decay": 0.08813676722328237}`

### Hibrido-1 (sub-tarea D, hybrid)
- HF id: `OpenMed/OpenMed-PII-Spanish-ModernMed-Base-149M-v1`
- Mejores hiperparámetros: `{"learning_rate": 3.265564738149689e-05, "batch_size": 32, "epochs": 1, "warmup_ratio": 0.043732587495521114, "weight_decay": 0.027781953661724756}`

### Hibrido-2 (sub-tarea E, hybrid)
- HF id: `dccuchile/bert-base-spanish-wwm-cased`
- Mejores hiperparámetros: `{"learning_rate": 4.28949363325017e-05, "batch_size": 8, "epochs": 1, "warmup_ratio": 0.02988901276765952, "weight_decay": 0.06164605147034224}`

## Limitaciones de los datos (obligatorio)

1. **ai4privacy/pii-masking-400k es SINTÉTICO** ("generated using proprietary algorithms"). Se acepta como base de entrenamiento porque es el único corpus con cobertura amplia de tipos PII en español.
2. **piimb/mapa-eur-lex-pii es texto legal real** pero con proyección por LLM para la versión española; contiene solo 2 documentos es y no incluye DNI, NIE, IBAN, contraseñas ni tarjetas.
3. **Las métricas en mapa-eur-lex-pii NO son comparables** con las de ai4privacy: las distribuciones de entidades y las definiciones de tipos son distintas.
