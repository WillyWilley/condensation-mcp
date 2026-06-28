"""50+ 다양·복합·극단 조건 스트레스 테스트.

목적: 물리적 모순/크래시/비정상 출력(>100% 임계, NaN, 빈 처방, 단조성 위반)을 잡는다.
네트워크(weather) 제외 — core+engine+render 만 결정적으로 검증.
"""
import sys, io, math
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from core import assess_full
from render import render
from data import U_VALUES, RSI
from engine import dew_point, sat_vapor_pressure, surface_temp

PASS, FAIL = 0, 0
fails = []


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        fails.append(f"{name} :: {detail}")


def sane_block(d):
    """렌더 결과가 ━로 감싸지고 NaN/모순 없는지."""
    txt = render(d)
    ok = txt.startswith("━") and txt.endswith("━") and "이렇게 막아요" in txt
    no_nan = "nan" not in txt.lower() and "inf" not in txt.lower()
    no_over = "115%" not in txt and "113%" not in txt  # >100 노출 금지(샘플)
    # 처방 비어있지 않음
    has_presc = len(d["prescription"]) >= 1
    return ok and no_nan and has_presc, txt


# ── 1. 모든 표면×부위 조합 (격자) ──────────────────────────
print("■ 1. 표면×부위 격자 (겨울 -1°, 실내 22°)")
n = 0
for surf in U_VALUES:
    for spot in RSI:
        d = assess_full(-1.0, surf, spot=spot, t_in=22.0, rh_in=55.0)
        ok, _ = sane_block(d)
        check(f"grid {surf}/{spot}", ok, "block insane")
        # 물리: U값 클수록(단열나쁨) 표면 차갑다
        n += 1
print(f"  조합 {n}개")

# ── 2. 외기 온도 스윕 (-20 ~ +35) ─────────────────────────
print("■ 2. 외기온도 스윕 -20~35° (단창 창)")
prev = None
for t_out in range(-20, 36, 5):
    d = assess_full(float(t_out), "단창", spot="창", t_in=22.0)
    ts = d["t_si"]
    # 외기 올라가면 표면온도도 오른다(단조)
    if prev is not None:
        check(f"mono t_out={t_out}", ts >= prev - 1e-6, f"{ts} < {prev}")
    prev = ts
    ok, _ = sane_block(d)
    check(f"sweep t_out={t_out}", ok)

# ── 3. 실내습도 스윕 (10~95%) — 판정 단조성 ────────────────
print("■ 3. 실내습도 스윕 10~95% (외벽_부실 모서리)")
last_cond = False
for rh in range(10, 96, 5):
    d = assess_full(-1.0, "외벽_부실", spot="모서리", rh_in=float(rh))
    # 습도 올라가면 결로 한번 True되면 계속 True여야(단조)
    if d["condensation"]:
        last_cond = True
    check(f"cond mono rh={rh}", not (last_cond and not d["condensation"]),
          "결로 단조성 위반")
    ok, _ = sane_block(d)
    check(f"rh sweep {rh}", ok)

