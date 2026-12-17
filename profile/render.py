"""Gera cartões SVG autônomos com a biblioteca padrão do Python."""
from collections import Counter
from datetime import date
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import math
import os
import textwrap
from urllib.request import Request, urlopen

root = Path(__file__).resolve().parent
config = json.loads((root / "config.json").read_text("utf8"))
icons = json.loads((root / "icons.json").read_text("utf8"))
portrait = (root / "portrait.txt").read_text().splitlines()
query = """query($login:String!){user(login:$login){followers{totalCount} contributionsCollection{totalCommitContributions totalPullRequestContributions totalIssueContributions contributionCalendar{weeks{contributionDays{date contributionCount}}}} repositories(first:100,privacy:PUBLIC,ownerAffiliations:OWNER,isFork:false){totalCount nodes{stargazerCount languages(first:30,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}}"""


def metrics():
    request = Request("https://api.github.com/graphql",
                      data=json.dumps(dict(query=query, variables={"login": config["login"]})).encode(),
                      headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
                               "Content-Type": "application/json", "User-Agent": "profile-cards"})
    with urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise RuntimeError("Consulta incompleta. Os cartões anteriores foram preservados.")
    return result["data"]["user"]


user = metrics()
repos = user["repositories"]
if len(repos["nodes"]) != repos["totalCount"]:
    raise RuntimeError("Paginar repositórios antes de recalcular.")
activity = user["contributionsCollection"]
weeks = activity["contributionCalendar"]["weeks"]
days = [day for week in weeks for day in week["contributionDays"]]
values = [day["contributionCount"] for day in days]
best = run = end = 0
for i, value in enumerate(values):
    run = run + 1 if value else 0
    if run > best:
        best, end = run, i
current = 0
for v in reversed(values if values[-1] else values[:-1]):
    if not v:
        break
    current += 1

sizes = Counter()
for repo in repos["nodes"]:
    for edge in repo["languages"]["edges"]:
        sizes[edge["node"]["name"]] += edge["size"]
languages = sizes.most_common(5)
rest = sum(sizes.values()) - sum(v for _, v in languages)
if rest:
    languages.append(("Outras", rest))
shares = [100 * v / sum(sizes.values()) for _, v in languages]
percent = [int(x) for x in shares]
for i in sorted(range(len(shares)), key=lambda i: shares[i] % 1, reverse=True)[:100-sum(percent)]:
    percent[i] += 1
stats = [activity["totalCommitContributions"], activity["totalPullRequestContributions"],
         activity["totalIssueContributions"], sum(r["stargazerCount"] for r in repos["nodes"]),
         repos["totalCount"]]

glyphs = dict(J="0702020212120c", O="0e11111111110e", H="1111111f111111",
              N="11191915131311", W="1111111515150a", E="1f10101e10101f",
              I="1f04040404041f", D="1e11111111111e", R="1e11111e141211")
out = root / "cards"
out.mkdir(exist_ok=True)


def text(x, y, value, size=23, color=None, weight=500, anchor="start"):
    parts.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color or fg}" font-size="{size}" font-weight="{weight}">{escape(str(value))}</text>')


def rect(x, y, w, h, color, radius=4, delay=None):
    anim = '' if delay is None else f' class="pop" style="animation-delay:{delay:.2f}s"'
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{color}"{anim}/>')


def start(w, h, title):
    parts.clear()
    parts.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="Consolas,DejaVu Sans Mono,monospace"><title>{escape(title)}</title>')
    parts.append("""<style>
    @media (prefers-reduced-motion:no-preference) {
      .pop {transform-box:fill-box;transform-origin:center;animation:build 12s infinite both}
      @keyframes build {0%,100%{opacity:.16;transform:scale(.62)} 5%,91%{opacity:1;transform:scale(1)}}
    }</style>""")
    rect(0, 0, w, h, line, 24)
    rect(1, 1, w-2, h-2, bg, 23)


def save(key):
    (out / f"{key}-{theme}.svg").write_text("\n".join(parts) + "\n</svg>\n", encoding="utf8", newline="\n")


def label(s):
    rect(32, 32, 14, 14, accent, 3)
    text(60, 48, s, 22, fg, 700)


