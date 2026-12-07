# cortelivre-studio

Canal **Missão no Alvo** (@MissaoNoAlvo): canal independente de cortes (YouTube Shorts + cortes longos) dos vídeos de Renan Santos, Arthur do Val, Kim Kataguiri,
Ana Hering, MBL e Partido Missão. Tudo automático e grátis: GitHub Actions + Gemini (free tier) + Kokoro. Sem API do Claude.

## Como funciona (`.github/workflows/cortes.yml`, 6 rodadas por dia)
1. **preparar** (nuvem): abre o estado privado (ramo `state`, criptografado).
2. **descobrir** (PC do Victor, executor próprio do GitHub com a etiqueta `cortes`): `cortes/fontes.py` lê o RSS dos canais
   de origem e baixa só o áudio dos vídeos novos. O YouTube recusa o yt-dlp nos servidores do GitHub e nega a legenda
   automática até no PC (testado em 2026-12-07), por isso download no PC e transcrição nossa.
3. **escolher** (nuvem): `cortes/transcrever.py` (faster-whisper, tempo por palavra) e `cortes/escolher.py` (Gemini marca os
   assuntos e escolhe momentos que começam e terminam junto com o assunto, com título, gancho, contexto e capa).
4. **baixar** (PC): `cortes/baixar.py` baixa só os trechos escolhidos.
5. **produzir** (nuvem): `cortes/revisar.py` confere fidelidade e linguagem; `cortes/editar.py` corta silêncios, alterna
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
