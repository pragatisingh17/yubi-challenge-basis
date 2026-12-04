FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml requirements.lock ./
COPY src ./src
COPY data ./data

RUN pip install --no-cache-dir -r requirements.lock \
    && pip install --no-cache-dir --no-deps .

CMD ["python", "-m", "basis"]
