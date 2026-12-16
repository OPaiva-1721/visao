# ADR-016 — RN-33 por borda: corte só na base usa a distância pelo topo

- **Status:** Aceito · 16/12/2026 — altera a regra de segurança RN-33 (plano seção 3.6); validar em campo na Fase 3a (RN-30)
- **Contexto:** achado da demo em vídeos públicos ([relatório](../testes-campo/2026-12-16-demo-e-achado-rn33.md))

## Contexto

A RN-33 original trata qualquer caixa que encosta na borda superior **ou inferior** da imagem como **Perto** e, no núcleo, força também a faixa **cabeça**. Com a câmera na altura do peito, os pés de praticamente toda pessoa a menos de ~4 m ficam fora do quadro. Resultado nos três vídeos públicos testados: dos 396 frames com bipe, **389 a 8 Hz (Perto)** saíram de caixas cortadas na base, sem nenhum candidato não truncado a menos de 1 m no corredor. Na prática a RN-33 anulava a zona Atenção (3 Hz) e o tom por faixa de altura para pessoas — e a implementação ainda marcava corte nas bordas laterais, que o texto da RN-33 não prevê.

## Decisão

1. O detector passa a distinguir **corte no topo** e **corte na base** (`Detection.truncated_top`, `truncated_bottom`; `truncated` continua indicando qualquer borda, informativo).
2. **Corte no topo** (inclui topo + base) → `Perception.truncated_top = True` → `decide()` força **Perto** e **cabeça** (regra conservadora antiga, inclusive não descartar pela RN-09).
3. **Corte só na base** (topo visível): a geometria usa o topo para estimar a distância, com a altura típica da classe (`classes.yaml`):

   ```text
   d_topo = (H_real − y_cam) / tan(ângulo do topo)
   lateral = (u_centro − cx) · d_topo / f
   top_m = H_real        bottom_m = 0 (base no chão)
   ```

   `truncated_top = False`; zona (RN-12) e faixa (RN-09) seguem as regras normais.
4. **Fallback conservador:** se `d_topo` não der uma distância finita e > 0 (ex.: `tan(ângulo do topo) = 0`, `H_real = y_cam`, topo no horizonte), marca `truncated_top = True` → Perto + cabeça.
5. **Corte lateral** (esquerda/direita) não altera a geometria nem força nada; o corredor (RN-08) já decide o que importa.
6. O núcleo (`core/decide.py`) não conhece bordas: só lê `Perception.truncated_top` (`_zone(..., force_near)`, `_band(..., force_head)`). `geometry.py` decide o que é confiável; `detector.py` só reporta as bordas.

## Alternativas descartadas

- **Manter a RN-33 como está (qualquer borda → Perto + cabeça):** seguro, mas nos vídeos públicos gerou 389/396 bipes Perto + cabeça disparados por caixa cortada; anula Atenção e faixa de altura para pessoas e aumenta fadiga de alerta.
- **"Cortado embaixo força Perto só se a pinhole < ~2,5 m" (proposta inicial da conversa):** insegura. A pinhole calculada sobre a caixa cortada **superestima** a distância (uma pessoa a ~1,5 m pode dar ~2,5 m); o limiar poderia silenciar alguém perto. Descartada em favor da distância pelo topo.
- **Tratar corte embaixo como geometria normal (base + topo visíveis):** também superestima a distância (a altura visível é menor que a real) — insegura pelos mesmos motivos.
- **Corte lateral forçando Perto:** pessoa na borda da imagem, em geral fora do corredor, virava alerta Perto sem motivo.

## Impacto na segurança dela

- **O que melhora:** objeto cortado só na base com topo visível volta a ter distância e faixa reais — Atenção (3 Hz), tom de tronco/chão quando for o caso — em vez de sempre Perto + cabeça. Menos fadiga de alerta e alerta de altura mais correto.
- **Risco que aumenta:** no corte só na base a distância depende da **altura típica da classe** (`person` = 1,65 m). Se a pessoa real for mais baixa (criança, pessoa de baixa estatura), `d_topo` superestima a distância: com `y_cam = 1,12 m`, uma pessoa de 1,30 m dá `(1,65 − 1,12) / (1,30 − 1,12) ≈ 2,9×` a distância real — a 1,2 m real poderia ser calculada ~3,5 m (Longe) se só a base estiver cortada. Antes a RN-33 forçava Perto nesse caso. Isso precisa ser validado com os vídeos dela antes de qualquer uso real (Fase 3a); se aparecer, ajustar `person` para uma altura mais conservadora em `classes.yaml` ou confiar mais no modelo de profundidade (S2/fusão).
- **O que continua conservador:** corte no topo (ou topo+base), ou qualquer falha da geometria pelo topo → Perto + cabeça, sem descarte pela RN-09. Caixa degenerada (`delta <= 0`) continua descartada como antes.
- **Mudança em relação à proposta combinada na conversa:** a regra deixou de ser "Perto se a pinhole < ~2,5 m" (insegura) e passou a ser a estimativa pelo topo com fallback conservador; foi revisada e aceita em separado antes do merge.

## Consequências

- `Perception` ganha `truncated_top: bool` (contrato Python ↔ Dart e traces); `Detection` ganha `truncated_top`/`truncated_bottom`; `live_view.py` colore a caixa por `truncated_top`; com isso `Perception.truncated` deixa de ser lido pelo núcleo (fica informativo).
- `decide()` continua puro e portável: para o Dart, o que muda é só qual booleano força Perto/cabeça.
- Traces golden regenerados com o campo novo `truncated_top: false` (sem corte no topo, resultados iguais).
- Regra passa a depender da altura típica por classe; altura errada em `classes.yaml` propaga erro de distância/faixa.
- Antes de uso com ela: medir truncamento e alertas antes/depois nos vídeos gravados com o Redmi no peito (RN-30) e validar na Fase 3a.
