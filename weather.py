"""기상청 단기예보 → 실시간 외기(기온·습도).

k-skill-proxy 경유(키 불필요). stdlib만 사용(컨테이너 의존성 추가 없음).
실패해도 None 반환 → 서버가 graceful 폴백(외기 직접 입력 요청)하게 한다.
"""
import json
import urllib.request
import urllib.parse

PROXY = "https://k-skill-proxy.nomadamas.org/v1/korea-weather/forecast"

# 지역명 → (위도, 경도). 주요 시/도 + 광역. 별칭 일부 포함.
REGIONS = {
    "서울": (37.5665, 126.9780), "부산": (35.1796, 129.0756),
    "대구": (35.8714, 128.6014), "인천": (37.4563, 126.7052),
    "광주": (35.1595, 126.8526), "대전": (36.3504, 127.3845),
    "울산": (35.5384, 129.3114), "세종": (36.4800, 127.2890),
    "수원": (37.2636, 127.0286), "성남": (37.4200, 127.1267),
    "고양": (37.6584, 126.8320), "용인": (37.2411, 127.1776),
    "춘천": (37.8813, 127.7300), "강릉": (37.7519, 128.8761),
    "청주": (36.6424, 127.4890), "전주": (35.8242, 127.1480),
    "목포": (34.8118, 126.3922), "포항": (36.0190, 129.3435),
    "창원": (35.2280, 128.6811), "제주": (33.4996, 126.5312),
    "안동": (36.5684, 128.7294), "경주": (35.8562, 129.2247),
    "천안": (36.8151, 127.1139), "김해": (35.2342, 128.8895),
}


def resolve_region(region: str):
    """지역명 → (lat, lon). 부분일치 허용("서울특별시"→"서울")."""
    if not region:
        return None
    region = region.strip()
    if region in REGIONS:
        return REGIONS[region]
    for name, ll in REGIONS.items():
        if name in region or region.startswith(name):
            return ll
    return None


def fetch_outdoor(region: str = "", lat=None, lon=None, timeout: float = 4.0):
    """실시간 외기 반환 {t_out, rh_out, fcst} 또는 None(실패/모르는 지역)."""
    if lat is None or lon is None:
        ll = resolve_region(region)
        if ll is None:
            return None
        lat, lon = ll
    try:
        q = urllib.parse.urlencode({"lat": lat, "lon": lon})
        req = urllib.request.Request(
            f"{PROXY}?{q}",
            headers={"User-Agent": "condensation-mcp/1.0", "Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
        items = data["response"]["body"]["items"]["item"]
        # 가장 이른 예보시각의 TMP/REH 사용(=현재에 가장 가까움)
        d0, t0 = sorted({(it["fcstDate"], it["fcstTime"]) for it in items})[0]
        temp = reh = None
        for it in items:
            if it["fcstDate"] == d0 and it["fcstTime"] == t0:
                if it["category"] == "TMP":
                    temp = float(it["fcstValue"])
                elif it["category"] == "REH":
                    reh = float(it["fcstValue"])
        if temp is None:
            return None
        return {"t_out": temp, "rh_out": reh, "fcst": f"{d0[4:6]}/{d0[6:8]} {t0[:2]}시"}
    except Exception:
        return None
