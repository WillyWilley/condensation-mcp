"""핵심 로직 — 입력 해석 + 엔진 호출 + 처방 계산.

MCP 의존성 없음(순수 함수) → 단독 테스트 가능.
server.py 는 이걸 얇게 감싸기만 한다.
"""
from engine import assess, surface_temp, mold_rh, condensation_rh, sat_vapor_pressure
from data import lookup_u, lookup_rsi, U_VALUES, RSI


def resolve_u(surface_key: str) -> float:
    """표면 묘사 키 → U값. 미등록이면 가장 보수적(나쁜)으로."""
    if surface_key in U_VALUES:
        return U_VALUES[surface_key]
    # 모르면 안전하게 '나쁜 단열' 가정
    return U_VALUES["외벽_부실"]


def assess_full(
    t_out: float,
    surface_key: str,
    spot: str = "벽면",
    t_in: float = 22.0,
    rh_in: float | None = None,
    outdoor_rh: float | None = None,
    region: str = "",
) -> dict:
    """한 표면 진단 + 처방 묶음 반환."""
    u = resolve_u(surface_key)
    rsi = lookup_rsi(spot)
    r = assess(t_in, t_out, u, rsi, rh_in=rh_in)

    # ── 처방 계산 ──
    presc = []
    mold_th = int(r["mold_rh"])

    if mold_th >= 100:
        # 표면이 충분히 따뜻 → 위험 없음. 모순된 조치 내지 말 것.
        presc.append("지금 외기 조건에선 결로·곰팡이 위험이 없어 — 특별한 조치 불필요 👍")
    else:
        # ① 습도 낮추기 — 임계가 현실적 하한(겨울 ~40%)보다 낮으면 습도만으론 불가
        REALISTIC_MIN = 40
        if mold_th < REALISTIC_MIN:
            presc.append(f"곰팡이 임계({mold_th}%)가 너무 낮아 습도 조절만으론 한계 → 아래 단열 처방이 근본")
        elif rh_in is not None and r.get("mold_risk"):
            presc.append(f"습도 {int(rh_in)}→{mold_th-1}%로 낮추면 곰팡이 임계 아래 (환기·제습·실내빨래 금지)")
        else:
            presc.append(f"습도 {mold_th}% 아래로 유지 (그 위는 곰팡이권)")

        # ② 난방 효과 — ★절대수분 고정(환기 없이 데우기) 기준 표면습도 변화로 평가★
        #   (RH 기준 임계로 비교하면 노점 상승효과 때문에 방향이 뒤집혀 보임 → 잘못된 비교)
        t_si_up = surface_temp(t_in + 2, t_out, u, rsi)
        if rh_in is not None:
            vapor = rh_in / 100.0 * sat_vapor_pressure(t_in)  # 현재 절대수분
            srh_now = min(100, round(vapor / sat_vapor_pressure(r["t_si"]) * 100))
            srh_up = min(100, round(vapor / sat_vapor_pressure(t_si_up) * 100))
            if srh_up < srh_now:
                presc.append(f"난방 {int(t_in)}→{int(t_in)+2}°면 표면 {round(t_si_up,1)}°·표면습도 {srh_now}→{srh_up}%로 ↓ (환기 병행하면 더 효과)")
            else:
                presc.append("난방만으론 이 표면엔 효과 적음 → 습도↓·단열이 우선")
        else:
            presc.append(f"난방으로 표면온도 {round(r['t_si'],1)}→{round(t_si_up,1)}° 올리면 결로 덜함 (환기 병행)")

        # ③ 모서리/가구뒤면 띄우기
        if spot in ("모서리", "가구뒤", "천장모서리"):
            presc.append("가구·옷장을 벽에서 5cm 띄우기 (뒤는 공기 정체로 더 차가움 = 곰팡이 명당)")

        # ④ 단창이면 근본 처방
        if surface_key == "단창":
            presc.append("단창은 표면이 너무 차가워 한계 → 단열필름/내창 추가가 근본 해결")

    return {
        "region": region,
        "surface_key": surface_key,
        "spot": spot,
        "t_in": t_in,
        "t_out": t_out,
        "outdoor_rh": outdoor_rh,
        "u": u,
        "rsi": rsi,
        **r,
        "prescription": presc,
    }
