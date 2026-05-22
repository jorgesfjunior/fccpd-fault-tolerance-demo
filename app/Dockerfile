# ─────────────────────────────────────────────────────────────
# FCCPD — Demo Tolerância a Falhas
# Imagem leve (Python 3.12 slim) para o servidor de demonstração
# ─────────────────────────────────────────────────────────────
FROM python:3.12-slim

# Metadados
LABEL description="FCCPD – Demo de Crash Failure e Healthcheck"
LABEL course="Fundamentos da Computação Concorrente, Paralela e Distribuída"

WORKDIR /app

# Instala dependências primeiro (layer cache)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia o código da aplicação
COPY app.py .

# Porta da aplicação
EXPOSE 5000

# Variáveis de ambiente padrão (sobrescritas no docker-compose)
ENV INSTANCE_NAME="servidor"
ENV AUTO_CRASH_AFTER="0"
ENV CRASH_TYPE="exit"

# Ponto de entrada
CMD ["python", "app.py"]
