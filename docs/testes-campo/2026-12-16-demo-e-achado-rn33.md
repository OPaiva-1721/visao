# 2026-12-16 — Demo em GIF (pipeline real) e achado da RN-33 em vídeos públicos

- **O que foi:** rodar o pipeline real (detector → geometria → `decide()`) sobre vídeos públicos para gerar a demo do README e medir quantos alertas saem; **não é teste com a usuária**.
- **Ferramenta:** `Detector` (YOLO26n + ByteTrack, `imgsz=320`) → `geometry.detection_to_perception` → `core.decide.decide`, com `shared/config/params.yaml` + perfil `pc`, modo Caminhada, a cada frame.
- **Ambiente:** Python 3.12, uv 0.12, Ultralytics 8.4.160, torch 2.14.0 (CPU), em máquina de desenvolvimento (Windows), sem áudio.
- **Calibração (aproximada, a câmera não é a do projeto):** quadros redimensionados para 640 px de largura; `f_px = 360,1` (perfil `pc`), `cx_px = largura/2`, `cy_px = altura/2`, `altura_camera_m = 1,12`, `inclinacao_graus = 0` (os vídeos estão nivelados; o perfil usa 10°).

## Demo do README (`docs/demo.gif`)

Trecho de 7,4–11,4 s de *Big City Life* (Coverr, Wikimedia Commons, CC0), 600×338, 10 fps, 41 frames, renderizado com o ADR-016 aplicado (RN-33 por borda). Mostra as duas pontas da regra nova: `Perto` 8 Hz para caixa com o topo cortado (força Perto + cabeça) e `Atenção` 3 Hz para pessoa cortada só na base (`pessoa 1,8 m · base cortada`, distância pelo topo), além de trechos sem alerta quando todos estão Longe. O GIF anterior (6,9–10,9 s de *Calle preciados*, CC BY-SA 3.0) retratava o comportamento da RN-33 original; com o ADR-016 esse trecho não gera bipes (pessoas a ~3 m, Longe) e foi substituído. Só o desenho (caixas, corredor, faixas, HUD e o pulso que representa o bipe) é externo ao repo; detecção, distância, zona e decisão vêm do código.

## Vídeos testados (todos públicos, Wikimedia Commons)

| Vídeo | Autor / licença | Frames | Detecções | Frames com bipe |
| --- | --- | --- | --- | --- |
| *Calle preciados* | Osvaldo Gago · CC BY-SA 3.0 | 456 | 3 432 | 92 (todos 8 Hz) |
| *Calle Preciados Madrid* | Osvaldo Gago · CC BY-SA 3.0 | 1 056 | 7 942 | 22 (todos 8 Hz) |
| *Big City Life* | Coverr · CC0 | 356 | 2 310 | 282 (275 a 8 Hz, 7 a 3 Hz) |
| *Pasejo en Hong Kong Island (2014)* | RG72 · CC BY-SA 4.0 | 323 | 318 | 0 |
| *Sabana Grande Caracas* | (Wikimedia Commons) | 395 | 896 | 0 |

Soma dos três primeiros: **396 frames com bipe — 7 a 3 Hz (Atenção) e 389 a 8 Hz (Perto)**.

## Achado: a RN-33 transforma quase tudo em Perto + cabeça

- Com a câmera na altura do peito, os pés de praticamente toda pessoa a menos de ~4 m ficam fora do quadro. A caixa encosta na borda inferior → `parse_boxes` marca `truncated=True` → `decide._zone()` força **Perto** e `decide._band()` força **CABECA**, mesmo quando a pinhole calcula 2,9–3,1 m.
- Nos **389 frames com bipe a 8 Hz**, **nenhum** tinha candidato não truncado a menos de 1 m no corredor, e em **todos os 389** havia pelo menos um candidato truncado no corredor. O bipe "Perto" veio sempre da RN-33, não da distância.
- Os 7 frames a 3 Hz (em *Big City Life*) tinham uma pessoa não truncada a ~1,9 m no centro; as caixas truncadas do mesmo frame estavam fora do corredor.
- Detalhe de implementação: `perception/detector.py::_is_truncated` considera **qualquer** borda (esquerda, direita, topo, base), enquanto o texto da RN-33 fala só em borda **superior ou inferior**.
- Efeito prático: para pessoas, a RN-33 anula na prática a zona Atenção e o tom por faixa de altura — todo alerta sai Perto + cabeça. As regras fazem o que mandam ("na dúvida, alerta"), mas o custo é fadiga de alerta e perda de informação de distância/altura.

## Correção (ADR-016, aceito em 16/12/2026)

O [ADR-016](../adr/016-rn33-por-borda.md) distingue as bordas: corte no topo (ou topo + base) continua forçando Perto + cabeça; corte **só na base** (topo visível) usa a distância pelo topo, `d_topo = (H_real − y_cam) / tan(ângulo do topo)`, com `top_m = H_real`, `bottom_m = 0` e zona/faixa normais; corte lateral não muda nada. Se a conta pelo topo não for confiável, cai no fallback conservador (Perto + cabeça).

Resultado com o patch aplicado nos mesmos três vídeos, mesma calibração:

| Vídeo | Antes (frames com bipe) | Depois (frames com bipe) |
| --- | --- | --- |
| *Calle preciados* | 92 (todos 8 Hz) | 4 (todos 8 Hz; `truncated_top` — caixa cortada no topo/base) |
| *Calle Preciados Madrid* | 22 (todos 8 Hz) | 22 (todos 8 Hz) |
| *Big City Life* | 282 (275 a 8 Hz, 7 a 3 Hz) | 147 (129 a 8 Hz, 18 a 3 Hz) |
| **Total** | **396 (389 a 8 Hz, 7 a 3 Hz)** | **173 (155 a 8 Hz, 18 a 3 Hz)** |

Os 18 bipes a 3 Hz novos vêm de pessoas cortadas só na base que a geometria pelo topo coloca na zona Atenção (ex.: 1,4 m). Ainda não há bipes de tronco/chão nesses vídeos porque as classes detectadas nesses trechos são quase todas `person` (topo em 1,65 m → cabeça). A queda de 389 para 155 bipes "Perto" indica menos fadiga de alerta; a regra depende da altura típica de classe (pessoa mais baixa é superestimada em distância), então precisa de validação com vídeos dela (RN-30, Fase 3a). O GIF do README foi regerado com essa regra (trecho de *Big City Life*).

## Limitações

- Vídeos públicos de ruas movimentadas, não os trajetos dela; distâncias indicativas pela calibração aproximada.
- Pinhole por classe supõe altura típica (`person` = 1,65 m): criança ou pessoa mais baixa é subestimada em distância (parece mais longe).
- Sem áudio real nem latência medida aqui.

## Próximos passos

- Validar em campo o ADR-016 (aceito em 16/12/2026) com os vídeos gravados com o Redmi no peito (RN-30): taxa de truncamento, alertas antes/depois e o risco de pessoa mais baixa (criança) ser superestimada em distância no corte só na base.
- Medir a taxa de truncamento nos vídeos gravados com o Redmi no peito (mesma câmera do projeto).
- Spike S2 com trena segue pendente.
