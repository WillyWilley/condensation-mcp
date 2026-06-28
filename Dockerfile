# 결로·곰팡이 판정 MCP — Python 단일(의존성 mcp[cli]만)
FROM python:3.12-slim

WORKDIR /app

# 의존성 먼저(레이어 캐시)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 소스
COPY engine.py data.py core.py render.py weather.py server.py ./

# Streamable HTTP: /mcp, 0.0.0.0:$PORT (기본 8000)
ENV PORT=8000
EXPOSE 8000

CMD ["python", "server.py"]
