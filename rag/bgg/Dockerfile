# Construire depuis ce dossier : docker build -t bgg-fetch rag/bgg
FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "requests>=2.31"
COPY bgg_fetch.py .
# Lots, état SQLite et CSV dans un volume monté sur /data
WORKDIR /data
ENTRYPOINT ["python", "/app/bgg_fetch.py", "--data-dir", "/data/bgg_data"]
CMD ["fetch", "--csv", "/data/boardgames_ranks.csv"]
