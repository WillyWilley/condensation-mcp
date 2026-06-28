"""심화 논리 정합성 테스트 — 물리 불변식 + 복합 시나리오.

'안 터지나'가 아니라 '결과가 논리적으로 일관되나'를 본다.
검증 불변식:
 I1 결로면 반드시 곰팡이 (표면RH 100%>80%)
 I2 임계-판정 분할 일치: rh_in≥cond_rh ⟺ 결로, rh_in≥mold_rh ⟺ 곰팡이
 I3 표면온도 ∈ [외기,실내]
 I4 곰팡이임계 < 결로임계
 I5 단열↑(U↓) → 임계↑ (단조)
 I6 외기↑ → 표면온도↑·임계↑ (단조)
 I7 fRsi ≈ 1−U·Rsi, 온도와 무관(난방기)
 I8 난방(절대수분 고정) → 표면습도 절대 안 나빠짐
 I9 노점(T,100%)=T
"""
import sys, io, random, itertools
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from core import assess_full
from render import render
from engine import (dew_point, sat_vapor_pressure, surface_temp,
                    condensation_rh, mold_rh, surface_rh)
from data import U_VALUES, RSI

P = {"ok": 0, "fail": 0}
fails = []
def ck(name, cond, detail=""):
    if cond: P["ok"] += 1
    else: P["fail"] += 1; fails.append(f"{name} :: {detail}")


# ── I9 노점 항등 + 단조 ───────────────────────────────────
for T in range(-10, 36, 5):
    ck(f"I9 dew(T,100)=T T={T}", abs(dew_point(T, 100) - T) < 0.05, f"{dew_point(T,100):.2f}")
    ck(f"I9 dew<=T T={T}", dew_point(T, 60) <= T + 1e-6)
# 노점 RH 단조 증가
for T in (0, 20):
    ds = [dew_point(T, rh) for rh in range(10, 101, 10)]
    ck(f"I9 dew mono rh T={T}", all(a <= b + 1e-9 for a, b in zip(ds, ds[1:])))


# ── 대규모 랜덤 그리드 (불변식 I1~I4,I8) ──────────────────
random.seed(7)
N = 400
for i in range(N):
    t_out = random.uniform(-25, 35)
    t_in = random.uniform(14, 30)
    surf = random.choice(list(U_VALUES))
    spot = random.choice(list(RSI))
    rh = random.uniform(15, 98)
    d = assess_full(t_out, surf, spot=spot, t_in=t_in, rh_in=rh)

    # I3 표면온도 범위
    lo, hi = min(t_out, t_in), max(t_out, t_in)
    ck(f"I3 #{i}", lo - 0.05 <= d["t_si"] <= hi + 0.05, f"{d['t_si']} not in [{lo:.1f},{hi:.1f}]")
    # I4 곰팡이임계 < 결로임계 (원값은 항상 strict; 표시 반올림은 동률 허용)
    ck(f"I4raw #{i}", mold_rh(t_in, d["t_si"]) < condensation_rh(t_in, d["t_si"]))
    ck(f"I4disp #{i}", d["mold_rh"] <= d["cond_rh"], f"{d['mold_rh']} > {d['cond_rh']}")
    # I1 결로 ⟹ 곰팡이
    if d["condensation"]:
        ck(f"I1 #{i}", d["mold_risk"], "결로인데 곰팡이False")
    # I2 임계-판정 분할 (난방기·냉방기 모두; 경계 ±1.5% 허용)
    th_m = mold_rh(t_in, d["t_si"])
    th_c = condensation_rh(t_in, d["t_si"])
    exp_mold = rh >= th_m - 1e-9
    exp_cond = rh >= th_c - 1e-9
    if abs(rh - th_m) > 1.5:
        ck(f"I2mold #{i}", d["mold_risk"] == exp_mold, f"rh{rh:.1f} thm{th_m:.1f} got{d['mold_risk']}")
    if abs(rh - th_c) > 1.5:
        ck(f"I2cond #{i}", d["condensation"] == exp_cond, f"rh{rh:.1f} thc{th_c:.1f} got{d['condensation']}")
    # I8 난방 절대수분 고정 → 표면습도 악화 없음
    #   유효 영역만: 비-degenerate(U·Rsi<1) + 물리범위(표면습도≤100, 과포화 제외) + 난방기(t_in>t_out)
    vapor = rh / 100 * sat_vapor_pressure(t_in)
    ts_up = surface_temp(t_in + 2, t_out, U_VALUES[surf], RSI[spot])
    srh_now = vapor / sat_vapor_pressure(d["t_si"]) * 100
    srh_up = vapor / sat_vapor_pressure(ts_up) * 100
    if U_VALUES[surf] * RSI[spot] < 1 and srh_now <= 100 and t_in > t_out:
        ck(f"I8 #{i}", srh_up <= srh_now + 1e-6, f"난방후 표면습도 악화 {srh_now:.1f}->{srh_up:.1f}")


