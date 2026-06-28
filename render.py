"""카카오톡 텍스트 렌더 — ━프레임 블록.

플레이북 교훈: 보여줄 건 ━로 감싸 '통째로 표시' 신호. 길면 드롭되니 압축.
진단+처방을 한 블록에(블록 여럿이면 드롭 취약).
"""

_BAR = "━" * 20

# 표면 묘사 라벨
_LABEL = {
    "단창": "단창", "이중창": "이중창", "시스템창": "시스템창",
    "외벽_무단열": "외벽(무단열)", "외벽_부실": "외벽(단열부실)",
    "외벽_양호": "외벽(단열양호)", "내벽": "내벽",
}


def render(d: dict) -> str:
    """assess_full 결과 → ━블록 텍스트."""
    surf = _LABEL.get(d["surface_key"], d["surface_key"])
    head_loc = f"{d['region']} " if d.get("region") else ""
    icon = "💧" if d["surface_key"] in ("단창", "이중창", "시스템창") else "🍃"

    lines = [_BAR]
    lines.append(f"{icon} {head_loc}{surf} · {d['spot']}")
    wn = f" ({d['weather_note']})" if d.get("weather_note") else ""
    lines.append(f"📍 외기 {d['t_out']:g}°{wn} / 실내 {d['t_in']:g}°"
                 + (f"·습도 {int(d['rh_in'])}%" if d.get("rh_in") is not None else " 가정"))
    lines.append("")
    lines.append(f"표면온도 ≈ {d['t_si']}°")

    if d.get("rh_in") is not None:
        # 현재 상태 판정
        cond = "💧 결로 발생" if d["condensation"] else "결로 없음"
        mold = "🔴 곰팡이 위험" if d["mold_risk"] else "🟢 곰팡이 안전"
        srh = min(100, d['surface_rh'])  # 100% 넘으면 곧 결로 — 표시는 캡
        lines.append(f"노점 {d['dew_point']}° / 표면습도 {srh}%")
        lines.append(f"→ {cond} · {mold}")
    # 역산(항상 유용) — 임계 100% 초과는 '사실상 안 생김'
    mr, cr = d["mold_rh"], d["cond_rh"]
    if mr >= 100:
        lines.append("→ 표면이 따뜻해 지금 외기론 결로·곰팡이 걱정 없어 👍")
    elif cr >= 100:
        lines.append(f"→ 습도 {mr}% 넘으면 곰팡이 (결로(물맺힘)는 사실상 없음)")
    else:
        lines.append(f"→ 습도 {mr}% 넘으면 곰팡이, {cr}% 넘으면 물맺힘")

    lines.append("")
    lines.append("💡 이렇게 막아요")
    for i, p in enumerate(d["prescription"], 1):
        lines.append(f" {i}. {p}")

    lines.append("")
    if d["t_in"] > d["t_out"]:
        lines.append(f"✅ 검산: ISO 13788 fRsi={d['f_rsi']} (U={d['u']}·Rsi={d['rsi']})")
    else:
        # 냉방기(실내<외기): fRsi 정의역 밖 — 표면온도로 직접 검산 표기
        lines.append(f"✅ 검산: 표면 {d['t_si']}° (U={d['u']}·Rsi={d['rsi']}, 냉방 역결로)")
    lines.append(_BAR)
    return "\n".join(lines)
