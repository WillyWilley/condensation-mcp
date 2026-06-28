"""결로·곰팡이 판정 물리 엔진 (해자 1~2층).

전부 대수식 — 메시·PDE 없음. 출처:
- 노점/포화수증기압: Magnus 식 (over water)
- 표면온도: 1D 정상상태 열저항 (ISO 6946)
- 결로/곰팡이 임계: ISO 13788 (표면 RH 100% / 80%)
"""
import math


# ── 습공기(psychrometrics) ────────────────────────────────
def sat_vapor_pressure(T: float) -> float:
    """포화수증기압 [hPa]. Magnus 식 (물 표면 기준)."""
    return 6.112 * math.exp(17.62 * T / (243.12 + T))


def dew_point(T: float, rh: float) -> float:
    """노점온도 [°C]. T[°C], rh[%]."""
    gamma = math.log(rh / 100.0) + 17.62 * T / (243.12 + T)
    return 243.12 * gamma / (17.62 - gamma)


# ── 열전달 ────────────────────────────────────────────────
def surface_temp(t_in: float, t_out: float, u: float, rsi: float) -> float:
    """벽/창 안쪽 표면온도 [°C].
    T_si = T_in − U·Rsi·(T_in − T_out)
    rsi: 실내 표면 열전달저항 [m²K/W] (평면 0.13, 모서리/가구뒤 0.25)

    물리 백스톱: 정상상태에서 표면온도는 항상 외기~실내 사이.
    비현실적 조합(U·Rsi>1, 예: 단창+모서리)이 범위를 벗어나면 클램프.
    """
    ts = t_in - u * rsi * (t_in - t_out)
    lo, hi = (t_out, t_in) if t_out <= t_in else (t_in, t_out)
    return min(hi, max(lo, ts))


def f_rsi(t_si: float, t_in: float, t_out: float) -> float:
    """표면온도계수 fRsi = (T_si − T_out)/(T_in − T_out)  (ISO 13788)."""
    if t_in == t_out:
        return 1.0
    return (t_si - t_out) / (t_in - t_out)


# ── 임계 실내습도 역산 (★습도계 없이도 답) ──────────────────
def condensation_rh(t_in: float, t_si: float) -> float:
    """결로 시작 실내습도 [%] — 표면 RH 100% 도달.
    RH_air = 100 · es(T_si)/es(T_in)
    """
    return 100.0 * sat_vapor_pressure(t_si) / sat_vapor_pressure(t_in)


def mold_rh(t_in: float, t_si: float, crit: float = 80.0) -> float:
    """곰팡이 시작 실내습도 [%] — 표면 RH 80%(ISO 13788) 도달.
    결로보다 낮은(=먼저 오는) 임계.
    """
    return crit * sat_vapor_pressure(t_si) / sat_vapor_pressure(t_in)


def surface_rh(t_in: float, rh_in: float, t_si: float) -> float:
    """현재 실내습도일 때 표면 상대습도 [%]."""
    vapor = rh_in / 100.0 * sat_vapor_pressure(t_in)
    return vapor / sat_vapor_pressure(t_si) * 100.0


# ── 종합 판정 ─────────────────────────────────────────────
def assess(t_in: float, t_out: float, u: float, rsi: float,
           rh_in: float | None = None) -> dict:
    """한 표면(벽/창)의 결로·곰팡이 판정.

    rh_in 이 None 이면 역산 모드(임계습도만), 주어지면 현재 상태 판정까지.
    """
    t_si = surface_temp(t_in, t_out, u, rsi)
    out = {
        "t_si": round(t_si, 1),
        "f_rsi": round(f_rsi(t_si, t_in, t_out), 2),
        "cond_rh": round(condensation_rh(t_in, t_si)),   # 결로 임계 습도
        "mold_rh": round(mold_rh(t_in, t_si)),           # 곰팡이 임계 습도
    }
    if rh_in is not None:
        td = dew_point(t_in, rh_in)
        s_rh = surface_rh(t_in, rh_in, t_si)
        out.update({
            "rh_in": rh_in,
            "dew_point": round(td, 1),
            "surface_rh": round(s_rh),
            "condensation": t_si < td,            # 결로 발생?
            "mold_risk": s_rh >= 80.0,            # 곰팡이 위험?
        })
    return out
