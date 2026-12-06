FROM python:3.12-slim
RUN useradd --create-home --uid 10001 invcheck
WORKDIR /app
COPY python /app/python
RUN pip install --no-cache-dir /app/python
USER invcheck
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
ENTRYPOINT ["invcheck", "serve", "--host", "0.0.0.0", "--port", "8000"]
