FROM python:3.12-slim

RUN useradd -m -u 1000 user
WORKDIR /app

COPY --chown=user:user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=user:user app ./app
COPY --chown=user:user run.py ./run.py

RUN mkdir -p /app/instance/uploads && chown -R user:user /app

USER user

ENV PYTHONUNBUFFERED=1 \
    FAKE_LLM=0 \
    PORT=7860

EXPOSE 7860

CMD ["sh", "-c", "python3 run.py serve --host 0.0.0.0 --port ${PORT:-7860} --seed"]