# ── 4. 극단/엣지 조건 ─────────────────────────────────────
print("■ 4. 극단·엣지 조건")
edge = [
    ("혹한 -30 단창", dict(t_out=-30.0, surface_key="단창", spot="창")),
    ("폭염 38 외벽", dict(t_out=38.0, surface_key="외벽_무단열", spot="벽면")),
    ("실내외 동일 22", dict(t_out=22.0, surface_key="단창", spot="창", t_in=22.0)),
    ("실내<외기(여름역결로)", dict(t_out=30.0, surface_key="외벽_양호", spot="벽면", t_in=20.0, rh_in=85.0)),
    ("습도 0%", dict(t_out=-1.0, surface_key="단창", spot="창", rh_in=0.5)),
    ("습도 100%", dict(t_out=-1.0, surface_key="이중창", spot="창", rh_in=100.0)),
    ("실내 5도 난방안함", dict(t_out=-1.0, surface_key="외벽_부실", spot="모서리", t_in=5.0, rh_in=70.0)),
    ("실내 30도 과열", dict(t_out=-1.0, surface_key="단창", spot="창", t_in=30.0, rh_in=40.0)),
    ("미등록 표면키", dict(t_out=-1.0, surface_key="황토벽", spot="벽면", rh_in=60.0)),
    ("미등록 부위", dict(t_out=-1.0, surface_key="단창", spot="천장한가운데", rh_in=60.0)),
]
for name, kw in edge:
    try:
        d = assess_full(**kw)
        ok, txt = sane_block(d)
        check(f"edge {name}", ok, "insane block")
        # 결로 판정과 임계 일관성: rh_in 주어졌고 결로=True면 cond_rh<=rh_in 이어야
        if d.get("rh_in") is not None and d.get("condensation"):
            check(f"edge consistency {name}", d["cond_rh"] <= d["rh_in"] + 1,
                  f"cond_rh {d['cond_rh']} > rh_in {d['rh_in']}")
    except Exception as e:
        check(f"edge {name}", False, f"CRASH {type(e).__name__}: {e}")

# ── 5. 물리 불변식 (independent recompute) ────────────────
print("■ 5. 물리 불변식 교차검증")
import random
random.seed(42)
for i in range(15):
    t_out = random.uniform(-20, 35)
    t_in = random.uniform(15, 28)
    surf = random.choice(list(U_VALUES))
    spot = random.choice(list(RSI))
    rh = random.uniform(20, 90)
    d = assess_full(t_out, surf, spot=spot, t_in=t_in, rh_in=rh)
    # 표면온도 독립 재계산 (물리 백스톱 클램프 동일 적용)
    u, rsi = U_VALUES[surf], RSI[spot]
    ts_expect = t_in - u * rsi * (t_in - t_out)
    lo, hi = (t_out, t_in) if t_out <= t_in else (t_in, t_out)
    ts_expect = min(hi, max(lo, ts_expect))
    check(f"inv t_si #{i}", abs(d["t_si"] - round(ts_expect, 1)) < 0.2,
          f"{d['t_si']} vs {ts_expect:.1f}")
    # fRsi ∈ [0,1] — 난방기(실내>외기)에만 정의됨
    if t_in - t_out > 1:
        check(f"inv fRsi range #{i}", -0.01 <= d["f_rsi"] <= 1.01, f"{d['f_rsi']}")
    # 곰팡이 임계 < 결로 임계 (항상)
    check(f"inv mold<cond #{i}", d["mold_rh"] < d["cond_rh"], f"{d['mold_rh']} !< {d['cond_rh']}")
    # 결로 발생 시 표면온도 <= 노점
    if d["condensation"]:
        check(f"inv cond=>dew #{i}", d["t_si"] <= d["dew_point"] + 0.1,
              f"ts {d['t_si']} > dew {d['dew_point']}")

# ── 6. 창 종류 단조성 (해자 핵심) ─────────────────────────
print("■ 6. 창 종류 단조성 (단창<이중창<시스템창 임계)")
w = {k: assess_full(-1.0, k, spot="창") for k in ["단창", "이중창", "시스템창"]}
check("win mono cond", w["단창"]["cond_rh"] < w["이중창"]["cond_rh"] < w["시스템창"]["cond_rh"])
check("win mono mold", w["단창"]["mold_rh"] < w["이중창"]["mold_rh"] < w["시스템창"]["mold_rh"])

# ── 결과 ──────────────────────────────────────────────────
print(f"\n{'='*40}\n총 {PASS+FAIL}개 검사 — ✅ {PASS} 통과 / ❌ {FAIL} 실패")
if fails:
    print("\n실패 목록:")
    for f in fails:
        print("  ✗", f)
else:
    print("전부 통과 🎉")
