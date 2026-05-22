# FCCPD — Demo: Crash Failure, Healthcheck e Restart Policy

---

## O que você vai observar

Este projeto sobe **3 servidores idênticos** com configurações de tolerância a falhas diferentes. Você vai provocar crashes propositalmente e observar como o Docker reage em cada caso.

| Container | Porta | Restart Policy | Comportamento |
|---|---|---|---|
| `fccpd-estavel` | 5001 | `always` | Reinicia sempre que morrer |
| `fccpd-instavel` | 5002 | `on-failure:5` | Reinicia só em erro, no máximo 5x; depois crasha sozinho a cada 30s |
| `fccpd-sem-restart` | 5003 | `no` | Morre e fica morto — sem tolerância a falhas |

---

## Pré-requisitos

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) instalado e rodando
- Terminal (bash, zsh ou PowerShell)
- `curl` instalado (vem por padrão no Mac e Linux; no Windows use Git Bash)

Verifique:
```bash
docker --version        # precisa ser 20+
docker compose version  # precisa ser v2
curl --version
```

---

## Início rápido

```bash
# 1. Clone ou extraia o projeto
cd fault-tolerance-demo

# 2. Suba os containers (primeira vez faz o build da imagem)
docker compose up --build -d

# 3. Aguarde ~15s e verifique se estão rodando
docker compose ps
```

Você deve ver os 3 containers com status `Up` e `healthy`.

---

## Experimentos

### Experimento 1 — Operação normal (healthcheck funcionando)

Acesse os servidores e veja que estão saudáveis:

```bash
# Servidor estável
curl http://localhost:5001

# Healthcheck (endpoint que o Docker monitora)
curl http://localhost:5001/health

# Informações sobre os endpoints de crash disponíveis
curl http://localhost:5001/info
```

**O que observar:** todos retornam HTTP 200. O campo `uptime_segundos` cresce enquanto o servidor vive.

---

### Experimento 2 — Crash imediato + restart automático

```bash
# Em um terminal separado, monitore o status em tempo real
watch -n1 'docker compose ps'

# Em outro terminal, force o crash
curl http://localhost:5001/crash/agora
```

**O que observar:**
1. O container `fccpd-estavel` fica momentaneamente com status `Restarting`
2. Em ~3s ele volta com `Up` e `healthy`
3. O campo `uptime_segundos` volta a 0 — é uma nova instância do processo

**Conceito:** `restart: always` implementa **fault tolerance** para crash failures. O Docker detecta o exit code ≠ 0 e reinicia automaticamente.

---

### Experimento 3 — Healthcheck: detectando degradação antes do crash

```bash
# Terminal 1: monitore com intervalo de 1s
watch -n1 'docker compose ps'

# Terminal 2: agende um crash com "aviso prévio"
curl http://localhost:5001/crash/lento
```

**Linha do tempo que você vai ver:**
```
0s  → /health começa a retornar HTTP 503
~15s → container fica com status "unhealthy"
~20s → processo encerra (exit 1)
~22s → Docker reinicia o container
~30s → container volta a "healthy"
```

**Conceito:** o healthcheck permite que o Docker detecte **degradação antes do crash real**. Em produção, isso permite que um load balancer pare de enviar tráfego para um servidor doente antes que ele morra completamente.

---

### Experimento 4 — Comparação: com vs sem tolerância a falhas

```bash
# Mate os dois ao mesmo tempo
curl http://localhost:5001/crash/agora
curl http://localhost:5003/crash/agora

# Aguarde 15s e veja quem voltou
sleep 15
curl http://localhost:5001   # deve responder (uptime zerado)
curl http://localhost:5003   # deve recusar conexão — morreu para sempre
```

**Conceito:** `restart: "no"` representa um **single point of failure** — sem nenhuma camada de fault tolerance. Uma falha única derruba permanentemente o serviço.

---

### Experimento 5 — on-failure:5 e o limite de tentativas

