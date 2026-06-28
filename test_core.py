"""core + render E2E 스모크 테스트 (mcp 불필요)."""
from core import assess_full
from render import render


def test_window_thresholds_spread():
    """창 종류로 결로 임계가 크게 갈리는가."""
    s = {w: assess_full(-1.0, w, spot="창") for w in ["단창", "이중창", "시스템창"]}
    assert s["단창"]["cond_rh"] < s["이중창"]["cond_rh"] < s["시스템창"]["cond_rh"]
    # 단창은 거의 못 피함(낮은 임계), 시스템창은 여유
    assert s["단창"]["cond_rh"] < 40
    assert s["시스템창"]["cond_rh"] > 70


def test_mold_before_condensation():
    """곰팡이 임계가 결로 임계보다 낮다(먼저 온다)."""
    r = assess_full(-1.0, "외벽_부실", spot="모서리")
    assert r["mold_rh"] < r["cond_rh"]


def test_reverse_mode_no_humidity():
    """습도 없이도 임계 나온다."""
    r = assess_full(-1.0, "단창", spot="창", rh_in=None)
    assert "condensation" not in r        # 현재판정 없음
    assert r["mold_rh"] > 0 and r["cond_rh"] > 0
    assert len(r["prescription"]) >= 2


def test_current_state_judgment():
    r = assess_full(-1.0, "외벽_부실", spot="모서리", rh_in=70.0)
    assert "condensation" in r and "mold_risk" in r


def test_render_has_frame():
    r = assess_full(-1.0, "단창", spot="창", rh_in=60.0, region="서울")
    txt = render(r)
    assert txt.startswith("━") and txt.endswith("━")
    assert "표면온도" in txt and "이렇게 막아요" in txt


if __name__ == "__main__":
    # 직접 실행: 샘플 출력 + 간단 검증
    import sys, io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"  ✓ {name}")
    print("\n── 샘플 출력 (단창, 서울, 습도 60%) ──")
    print(render(assess_full(-1.0, "단창", spot="창", rh_in=60.0, region="서울")))
    print("\n── 샘플 출력 (북향 외벽 모서리, 역산 모드) ──")
    print(render(assess_full(-1.0, "외벽_부실", spot="모서리", region="서울")))