# ── I5 단열 단조: U 클수록 임계 작다 ──────────────────────
for spot in ["창", "벽면", "모서리"]:
    surfs = sorted(U_VALUES, key=lambda k: U_VALUES[k])  # U 오름차순(단열 나빠짐)
    ths = [assess_full(-1.0, s, spot=spot)["cond_rh"] for s in surfs]
    ck(f"I5 mono {spot}", all(a >= b - 1e-9 for a, b in zip(ths, ths[1:])),
       f"{list(zip(surfs,ths))}")


# ── I6 외기 단조: 외기↑ → 표면↑, 임계↑ ───────────────────
for surf in ["단창", "외벽_부실", "외벽_양호"]:
    ts = [assess_full(float(t), surf, spot="벽면")["t_si"] for t in range(-20, 21, 5)]
    ck(f"I6 t_si mono {surf}", all(a <= b + 1e-9 for a, b in zip(ts, ts[1:])), str(ts))
    cr = [assess_full(float(t), surf, spot="벽면")["cond_rh"] for t in range(-20, 21, 5)]
    ck(f"I6 cond mono {surf}", all(a <= b + 1e-9 for a, b in zip(cr, cr[1:])), str(cr))


# ── I7 fRsi = 1−U·Rsi, 온도 무관(난방기, 비클램프) ────────
for surf, spot in itertools.product(["외벽_양호", "외벽_부실", "이중창"], ["벽면", "모서리"]):
    u, rsi = U_VALUES[surf], RSI[spot]
    if u * rsi >= 1:  # 클램프 영역 제외
        continue
    vals = [assess_full(float(t), surf, spot=spot, t_in=22.0)["f_rsi"] for t in (-15, -5, 5)]
    ck(f"I7 fRsi const {surf}/{spot}", max(vals) - min(vals) < 0.02, str(vals))
    ck(f"I7 fRsi=1-URsi {surf}/{spot}", abs(vals[0] - (1 - u * rsi)) < 0.02, f"{vals[0]} vs {1-u*rsi:.2f}")


print(f"{'='*48}\n불변식 검사: ✅ {P['ok']} / ❌ {P['fail']}")
if fails:
    print("실패:")
    for f in fails[:30]:
        print("  ✗", f)


# ── 복합 실제 시나리오 (사람이 논리 판단) ─────────────────
print("\n" + "="*48 + "\n■ 복합 실제 시나리오 (논리 검토용)\n")
SCEN = [
    ("반지하 원룸 겨울 (외벽무단열·습도75·환기X)",
     dict(t_out=-3.0, surface_key="외벽_무단열", spot="벽면", t_in=18.0, rh_in=75.0)),
    ("북향침실 옷장 뒤 (부실단열·습도60)",
     dict(t_out=-5.0, surface_key="외벽_부실", spot="가구뒤", t_in=21.0, rh_in=60.0)),
    ("신축아파트 단열양호 벽면 (입주전 습기 70)",
     dict(t_out=-1.0, surface_key="외벽_양호", spot="벽면", t_in=20.0, rh_in=70.0)),
    ("욕실인접벽 (양호단열인데 습도 90)",
     dict(t_out=2.0, surface_key="외벽_양호", spot="모서리", t_in=23.0, rh_in=90.0)),
    ("난방 빵빵 단창 거실 (실26·습도45)",
     dict(t_out=-8.0, surface_key="단창", spot="창", t_in=26.0, rh_in=45.0)),
    ("환절기 시스템창 (외12·습도55)",
     dict(t_out=12.0, surface_key="시스템창", spot="창", t_in=22.0, rh_in=55.0)),
]
for name, kw in SCEN:
    print(f"〔{name}〕")
    print(render(assess_full(**kw)))
    print()
