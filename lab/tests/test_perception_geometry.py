import math

from visao.core.types import ClassInfo
from visao.perception.geometry import (
    Calibracao,
    detection_to_perception,
    detections_to_perceptions,
)
from visao.perception.types import Detection

CLASSES = {
    "person": ClassInfo(name="person", fala="pessoa", perigo=3, altura_m=1.65, conf_min=0.45),
    "stop sign": ClassInfo(name="stop sign", fala="placa", perigo=3, altura_m=None, conf_min=None),
}


def make_detection(
    y1: float,
    y2: float,
    x1: float = 300.0,
    x2: float = 340.0,
    *,
    truncated: bool = False,
    truncated_top: bool = False,
    truncated_bottom: bool = False,
) -> Detection:
    return Detection(
        track_id=1,
        cls="person",
        conf=0.9,
        x1=x1,
        y1=y1,
        x2=x2,
        y2=y2,
        truncated=truncated or truncated_top or truncated_bottom,
        truncated_top=truncated_top,
        truncated_bottom=truncated_bottom,
        t_capture=0.0,
    )


def test_sem_inclinacao_bate_com_a_formula_simplificada():
    """θ=0: d = f·H/h, top/bottom = y_cam ± (metade da caixa)·d/f (arquitetura seção 4.2)."""
    calib = Calibracao(f_px=500, cx_px=320, cy_px=240, altura_camera_m=1.0, inclinacao_graus=0)
    d = make_detection(y1=140, y2=340, x1=300, x2=340)  # h_px=200, u_centro=320=cx
    p = detection_to_perception(d, altura_real_m=1.65, calib=calib)

    assert p is not None
    assert math.isclose(p.distance_m, 500 * 1.65 / 200, rel_tol=1e-9)
    assert math.isclose(p.top_m, 1.0 + 0.825, rel_tol=1e-9)
    assert math.isclose(p.bottom_m, 1.0 - 0.825, rel_tol=1e-9)
    assert math.isclose(p.lateral_m, 0.0, abs_tol=1e-9)


def test_lateral_positivo_a_direita_negativo_a_esquerda():
    calib = Calibracao(f_px=500, cx_px=320, cy_px=240, altura_camera_m=1.0, inclinacao_graus=0)
    direita = detection_to_perception(
        make_detection(y1=140, y2=340, x1=400, x2=440), altura_real_m=1.65, calib=calib
    )
    esquerda = detection_to_perception(
        make_detection(y1=140, y2=340, x1=200, x2=240), altura_real_m=1.65, calib=calib
    )
    assert direita is not None and esquerda is not None
    assert direita.lateral_m > 0
    assert esquerda.lateral_m < 0


def test_inclinacao_muda_a_altura_estimada():
    """Mesma caixa, mesma câmera, só a inclinação muda — top/bottom têm que mudar."""
    d = make_detection(y1=140, y2=340)
    calib_reta = Calibracao(f_px=500, cx_px=320, cy_px=240, altura_camera_m=1.0, inclinacao_graus=0)
    calib_inclinada = Calibracao(
        f_px=500, cx_px=320, cy_px=240, altura_camera_m=1.0, inclinacao_graus=10
    )

    p_reta = detection_to_perception(d, altura_real_m=1.65, calib=calib_reta)
    p_inclinada = detection_to_perception(d, altura_real_m=1.65, calib=calib_inclinada)

    assert p_reta is not None and p_inclinada is not None
    assert not math.isclose(p_reta.top_m, p_inclinada.top_m, abs_tol=1e-6)
    assert not math.isclose(p_reta.bottom_m, p_inclinada.bottom_m, abs_tol=1e-6)


def test_classe_sem_altura_conhecida_devolve_none():
    """RN: altura_m null = sem pinhole, só profundidade (ainda não construída)."""
    calib = Calibracao(f_px=500, cx_px=320, cy_px=240, altura_camera_m=1.0, inclinacao_graus=0)
    p = detection_to_perception(make_detection(y1=140, y2=340), altura_real_m=None, calib=calib)
    assert p is None


def test_caixa_degenerada_devolve_none_em_vez_de_quebrar():
    """y1 >= y2 (caixa invertida/achatada) não deve gerar distância inválida."""
    calib = Calibracao(f_px=500, cx_px=320, cy_px=240, altura_camera_m=1.0, inclinacao_graus=0)
    p = detection_to_perception(make_detection(y1=200, y2=200), altura_real_m=1.65, calib=calib)
    assert p is None


def test_preserva_track_id_classe_confianca_truncado_e_t_capture():
    calib = Calibracao(f_px=500, cx_px=320, cy_px=240, altura_camera_m=1.0, inclinacao_graus=0)
    d = Detection(
        track_id=7,
        cls="person",
        conf=0.77,
        x1=300,
        y1=140,
        x2=340,
        y2=340,
        truncated=True,
        truncated_top=True,
        truncated_bottom=False,
        t_capture=12.5,
    )
    p = detection_to_perception(d, altura_real_m=1.65, calib=calib)
    assert p is not None
    assert p.track_id == 7
    assert p.cls == "person"
    assert p.conf == 0.77
    assert p.truncated is True
    assert p.truncated_top is True
    assert p.t_capture == 12.5
    assert p.source == "semantic"


