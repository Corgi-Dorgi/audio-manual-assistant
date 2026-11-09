"""가상 제조사 매뉴얼 PDF 생성. 원본 매뉴얼 문장을 베끼지 않고 여기 적은 문장 틀만 쓴다.

규칙
- 사양 값은 표(T 근거)에, 탭 위치·신호 순서는 그림(F 근거)에만 둔다. 본문은 그림 내용을 말하지 않는다.
- 빠진 사양(None)은 표에서 행 자체를 뺀다 → 판정 불가 문항의 근거 없음.
- 각 표·그림이 실린 쪽을 anchors에 기록한다 → 채점기의 정답 근거 쪽.
"""
from __future__ import annotations

import io
import random

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from domains.audio.devices import DspSpec, Maker, MixerSpec, WirelessSpec
from domains.audio.render import STYLES, draw_flow

_SS = getSampleStyleSheet()
H1, H2, BODY, SMALL = _SS["Heading1"], _SS["Heading2"], _SS["BodyText"], _SS["Italic"]

INTRO = {
    "mixer": [
        "The {model} is a compact digital mixing console for live sound and installed systems.",
        "{model} combines local inputs, flexible bus routing and onboard effects in one desk.",
        "Designed for touring and small venues, the {model} mixer offers fast setup and recallable scenes.",
    ],
    "wireless": [
        "The {model} is a true-diversity UHF wireless receiver for vocal and instrument systems.",
        "{model} provides automatic frequency scanning and grouped channel presets for multi-channel setups.",
    ],
    "dsp": [
        "The {model} is a loudspeaker management processor with input EQ, crossovers and output delay.",
        "{model} routes analog inputs to processed outputs for system tuning and alignment.",
    ],
}
FIG_NOTE = [
    "Refer to the figure below for the order of processing blocks and the send tap points.",
    "The following diagram shows how the channel signal is processed and where each send is taken.",
    "Signal flow of this channel type is shown below.",
]


class _Doc(SimpleDocTemplate):
    """afterFlowable 로 표·그림이 실린 쪽을 기록한다."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.anchors: dict[str, int] = {}

    def afterFlowable(self, flowable):
        key = getattr(flowable, "_anchor", None)
        if key and key not in self.anchors:
            self.anchors[key] = self.page


def _anchored(flowable, key):
    flowable._anchor = key
    return flowable


def _table(rows, key):
    t = Table(rows, colWidths=[70 * mm, 90 * mm], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dddddd")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))
    return _anchored(t, key)


def _spec_rows(spec) -> list[list[str]]:
    rows = [["Parameter", "Value"]]
    if isinstance(spec, MixerSpec):
        if spec.local_inputs is not None:
            rows.append(["Input channels (local)", f"{spec.local_inputs}"])
        if spec.max_inputs is not None:
            rows.append(["Input channels with stage box", f"up to {spec.max_inputs}"])
        for label, v in (("Aux (monitor) buses", spec.aux_buses), ("FX racks", spec.fx_racks),
                         ("Matrix buses", spec.matrices)):
            if v is not None:
                rows.append([label, f"{v}"])
    elif isinstance(spec, WirelessSpec):
        rows.append(["Frequency band", spec.band])
        if spec.tuning_mhz is not None:
            rows.append(["Tuning range", f"{spec.tuning_mhz[0]:.0f} - {spec.tuning_mhz[1]:.0f} MHz"])
        if spec.min_spacing_khz is not None:
            rows.append(["Minimum channel spacing", f"{spec.min_spacing_khz:.0f} kHz"])
    elif isinstance(spec, DspSpec):
        for label, v in (("Analog inputs", spec.inputs), ("Analog outputs", spec.outputs)):
            if v is not None:
                rows.append([label, f"{v}"])
        if spec.max_delay_ms is not None:
            rows.append(["Maximum output delay", f"{spec.max_delay_ms:g} ms"])
    return rows


def _figure(flow, style_name, caption, key, max_w=170 * mm, max_h=200 * mm):
    img = draw_flow(flow, STYLES[style_name], caption)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    scale = min(max_w / img.width, max_h / img.height)
    return _anchored(Image(buf, width=img.width * scale, height=img.height * scale), key)


def build_manual(maker: Maker, out_pdf: str, styles: tuple[str, ...], seed: int) -> dict:
    """매뉴얼 PDF를 만들고 정답 계산에 쓸 메타데이터(쪽 번호, 그림 양식)를 돌려준다."""
    rng = random.Random(seed)
    doc = _Doc(out_pdf, pagesize=A4, title=f"{maker.name} Product Manual", author=maker.name,
               leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm)
    story = [Paragraph(f"{maker.name}", _SS["Title"]),
             Paragraph("Product Manual — Mixers, Wireless Systems and Processors", H2),
             Paragraph("Fictional manufacturer. This document was generated for an evaluation study.", SMALL),
             PageBreak()]
    figures = []
    fig_no = 0
    for kind, specs in (("mixer", maker.mixers), ("wireless", maker.wireless), ("dsp", maker.dsps)):
        for spec in specs:
            story += [Paragraph(f"{spec.model}", H1),
                      Paragraph(rng.choice(INTRO[kind]).format(model=spec.model), BODY), Spacer(1, 4 * mm),
                      Paragraph("Specifications", H2), _table(_spec_rows(spec), f"{spec.model}|spec"),
                      Spacer(1, 4 * mm)]
            if isinstance(spec, WirelessSpec) and spec.group_channels is not None:
                rows = [["Group", "Compatible channels"]] + [[g, str(n)] for g, n in spec.group_channels.items()]
                story += [Paragraph("Frequency groups", H2), _table(rows, f"{spec.model}|groups")]
            if isinstance(spec, DspSpec) and spec.routing is not None:
                rows = [["Input", "Assignable outputs"]] + [
                    [f"IN {i}", ", ".join(f"OUT {o}" for o in outs)] for i, outs in spec.routing.items()]
                story += [Paragraph("Routing", H2), _table(rows, f"{spec.model}|routing")]
            if isinstance(spec, MixerSpec):
                for title, flow in spec.flows.items():
                    fig_no += 1
                    st = rng.choice(styles)
                    key = f"{spec.model}|flow|{title}"
                    story += [Paragraph(title, H2), Paragraph(rng.choice(FIG_NOTE), BODY),
                              _figure(flow, st, f"Fig. {fig_no}  {spec.model} — {title}", key),
                              Spacer(1, 6 * mm)]
                    figures.append({"model": spec.model, "title": title, "fig_no": fig_no, "style": st, "key": key})
            story.append(PageBreak())
    doc.build(story)
    for f in figures:
        f["page"] = doc.anchors[f["key"]]
    return {"anchors": doc.anchors, "figures": figures}
