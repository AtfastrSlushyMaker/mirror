FROM python:3.13-slim

RUN useradd --create-home --uid 1000 mirror && mkdir /data && chown mirror /data
WORKDIR /app
COPY LICENSE NOTICE *.py countries.json logos.json.gz ./
COPY analysis analysis
COPY sources sources
COPY web web

ENV MIRROR_DOCKER=1 MIRROR_DATA=/data MIRROR_LOCAL=/data/local PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN PYTHONDONTWRITEBYTECODE= python -m compileall -q .
USER mirror
VOLUME /data
EXPOSE 8738
CMD ["python", "cli.py", "serve"]
