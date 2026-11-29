# Imagem do microsservico de Pedidos - ByteBurguer Cloud Platform
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ app/
# seguranca: o container nao roda como root
RUN useradd --create-home byte && chown -R byte /app
USER byte
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8080/health')"
CMD ["python", "-m", "app.main"]
