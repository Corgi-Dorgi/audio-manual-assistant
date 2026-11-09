"""가상 매뉴얼: 쪽 기록이 맞는지, 빠진 사양이 표에 없는지, 본문이 탭 위치를 말하지 않는지.
홀드아웃 제조사는 쓰지 않는다 (테스트 전용 이름·시드)."""
import pymupdf

from domains.audio.devices import make_maker
from domains.audio.manual import build_manual
from domains.audio.render import DEV_STYLES


def test_manual_anchors_and_dropped(tmp_path):
    maker = make_maker("Test Maker", seed=5, p_drop=1.0)        # 모든 장비에서 사양 하나씩 뺀다
    out = tmp_path / "m.pdf"
    meta = build_manual(maker, str(out), DEV_STYLES, seed=5)
    pdf = pymupdf.open(out)
    for f in meta["figures"]:
        assert pdf[f["page"] - 1].get_images(), f
        assert f["style"] in DEV_STYLES
    assert len(maker.dropped) == len(maker.mixers + maker.wireless + maker.dsps)
    text = " ".join(p.get_text() for p in pdf)
    labels = {"aux_buses": "Aux (monitor) buses", "fx_racks": "FX racks", "matrices": "Matrix buses",
              "tuning_mhz": "Tuning range", "max_delay_ms": "Maximum output delay"}
    for model, field in maker.dropped:
        page = pdf[meta["anchors"][f"{model}|spec"] - 1].get_text()
        if field in labels:
            assert labels[field] not in page, (model, field)
    for word in ("pre-fader", "post-fader", "after-fader"):
        assert word not in text.lower()     # 탭 정보는 그림 안에만