def test_rn33_cortada_so_embaixo_usa_a_distancia_pelo_topo():
    """ADR-016: topo visível → d = (H_real − y_cam) / tan(ângulo do topo); base = chão."""
    calib = Calibracao(f_px=500, cx_px=320, cy_px=240, altura_camera_m=1.0, inclinacao_graus=0)
    d = make_detection(y1=140, y2=360, truncated_bottom=True)
    p = detection_to_perception(d, altura_real_m=1.65, calib=calib)

    assert p is not None
    # tan_topo = (240 − 140) / 500 = 0,2 → d = (1,65 − 1,0) / 0,2 = 3,25 m
    assert math.isclose(p.distance_m, 3.25, rel_tol=1e-9)
    assert math.isclose(p.top_m, 1.65, rel_tol=1e-9)
    assert math.isclose(p.bottom_m, 0.0, abs_tol=1e-9)
    assert math.isclose(p.lateral_m, 0.0, abs_tol=1e-9)
    assert p.truncated is True
    assert p.truncated_top is False


def test_rn33_cortada_so_embaixo_calcula_lateral_com_a_distancia_do_topo():
    calib = Calibracao(f_px=500, cx_px=320, cy_px=240, altura_camera_m=1.0, inclinacao_graus=0)
    d = make_detection(y1=140, y2=360, x1=360, x2=400, truncated_bottom=True)  # u_centro=380
    p = detection_to_perception(d, altura_real_m=1.65, calib=calib)

    assert p is not None
    assert math.isclose(p.lateral_m, (380 - 320) * 3.25 / 500, rel_tol=1e-9)


def test_rn33_cortada_no_topo_marca_truncated_top():
    """Corte no topo (ou nos dois lados, topo e base) continua conservador no núcleo."""
    calib = Calibracao(f_px=500, cx_px=320, cy_px=240, altura_camera_m=1.0, inclinacao_graus=0)
    topo = detection_to_perception(
        make_detection(y1=0, y2=240, truncated_top=True), altura_real_m=1.65, calib=calib
    )
    ambos = detection_to_perception(
        make_detection(y1=0, y2=360, truncated_top=True, truncated_bottom=True),
        altura_real_m=1.65,
        calib=calib,
    )
    assert topo is not None and topo.truncated is True and topo.truncated_top is True
    assert ambos is not None and ambos.truncated is True and ambos.truncated_top is True


def test_rn33_corte_lateral_nao_muda_a_geometria_nem_forca():
    calib = Calibracao(f_px=500, cx_px=320, cy_px=240, altura_camera_m=1.0, inclinacao_graus=0)
    normal = detection_to_perception(make_detection(y1=140, y2=340), 1.65, calib)
    lateral = detection_to_perception(make_detection(y1=140, y2=340, truncated=True), 1.65, calib)
    assert normal is not None and lateral is not None
    assert lateral.truncated is True
    assert lateral.truncated_top is False
    assert math.isclose(lateral.distance_m, normal.distance_m, rel_tol=1e-9)
    assert math.isclose(lateral.top_m, normal.top_m, rel_tol=1e-9)


def test_rn33_cortada_so_embaixo_sem_geometria_pelo_topo_cai_na_regra_conservadora():
    """Topo visível mas sem geometria válida (aqui H_real == altura da câmera e o topo
    está acima do horizonte → d_topo = 0) → truncated_top=True para o núcleo forçar."""
    calib = Calibracao(f_px=500, cx_px=320, cy_px=240, altura_camera_m=1.0, inclinacao_graus=0)
    p = detection_to_perception(
        make_detection(y1=140, y2=360, truncated_bottom=True), altura_real_m=1.0, calib=calib
    )
    assert p is not None
    assert p.truncated is True
    assert p.truncated_top is True


def test_detections_to_perceptions_pula_classe_sem_altura_e_preserva_a_outra():
    calib = Calibracao(f_px=500, cx_px=320, cy_px=240, altura_camera_m=1.0, inclinacao_graus=0)
    pessoa = make_detection(y1=140, y2=340)
    placa = Detection(
        track_id=2,
        cls="stop sign",
        conf=0.8,
        x1=300,
        y1=140,
        x2=340,
        y2=340,
        truncated=False,
        truncated_top=False,
        truncated_bottom=False,
        t_capture=0.0,
    )
    resultado = detections_to_perceptions([pessoa, placa], CLASSES, calib)
    assert len(resultado) == 1
    assert resultado[0].cls == "person"


def test_detections_to_perceptions_classe_desconhecida_e_ignorada():
    calib = Calibracao(f_px=500, cx_px=320, cy_px=240, altura_camera_m=1.0, inclinacao_graus=0)
    desconhecida = Detection(
        track_id=3,
        cls="skateboard",
        conf=0.9,
        x1=300,
        y1=140,
        x2=340,
        y2=340,
        truncated=False,
        truncated_top=False,
        truncated_bottom=False,
        t_capture=0.0,
    )
    assert detections_to_perceptions([desconhecida], CLASSES, calib) == []
