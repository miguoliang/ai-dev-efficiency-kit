FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY src ./src
COPY templates ./templates
COPY workflows ./workflows
COPY samples ./samples
COPY scripts ./scripts
COPY docs ./docs

RUN pip install --no-cache-dir .

EXPOSE 8080
ENV EFFICIENCY_KIT_LLM_PROVIDER=mock

CMD ["efficiency-kit", "serve", "--host", "0.0.0.0", "--port", "8080"]
