"""O Gemini lê a transcrição com tempos e escolhe os melhores momentos para Shorts e cortes longos,
já com título, gancho narrado, contexto e texto da capa. Nada pode ser inventado: tudo sai do que foi dito."""
from __future__ import annotations
import re
from comum import CFG, log
from llm import ask_json

SISTEMA = """Você é o editor-chefe de um canal brasileiro INDEPENDENTE de cortes de política chamado "{canal}".
O canal recorta vídeos longos de {fontes} (com a liberação deles para canais de cortes) e transforma em vídeos próprios:
gancho narrado, título, contexto, legenda e capa. Público: brasileiros que acompanham política no YouTube e TikTok.

REGRAS QUE NÃO PODEM SER QUEBRADAS
1. Fidelidade total. Título, gancho, contexto e capa só podem afirmar o que a pessoa REALMENTE disse no trecho.
   Nunca invente fato, número, acusação, crime, briga ou reação. Nunca ponha palavras na boca de ninguém.
2. Opinião é opinião: atribua ("Renan diz que...", "Para Arthur..."). Acusações contra terceiros nunca viram fato no
   título ou na capa; use a fala atribuída ou a pergunta que o trecho levanta.
3. Sem palavrão, xingamento, insulto a grupos, violência gráfica ou conteúdo sexual em título, capa e gancho
   (isso derruba os anúncios). Se o trecho depende disso, não escolha o trecho.
4. Não escolha trechos de pedido de voto, pedido de doação, propaganda de curso/produto, leitura de superchat,
   vinheta, ou em que a pessoa só lê notícia de outro veículo sem comentar.
5. Cada momento precisa se entender sozinho: começa no início de uma ideia e termina com a ideia fechada.
6. Use só tempos que existem na transcrição. inicio e fim em segundos.
7. Nada de assuntos repetidos entre os momentos do mesmo vídeo.

O QUE ENTREGAR (JSON)
{{"shorts": [MOMENTO...], "longos": [MOMENTO...]}}
- shorts: até {n_short} momentos de {smin} a {smax} segundos, os mais fortes (frase de impacto, virada, dado surpreendente).
- longos: até {n_longo} momento de {lmin} a {lmax} segundos (um bloco inteiro sobre um assunto só). Se o vídeo não tiver um
  bloco assim, devolva lista vazia.
MOMENTO = {{
 "inicio": 123.4, "fim": 178.9,
 "nota": 1-10 (força do momento para quem nunca viu o vídeo),
 "titulo": "título do YouTube, até 70 caracteres, específico, com o nome de quem fala; sem CAIXA ALTA inteira",
 "gancho": "1 ou 2 frases (até 30 palavras no Short, até 45 no longo) que o NOSSO narrador fala antes do corte, dando o contexto que falta e a pergunta que o trecho responde. Sem repetir a fala.",
 "contexto": "legenda fixa curta no topo do vídeo, até 6 palavras",
 "capa_linhas": [[{{"t": "PALAVRAS", "cor": "branco|amarelo|vermelho"}}, ...], ...]  (1 ou 2 linhas ENORMES, no máximo 5 palavras no total, 2 cores por linha no máximo; a palavra mais forte em amarelo ou vermelho),
 "capa_legenda": "frase curta de até 5 palavras dita no trecho, para o balão pequeno do topo (cópia fiel)",
 "capa_tempo": segundo do trecho em que quem fala está com a expressão mais forte,
 "descricao": "2 a 3 frases neutras resumindo o que é dito",
 "tags": ["8 a 12 tags"],
 "assunto": "assunto em 3 palavras"
}}"""


def transcricao(palavras: list[dict], bloco: float = 10.0) -> str:
    linhas, ini, buf = [], None, []
    for p in palavras:
        if ini is None:
            ini = p["t"]
        buf.append(p["w"])
        if p["t"] - ini >= bloco:
            linhas.append(f"[{ini:.0f}] " + " ".join(buf)); ini, buf = None, []
    if buf:
        linhas.append(f"[{ini:.0f}] " + " ".join(buf))
    return "\n".join(linhas)


