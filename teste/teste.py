import subprocess, os, re, requests, json, time
os.makedirs("out", exist_ok=True)
def sh(cmd, t=300):
    print("\n$ " + cmd, flush=True)
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t)
        print((r.stdout + r.stderr)[-2500:], "\n[rc=%s]" % r.returncode, flush=True); return r
    except Exception as e:
        print("EXC", e, flush=True)
HANDLES = ["mblivre", "renansantosmbl", "arthurmoledoval", "mamaefalei", "kimkataguiri", "anahering", "CortesdoMBL", "MBLivreCortes", "missaopartido", "partidomissao", "guto.zacarias", "amandavettorazzo", "cristianobeiru", "PodcastdoMBL"]
ids = {}
for h in HANDLES:
    try:
        t = requests.get("https://www.youtube.com/@" + h, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "pt-BR"}, cookies={"CONSENT": "YES+1", "SOCS": "CAI"}, timeout=20)
        m = re.search(r'"externalId":"(UC[\w-]{22})"', t.text) or re.search(r'channel_id=(UC[\w-]{22})', t.text)
        nm = re.search(r'<title>(.*?)</title>', t.text)
        subs = re.search(r'"subscriberCountText":\{[^}]*?"simpleText":"([^"]+)"', t.text) or re.search(r'([\d,.]+\s*(?:mil|mi|K|M)?\s*(?:de )?(?:inscritos|subscribers))', t.text)
        print("HANDLE", h, t.status_code, m and m.group(1), nm and nm.group(1), subs and subs.group(1), flush=True)
        if m: ids[h] = m.group(1)
    except Exception as e: print("HANDLE", h, "ERR", e)
json.dump(ids, open("out/ids.json", "w"))
vid = None
for h, c in list(ids.items())[:4]:
    try:
        r = requests.get("https://www.youtube.com/feeds/videos.xml?channel_id=" + c, timeout=20)
        v = re.findall(r"<yt:videoId>(.*?)</yt:videoId>", r.text); ti = re.findall(r"<title>(.*?)</title>", r.text)
        print("RSS", h, r.status_code, len(v), ti[:4], flush=True)
        if v and not vid: vid = v[0]; open("out/rss_%s.xml" % h, "w").write(r.text)
    except Exception as e: print("RSS ERR", e)
r = sh('yt-dlp --flat-playlist --playlist-end 8 --print "%(id)s|%(title)s|%(duration)s" "https://www.youtube.com/@mblivre/videos"')
if r and r.stdout.strip():
    for l in r.stdout.strip().splitlines():
        p = l.split("|")
        if p[-1] not in ("NA", "None") and float(p[-1]) > 400: vid = p[0]; break
print("VID", vid, flush=True)
U = "https://www.youtube.com/watch?v=%s" % vid
sh('yt-dlp -F "%s"' % U)
ok = None
for name, extra in [("default", ""), ("tv", '--extractor-args "youtube:player_client=tv"'), ("android_vr", '--extractor-args "youtube:player_client=android_vr"'), ("web_safari", '--extractor-args "youtube:player_client=web_safari"'), ("mweb", '--extractor-args "youtube:player_client=mweb"'), ("ios", '--extractor-args "youtube:player_client=ios"'), ("web_embedded", '--extractor-args "youtube:player_client=web_embedded"')]:
    t0 = time.time()
    r = sh('yt-dlp %s -f "bv*[height<=720]+ba/b[height<=720]" --download-sections "*60-100" --force-keyframes-at-cuts -o "out/clip_%s.%%(ext)s" "%s"' % (extra, name, U), 420)
    print("CLIENT", name, "rc", r and r.returncode, "t=%.0fs" % (time.time() - t0), flush=True)
    if r and r.returncode == 0 and not ok: ok = name
print("OK_CLIENT", ok)
sh('ls -la out; for f in out/clip_*; do ffprobe -v error -show_entries format=duration:stream=codec_name,width,height -of csv=p=0 "$f"; done')
sh('yt-dlp --skip-download --write-auto-subs --sub-langs "pt.*" --sub-format json3 -o "out/subs" "%s"; ls -la out' % U)
# manter só 1 clipe pequeno no ramo
keep = True
for f in sorted(os.listdir("out")):
    if f.startswith("clip_"):
        if keep and os.path.getsize("out/" + f) < 40e6: keep = False
        else: os.remove("out/" + f)
# alternativas sem yt-dlp
for name, url in [("piped", "https://pipedapi.kavin.rocks/streams/%s" % vid), ("invidious", "https://inv.nadeko.net/api/v1/videos/%s" % vid), ("cobalt", "https://api.cobalt.tools/")]:
    try:
        r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"}); print("ALT", name, r.status_code, r.text[:200].replace("\n", " "), flush=True)
    except Exception as e: print("ALT", name, "ERR", e)
