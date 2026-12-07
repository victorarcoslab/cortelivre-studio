# cortelivre-studio

Canal **Missão no Alvo** (@MissaoNoAlvo): canal independente de cortes (YouTube Shorts + cortes longos) dos vídeos de Renan Santos, Arthur do Val, Kim Kataguiri,
Ana Hering, MBL e Partido Missão. Tudo automático e grátis: GitHub Actions + Gemini (free tier) + Kokoro. Sem API do Claude.

## Como funciona (`.github/workflows/cortes.yml`, 6 rodadas por dia)
1. **preparar** (nuvem): abre o estado privado (ramo `state`, criptografado).
2. **coletar** (PC do Victor, executor próprio do GitHub com a etiqueta `cortes`): `cortes/fontes.py` lê o RSS dos canais
   de origem, pega a legenda automática de cada vídeo novo; `cortes/escolher.py` (Gemini) escolhe os melhores momentos
   com título, gancho, contexto e texto da capa; `cortes/baixar.py` baixa só os trechos escolhidos.
   O YouTube recusa o yt-dlp vindo dos servidores do GitHub (testado em 2026-12-07), por isso esta etapa roda no PC.
3. **produzir** (nuvem): `cortes/revisar.py` confere fidelidade e linguagem; `cortes/editar.py` corta silêncios, alterna
   zooms no rosto, põe legenda animada, faixa de contexto, crédito, abertura narrada (Kokoro pt-BR) e cartão final;
   `cortes/capa.py` faz a capa (print do vídeo + texto enorme); `cortes/publicar.py` agenda no YouTube.

## Ajustes
- `cortes/config.json`: canais de origem, quantos vídeos por dia (3 Shorts + 5 cortes longos), horários (Brasília), voz.
- `cortes/modo.json`: `ativo` (rodadas automáticas) e `publicar` (false = ensaio, não posta).
- Ensaio: mudar `cortes/rodar.json` num ramo `claude/...` roda tudo sem postar e deixa amostras no ramo `amostras`.

## Segredos e variáveis do repositório
- `GEMINI_API_KEY`: chave de um projeto Google só deste canal.
- `ENV_FILES`: base64 de um tar.gz com `cortes/.env` (STATE_KEY, YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET,
  YOUTUBE_REFRESH_TOKEN, YOUTUBE_EXPECTED_CHANNEL_ID).
- Variável `RUNNER_PC` = `["self-hosted","cortes"]`.

Regras e autorização dos cortes: [POLITICA_CORTES.md](POLITICA_CORTES.md).