def _ajusta(m: dict, palavras: list[dict], lim: dict, dur: float) -> dict | None:
    """Confere o momento e encosta início/fim em pausas da fala."""
    try:
        a, b = float(m["inicio"]), float(m["fim"])
    except (KeyError, TypeError, ValueError):
        return None
    ts = [p["t"] for p in palavras]
    if not ts or a < 0 or b > dur + 5 or b <= a:
        return None

    def pausa_perto(t, antes):
        # maior pausa entre palavras numa janela de 2,5 s em volta de t
        melhor, alvo = 0.0, t
        for i in range(1, len(ts)):
            if abs(ts[i] - t) <= 2.5 and ts[i] - ts[i - 1] > melhor:
                melhor, alvo = ts[i] - ts[i - 1], (ts[i] - 0.25 if antes else ts[i - 1] + 0.9)
        return alvo
    a, b = max(0.0, pausa_perto(a, True)), min(dur, pausa_perto(b, False))
    d = b - a
    if d < lim["min_s"] * 0.85 or d > lim["max_s"] * 1.1:
        return None
    linhas = m.get("capa_linhas") or []
    ok = []
    for l in linhas[:2]:
        segs = [{"t": str(s.get("t", "")).strip().upper(), "cor": s.get("cor", "branco")} for s in l if str(s.get("t", "")).strip()]
        if segs:
            ok.append(segs)
    if not ok or not str(m.get("titulo", "")).strip() or not str(m.get("gancho", "")).strip():
        return None
    try:
        ct = float(m.get("capa_tempo", a + d / 2))
    except (TypeError, ValueError):
        ct = a + d / 2
    return {"inicio": round(a, 2), "fim": round(b, 2), "nota": float(m.get("nota", 5) or 5), "titulo": str(m["titulo"]).strip()[:95],
            "gancho": str(m["gancho"]).strip(), "contexto": str(m.get("contexto", "")).strip()[:48], "capa_linhas": ok,
            "capa_legenda": str(m.get("capa_legenda", "")).strip()[:40], "capa_tempo": round(min(max(ct, a), b) - a, 2),
            "descricao": str(m.get("descricao", "")).strip(), "tags": [str(t)[:30] for t in (m.get("tags") or [])][:12],
            "assunto": str(m.get("assunto", "")).strip()}


def escolher(video: dict, assuntos_recentes: list[str]) -> list[dict]:
    """Devolve os momentos escolhidos (tipo short/longo) de um vídeo novo."""
    s, l = CFG["short"], CFG["longo"]
    sistema = SISTEMA.format(canal=CFG["canal"]["nome"], fontes=", ".join(f["nome"] for f in CFG["fontes"]),
                             n_short=CFG["por_video"]["short"] + 1, n_longo=CFG["por_video"]["longo"],
                             smin=s["min_s"] + 4, smax=s["max_s"] - 6, lmin=l["min_s"] + 20, lmax=l["max_s"] - 30)
    user = (f"VÍDEO: {video['titulo']}\nCANAL: {video['fonte']['nome']}\nDURAÇÃO: {video['duracao']} s\n"
            f"ASSUNTOS QUE O NOSSO CANAL JÁ POSTOU NOS ÚLTIMOS DIAS (não repetir): {'; '.join(assuntos_recentes[-40:]) or 'nenhum'}\n\n"
            "TRANSCRIÇÃO AUTOMÁTICA (o número entre colchetes é o segundo em que a linha começa; sem pontuação e com erros de nome):\n"
            + transcricao(video["palavras"]))
    d = ask_json(sistema, user, temperature=0.6)
    out = []
    for tipo, chave, lim in (("short", "shorts", s), ("longo", "longos", l)):
        bons = [x for x in (_ajusta(m, video["palavras"], lim, video["duracao"]) for m in (d.get(chave) or []) if isinstance(m, dict)) if x]
        bons.sort(key=lambda x: -x["nota"])
        usados = []
        for m in bons:
            if m["nota"] < CFG["nota_minima"] or any(m["inicio"] < u["fim"] and u["inicio"] < m["fim"] for u in usados):
                continue
            usados.append(m)
            if len(usados) >= CFG["por_video"][tipo]:
                break
        for i, m in enumerate(usados):
            pal = [{"t": round(p["t"] - m["inicio"], 2), "w": p["w"]} for p in video["palavras"] if m["inicio"] - 0.2 <= p["t"] <= m["fim"]]
            out.append({**m, "tipo": tipo, "clip": f"{video['id']}_{tipo[0]}{i + 1}", "video": video["id"], "video_titulo": video["titulo"],
                        "fonte": video["fonte"]["nome"], "fonte_arroba": video["fonte"].get("arroba", ""), "palavras": pal,
                        "publicado": video["publicado"], "status": "novo"})
    log(f"[escolher] {video['id']}: {sum(1 for o in out if o['tipo'] == 'short')} shorts, {sum(1 for o in out if o['tipo'] == 'longo')} longos")
    return out
