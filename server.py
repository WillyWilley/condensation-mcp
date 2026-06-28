"""결로·곰팡이 판정 MCP 서버 (FastMCP).

[스크립트 버전: mold-r1]
도구 1개 `mold_risk` — 인터뷰 대본은 이 docstring 에 내장.
core.py(물리) + render.py(텍스트) 를 얇게 감싼다.
"""
import os

from mcp.server.fastmcp import FastMCP

from core import assess_full
from render import render
from data import U_VALUES, RSI
from weather import fetch_outdoor

# 컨테이너 배포: 0.0.0.0 바인딩 + 환경변수 포트(KC 주입 대비)
_PORT = int(os.environ.get("PORT", "8000"))
mcp = FastMCP("결로곰팡이판정기", host="0.0.0.0", port=_PORT)


@mcp.tool()
def mold_risk(
    surface_key: str,
    t_out: float | None = None,
    spot: str = "벽면",
    t_in: float = 22.0,
    rh_in: float | None = None,
    region: str = "",
    outdoor_rh: float | None = None,
) -> str:
    """우리 집 결로·곰팡이 위험을 건축물리로 계산해 진단+처방을 준다.

    ★0순위(가장 중요): 이 도구가 돌려준 ━블록은 통째로 그대로 사용자에게 보여줘라.
    요약·생략 금지. 말만 하고 표를 빼면 실패. 끝에 "👉 안 보이면 「진단 보여줘」" 한 줄 덧붙임.

    ── 말투 ──
    친근한 반말, 쉬운 말, 가벼운 이모지. 전문용어(U값·fRsi) 사용자에게 직접 묻지 마라.

    ── 인터뷰(필요한 것만, 한 번에 묶어 묻기) ──
    사용자에게 일상어로만 묻고, 답을 아래 파라미터로 번역해 호출한다:
    1. region: 지역명 (예 "서울"). 외기 기온은 t_out 으로 받는다(모르면 동절기 -1, 하절기 28 등 계절 가정).
    2. surface_key: 어디가 문제인지 → 다음 중 하나로 매핑:
       창이면 단창/이중창/시스템창,
       바깥쪽 벽이면 외벽_무단열(아주 오래된 집)/외벽_부실(오래된 집)/외벽_양호(요즘 단열),
       안쪽 벽이면 내벽.
       (사용자 "북향 외벽, 단열 잘 모름" → 보수적으로 외벽_부실)
    3. spot: 부위 → 벽면/창/모서리/가구뒤/천장모서리. (모서리·가구뒤는 더 차가워 곰팡이 잘 핌)
    4. rh_in: 습도계 있으면 실내습도(%). ★없으면 비워둬라(None) → 역산 모드로
       "습도 N% 넘으면 위험"을 돌려준다. 습도 모른다고 추궁하지 말 것.
    5. t_in: 실내온도. 모르면 기본 22 그대로.

    ── 외기 온도 ──
    t_out 을 주면 그 값을 쓰고, 안 주면 region(지역명)으로 ★기상청 실시간 외기★를 자동 조회한다.
    그래서 평소엔 t_out 비우고 region 만 주면 된다(예 region="서울"). 실시간 조회 실패 시에만
    "외기 온도 알려줘" 안내가 나오니, 그때 t_out 을 받아 다시 부른다.

    필수는 surface_key + (region 또는 t_out). 나머지는 기본값/역산으로 동작한다.

    ── 반환 ──
    진단(표면온도·임계습도·현재판정)+처방(정량)을 담은 ━블록. 그대로 표시.
    """
    weather_note = ""
    if t_out is None:
        w = fetch_outdoor(region)
        if w is None:
            return (f"⚠️ '{region or '그 지역'}' 실시간 날씨를 못 가져왔어. "
                    "지금 바깥 기온을 알려주면(예: 영하 1도) 바로 계산해줄게!")
        t_out = w["t_out"]
        if outdoor_rh is None:
            outdoor_rh = w["rh_out"]
        weather_note = f"기상청 {w['fcst']} 실황"

    d = assess_full(
        t_out=t_out, surface_key=surface_key, spot=spot,
        t_in=t_in, rh_in=rh_in, outdoor_rh=outdoor_rh, region=region,
    )
    d["weather_note"] = weather_note
    return render(d)


@mcp.tool()
def list_surfaces() -> str:
    """지원하는 표면(창/벽) 종류와 부위 목록 — 매핑 참고용(내부)."""
    return ("표면: " + ", ".join(U_VALUES.keys())
            + "\n부위: " + ", ".join(RSI.keys()))


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