O `servidor-instavel` crasha sozinho a cada 30 segundos. Observe o contador de restarts subir:

```bash
# Veja o número de restarts
watch -n2 "docker inspect fccpd-instavel --format 'Restarts: {{.RestartCount}}'"

# Veja os logs do crash sendo registrado
docker compose logs servidor-instavel --follow
```

Depois de 5 falhas, o Docker para de reiniciar e o container fica em estado `Restarting` indefinidamente.

**Conceito:** `on-failure:5` é um mecanismo de **proteção contra crash loops** — o sistema tenta se recuperar, mas não indefinidamente. Evita consumir recursos em um processo que claramente está com defeito permanente.

---

### Experimento 6 — OOM (Out Of Memory)

```bash
# Tente simular um estouro de memória
# (o container tem limite de 64MB definido no docker-compose.yml)
curl http://localhost:5001/crash/oom
```

**O que observar:** o processo é morto pelo kernel com exit code 137 (SIGKILL do OOM Killer). O Docker registra isso nos logs e reinicia.

```bash
docker compose logs fccpd-estavel --tail 5
```

---

## Comandos úteis para acompanhar a demo

```bash
# Status de todos os containers (atualiza a cada 1s)
watch -n1 'docker compose ps'

# Logs em tempo real de todos os containers
docker compose logs --follow

# Logs de um container específico
docker compose logs fccpd-estavel --follow

# Número de restarts de cada container
docker inspect fccpd-estavel --format '{{.RestartCount}} restarts'
docker inspect fccpd-instavel --format '{{.RestartCount}} restarts'
docker inspect fccpd-sem-restart --format '{{.RestartCount}} restarts'

# Uso de CPU e memória em tempo real
docker stats

# Inspecionar a restart policy configurada
docker inspect fccpd-estavel --format '{{.HostConfig.RestartPolicy}}'
```

---

## Como o healthcheck funciona por dentro

O `docker-compose.yml` configura:

```yaml
healthcheck:
  test: ["CMD", "python", "-c",
         "import urllib.request; urllib.request.urlopen('http://localhost:5000/health')"]
  interval: 5s      # checa a cada 5 segundos
  timeout: 3s       # aguarda no máximo 3s por resposta
  retries: 3        # 3 falhas consecutivas = unhealthy
  start_period: 10s # ignora falhas nos primeiros 10s (tempo de startup)
```

O endpoint `/health` da aplicação retorna:
- **HTTP 200** → container saudável
- **HTTP 503** → container degradado (unhealthy após `retries` falhas)

---

## Relação com os conceitos da aula

| Conceito da aula | Como aparece nesta demo |
|---|---|
| **Crash failure** | `curl .../crash/agora` — processo encerra com exit 1 |
| **Omission failure** | Healthcheck retorna 503 — servidor "ignora" a requisição de saúde |
| **Fault detection** | Healthcheck do Docker detecta falha em até `interval × retries` |
| **Fault tolerance** | `restart: always` mascara o crash para o cliente externo |
| **Redundância de tempo** | O Docker tenta reiniciar N vezes (retry automático) |
| **Fault forecasting** | `/crash/lento` — degradação detectável antes do crash total |
| **Single point of failure** | `restart: "no"` — sem tolerância, uma falha é permanente |

---

## Limpeza

```bash
# Para e remove containers, redes e volumes criados
docker compose down

# Remove também as imagens buildadas (libera espaço)
docker compose down --rmi local
```

---

## Estrutura do projeto

```
fault-tolerance-demo/
├── docker-compose.yml     # Orquestra os 3 servidores com restart policies diferentes
├── demo.sh                # Script de demo interativa (para o professor)
├── README.md              # Este arquivo
└── app/
    ├── Dockerfile         # Imagem Python slim com o servidor Flask
    ├── requirements.txt   # Dependências (só Flask)
    └── app.py             # Servidor com endpoints de crash simulados
```
