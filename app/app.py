"""
FCCPD – Tolerância a Falhas
Demo: Crash Failure + Healthcheck + Restart Policy

Este serviço simula um servidor web com falhas propositais.
Os alunos podem observar o Docker detectar a falha e reiniciar o container.
"""

import os
import time
import random
import threading
from datetime import datetime
from flask import Flask, jsonify

app = Flask(__name__)

# ── Estado global do servidor ──────────────────────────────────
start_time   = time.time()
request_count = 0
crash_scheduled = False   # flag: crash foi agendado?
crash_at_request = None   # em qual requisição o crash vai ocorrer

# Lê variáveis de ambiente (configuráveis no docker-compose)
INSTANCE_NAME    = os.getenv("INSTANCE_NAME", "servidor-1")
AUTO_CRASH_AFTER = int(os.getenv("AUTO_CRASH_AFTER", "0"))   # 0 = desabilitado
CRASH_TYPE       = os.getenv("CRASH_TYPE", "exit")           # exit | oom | hang


# ── Endpoints principais ───────────────────────────────────────

@app.route("/")
def index():
    """Página principal — mostra estado do servidor."""
    global request_count
    request_count += 1
    uptime = round(time.time() - start_time, 1)

    return jsonify({
        "instancia"    : INSTANCE_NAME,
        "status"       : "🟢 saudável",
        "requisicoes"  : request_count,
        "uptime_segundos": uptime,
        "hora"         : datetime.now().strftime("%H:%M:%S"),
        "mensagem"     : "Servidor respondendo normalmente."
    })


@app.route("/health")
def health():
    """
    Endpoint de healthcheck — usado pelo Docker para monitorar o container.

    Retorna 200 OK quando saudável.
    Retorna 503 quando o crash foi agendado (simula degradação antes do crash).
    """
    global crash_scheduled

    if crash_scheduled:
        # Docker vai detectar isso como unhealthy após N falhas consecutivas
        return jsonify({
            "status": "💀 unhealthy",
            "motivo": "crash iminente detectado"
        }), 503

    uptime = round(time.time() - start_time, 1)
    return jsonify({
        "status"          : "healthy",
        "instancia"       : INSTANCE_NAME,
        "uptime_segundos" : uptime
    }), 200


@app.route("/crash/agora")
def crash_now():
    """
    Força um crash imediato.
    Demonstra: o Docker detecta a saída e reinicia o container.
    """
    print(f"[{INSTANCE_NAME}] 💥 CRASH FORÇADO PELO ALUNO — encerrando processo...")
    # Dá 200ms para a resposta chegar antes de morrer
    threading.Timer(0.2, lambda: os._exit(1)).start()
    return jsonify({
        "mensagem": "💥 Crash forçado! O container vai morrer e o Docker vai reiniciá-lo.",
        "o_que_observar": "Rode: docker compose ps  (veja o container reiniciando)"
    })


@app.route("/crash/lento")
def crash_slow():
    """
    Agenda um crash para daqui a 5 segundos.
    Demonstra: healthcheck detecta degradação ANTES do crash real.

    Linha do tempo:
      0s → /health começa a retornar 503
      5s → processo encerra com exit(1)
    Docker detecta o healthcheck falhando e marca o container como 'unhealthy'
    antes mesmo do processo morrer.
    """
    global crash_scheduled
    crash_scheduled = True

    def do_crash():
        time.sleep(5)
        print(f"[{INSTANCE_NAME}] 💀 CRASH LENTO — healthcheck falhou 3x, agora encerrando...")
        os._exit(1)

    threading.Thread(target=do_crash, daemon=True).start()

    return jsonify({
        "mensagem"      : "⏳ Crash agendado para daqui 5 segundos.",
        "o_que_observar": [
            "1) Rode: watch -n1 'docker compose ps'",
            "2) Veja o status mudar para 'unhealthy' em ~3s",
            "3) Depois de ~5s o container reinicia sozinho"
        ]
    })


@app.route("/crash/oom")
def crash_oom():
    """
    Simula um Out-Of-Memory: aloca memória até o SO matar o processo (SIGKILL).
    Demonstra: falha arbitrária por recurso esgotado.

    ATENÇÃO: o container tem memory limit definido no docker-compose (64m).
    O kernel vai matar o processo via OOM Killer.
    """
    print(f"[{INSTANCE_NAME}] 🧠 Simulando OOM — alocando memória infinita...")
    data = []
    try:
        while True:
            data.append(" " * 10_000_000)  # aloca 10 MB por iteração
    except MemoryError:
        os._exit(137)  # 137 = 128 + SIGKILL


@app.route("/info")
def info():
    """Informações sobre os tipos de crash disponíveis."""
    return jsonify({
        "endpoints_de_crash": {
            "/crash/agora" : "Mata o processo imediatamente (exit code 1)",
            "/crash/lento" : "Healthcheck falha por 5s, depois o processo morre",
            "/crash/oom"   : "Aloca memória até o OOM Killer matar (exit 137)"
        },
        "como_ver_reinicializacoes": [
            "docker compose ps",
            "docker compose logs --follow",
            "docker stats"
        ],
        "restart_policy": "on-failure:5 — Docker reinicia automaticamente até 5x"
    })


# ── Auto-crash configurável via variável de ambiente ──────────
def auto_crash_thread():
    """Se AUTO_CRASH_AFTER > 0, o servidor se mata após N segundos."""
    if AUTO_CRASH_AFTER <= 0:
        return
    print(f"[{INSTANCE_NAME}] ⏰ Auto-crash configurado para {AUTO_CRASH_AFTER}s...")
    time.sleep(AUTO_CRASH_AFTER)
    print(f"[{INSTANCE_NAME}] 💥 AUTO-CRASH após {AUTO_CRASH_AFTER}s!")
    os._exit(1)


if __name__ == "__main__":
    print(f"\n{'='*55}")
    print(f"  FCCPD — Demo de Tolerância a Falhas")
    print(f"  Instância : {INSTANCE_NAME}")
    print(f"  Crash type: {CRASH_TYPE}")
    if AUTO_CRASH_AFTER > 0:
        print(f"  Auto-crash: {AUTO_CRASH_AFTER}s")
    print(f"{'='*55}\n")

    # Inicia thread de auto-crash (se configurado)
    t = threading.Thread(target=auto_crash_thread, daemon=True)
    t.start()

    app.run(host="0.0.0.0", port=5000, debug=False)