parts = []
for theme in ["dark", "light"]:
    dark = theme == "dark"
    bg, line, fg, dim, accent, tile = (["#0d1117","#293541","#edf6ff","#a3b4c6","#57e69f","#151e28"] if dark else
                                       ["#ffffff","#cdd9e0","#112332","#456071","#087747","#eff5f6"])
    shades = (["#18242c","#cdffe0","#94f2bd","#5cdf99","#2cb67d","#177051","#08291e"] if dark else
              ["#edf3f4","#c8f8de","#9ce9c3","#62ce9e","#259f71","#116146","#053728"])
    start(1280, 420, config["name"])
    for y, row in enumerate(portrait):
        for x, val in enumerate(row):
            rect(31+x*9, 31+y*9, 8, 8, shades[int(val)], 2, (x+y)*.012)
    text(438, 76, "@" + config["login"], 26, accent, 700)
    name = config["name"].upper()
    for x in range(65):
        for y in range(11):
            col = x-1
            letter = name[col//6] if 0 <= col < len(name)*6 else " "
            lit = letter in glyphs and 2 <= y < 9 and col%6 < 5 and int(glyphs[letter][2*y-4:2*y-2],16) & (16 >> (col%6))
            fill = accent if lit else (line if (x*31+y*13+x*y)%7 < 2 else tile)
            rect(430+12*x, 107+y*12, 10, 10, fill, 2, x*.018+y*.009 if lit else None)
    text(438, 297, config["role"], 29, fg, 700)
    text(438, 350, config["location"], 24, dim)
    save("header")

    start(1280, 325, "Trajetória")
    label("git log --graph")
    rect(45, 98, 3, 174, line, 1)
    for i, (when, subject, message) in enumerate(config["log"]):
        y = 106+56*i
        rect(38, y-16, 17, 17, accent if i==0 else shades[4], 4, i*.18)
        text(81, y, sha256(message.encode()).hexdigest()[:7], 21, accent)
        text(202, y, message, 24)
        text(1234, y, when, 21, dim, 500, "end")
    save("log")

    start(1280, 510, "Tecnologias")
    label("Tecnologias")
    for i, (tool, icon) in enumerate(config["tools"]):
        x, y = 32+i%8*153, 78+i//8*141
        rect(x,y,143,130,tile,13)
        parts.append(f'<g class="pop" style="animation-delay:{i*.045:.2f}s">')
        if icon in icons:
            parts.append(f'<path fill="{accent}" transform="translate({x+47} {y+21}) scale(2)" d="{icons[icon]}"/>')
        else:
            text(x+71,y+60,icon,34,accent,800,"middle")
        text(x+71,y+105,tool,19,fg,600,"middle")
        parts.append("</g>")
    save("stack")

    start(630, 369, "Atividade e repositórios")
    label("Atividade no GitHub")
    for i, (key, val) in enumerate(zip(["Commits","PRs","Issues","Stars","Repos"],stats)):
        x=78+118*i
        n=round(12*math.log1p(val)/math.log1p(max(1,max(stats))))
        for j in range(12):
            rect(x-34,272-j*14,68,10,accent if j<n else tile,2,j*.07+i*.05)
        text(x,263-n*14,val,25,fg,700,"middle")
        text(x,323,key,19,dim,500,"middle")
    save("stats")

    start(630, 369, "Linguagens por volume de código")
    label("Linguagens por volume de código")
    colors = [accent,"#579af5","#bb88ef","#e99d40","#ef6579","#81929e"]
    k=0
    for i, ((lang,_), pct) in enumerate(zip(languages,percent)):
        for _ in range(pct):
            rect(32+k%10*25,83+k//10*25,21,21,colors[i],4,k*.011)
            k+=1
        rect(316,97+i*41,14,14,colors[i],3)
        text(343,111+i*41,lang,19)
        text(599,111+i*41,str(pct)+"%",19,dim,600,"end")
    save("languages")

    start(1280, 286, "Calendário de contribuições")
    label("Contribuições nos últimos 12 meses")
    idx=0
    for x,week in enumerate(weeks):
        for day in week["contributionDays"]:
            d=date.fromisoformat(day["date"])
            v=day["contributionCount"]
            shade = [tile,shades[6],shades[5],shades[4],accent][min(4,v)]
            if best and end-best < idx <= end:
                shade="#efac47"
            rect(32+x*16,93+(d.weekday()+1)%7*18,13,15,shade,3,x*.019)
            idx+=1
    text(32,253,days[0]["date"]+"   /   "+days[-1]["date"],19,dim)
    for i,(key,v) in enumerate([("Contribuições",sum(values)),("Sequência atual",current),("Recorde em dias",best)]):
        text(935,101+i*54,key,21,dim)
        text(1240,101+i*54,v,28,accent if i!=2 else "#d89128",700,"end")
    save("calendar")

    for i,(name,desc,lang,tags) in enumerate(config["projects"]):
        start(630,259,name)
        rect(32,34,19,19,accent,4,.12*i)
        text(68,53,name,30,fg,700)
        text(591,53,"↗",30,accent,600,"end")
        for j,row in enumerate(textwrap.wrap(desc,42)):
            text(32,106+j*31,row,22)
        text(32,222,lang,20,accent,700)
        text(597,222,tags,18,dim,500,"end")
        save("project"+str(i))
    for i,(name,_) in enumerate(config["links"]):
        start(300,77,name)
        rect(25,32,13,13,accent,3,i*.18)
        text(56,47,name,23,fg,700)
        text(269,47,"↗",23,accent,700,"end")
        save("link"+str(i))
    start(1280,98,"git push origin main")
    text(32,58,"$ git push origin main",23,fg,700)
    for i in range(32):
        rect(385+i*16,41,12,16,accent,2,i*.035)
    text(1248,58,"Everything up-to-date",23,dim,500,"end")
    save("footer")
