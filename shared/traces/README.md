# Traces (contrato entre Python e Dart)

Sequências de percepções gravadas de vídeos reais, **sem imagem** (ADR-009). Servem de teste golden para o núcleo de decisão (ADR-001, ADR-002).

Para cada cena:

- `<cena>.jsonl` — uma linha por frame: `{"now": <s>, "mode": "caminhada" | "explorar" | "silencioso", "perceptions": [Perception, ...]}`
- `<cena>.expected.jsonl` — uma linha por frame com o `AlertPlan` que o núcleo Python produziu

Formato de `Perception` (metros, segundos; `lateral_m` positivo = direita, negativo = esquerda):

```json
{"track_id": 1, "cls": "person", "conf": 0.9, "distance_m": 1.5, "lateral_m": -0.3,
 "top_m": 1.65, "bottom_m": 0.0, "truncated": false, "truncated_top": false,
 "source": "semantic", "t_capture": 0.5}
```

`truncated` é informativo (a caixa encosta em alguma borda). `truncated_top` é o que a RN-33 usa para forçar Perto + cabeça: topo cortado, ou corte só na base sem geometria confiável pelo topo (ADR-016).

Formato de `AlertPlan`:

```json
{"beep": {"rate_hz": 3, "band": "cabeca", "side": "esq"},
 "speech": {"clip_keys": ["pessoa"], "priority": 3}, "t_capture": 0.5}
```

`beep` e `speech` são `null` quando não há alerta. `clip_keys` vira lista no JSON (tupla no Python/Dart). Valores de `band`: `chao`, `tronco`, `cabeca`; `side`: `esq`, `frente`, `dir`; `source`: `semantic`, `geometric`, `fused`.

Parâmetros usados: `shared/config/params.yaml` (config base, sem perfil de máquina). O teste [`lab/tests/test_traces.py`](../../lab/tests/test_traces.py) roda `decide()` de novo sobre cada `.jsonl` e exige igualdade exata com o `.expected.jsonl`; o núcleo Dart (Fase 5) precisa reproduzir o mesmo resultado.

## Cenas

- `corredor_sintetico` — **sintética** (percepções escritas à mão, não gravadas de vídeo), 46 frames a 10 Hz, modo Caminhada: pessoa se aproximando (Longe → Atenção → Perto) com outra pessoa fora do corredor, cadeira que divide o corredor e assume depois que a pessoa sai, além de caixa acima do teto, confiança baixa e classe desconhecida. Cobre RN-08 a RN-16.
- `modos_silencioso_explorar` — **sintética**, 19 frames a 10 Hz: alterna Caminhada, Silencioso e Explorar com a mesma pessoa se aproximando; cobre RN-20 e o cooldown da voz (RN-15).

Traces gravados de vídeos reais entram aqui quando `lab/tools/record_trace.py` existir (Fase 2).
