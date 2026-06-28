"""PoC — 엔진이 실제로 되는지 숫자로 검증.

검증 목표:
1) 창 종류별(단창/이중창/시스템창) 결로 임계습도가 정말 크게 갈리는가
2) 북향 외벽 모서리 곰팡이 판정이 말이 되는가
3) 역산 모드(습도계 없이 '습도 N% 넘으면 위험')가 동작하는가
"""
from engine import assess, dew_point
from data import lookup_u, lookup_rsi

# 시나리오 공통 조건: 서울 동절기
T_IN = 22.0      # 실내온도 가정
T_OUT = -1.0     # 서울 현재 외기(예시)

print(f"[조건] 실내 {T_IN}° / 외기 {T_OUT}°\n")

# ── 검증 1: 창 종류별 결로/곰팡이 임계습도 ──────────────────
print("■ 창 종류별 (역산 모드 — 습도 없이 임계만)")
print(f"{'창종류':<10}{'표면온도':>8}{'결로임계':>9}{'곰팡이임계':>10}")
for win in ["단창", "이중창", "시스템창"]:
    r = assess(T_IN, T_OUT, lookup_u(win), lookup_rsi("창"))
    print(f"{win:<10}{r['t_si']:>7}°{r['cond_rh']:>8}%{r['mold_rh']:>9}%")

# ── 검증 2: 북향 외벽 모서리 곰팡이 (현재 습도 50%) ──────────
print("\n■ 북향 외벽 모서리, 실내습도 50% 일 때")
r = assess(T_IN, T_OUT, lookup_u("외벽_부실"), lookup_rsi("모서리"), rh_in=50.0)
print(f"  표면온도 {r['t_si']}° / 노점 {r['dew_point']}° / 표면습도 {r['surface_rh']}%")
print(f"  fRsi={r['f_rsi']}  →  결로: {r['condensation']} / 곰팡이위험: {r['mold_risk']}")
print(f"  → 이 방은 습도 {r['mold_rh']}% 넘으면 곰팡이, {r['cond_rh']}% 넘으면 물맺힘")

# ── 검증 3: 같은 벽이 단열 양호하면? (대조) ─────────────────
print("\n■ 같은 위치, 단열 양호 외벽이면")
r2 = assess(T_IN, T_OUT, lookup_u("외벽_양호"), lookup_rsi("모서리"), rh_in=50.0)
print(f"  표면온도 {r2['t_si']}° / 곰팡이위험: {r2['mold_risk']}")
print(f"  → 곰팡이 임계 {r2['mold_rh']}% (부실 {r['mold_rh']}% 대비 크게 여유)")
