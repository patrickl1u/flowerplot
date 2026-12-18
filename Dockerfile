FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY flowerplot ./flowerplot
RUN python -m pip install --no-cache-dir -e '.[dev]'
COPY benchmarks ./benchmarks
COPY tests ./tests
COPY docs ./docs

CMD ["flowerplot", "--help"]
