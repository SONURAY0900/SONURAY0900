"""Render a rolling year of public GitHub activity. Requires an authenticated GitHub CLI."""
from collections import Counter
from html import escape
import json
import subprocess
from datetime import date, timedelta
from pathlib import Path


USER = "SONURAY0900"
OUTPUT = Path(__file__).resolve().parents[1] / "assets/portfolio/activity.svg"


def calendar():
    query = """
    query {
      user(login: "SONURAY0900") {
        contributionsCollection {
          contributionCalendar {
            weeks { contributionDays { date contributionCount } }
          }
        }
      }
    }
    """
    result = json.loads(subprocess.check_output(['gh','api','graphql','-f','query='+query]))
    weeks = result['data']['user']['contributionsCollection']['contributionCalendar']['weeks']
    days = sorted((date.fromisoformat(d['date']),d['contributionCount'])
                  for week in weeks for d in week['contributionDays'])[-365:]
    if len(days) != 365 or any((b[0] - a[0]).days != 1 for a,b in zip(days, days[1:])):
        raise ValueError("Incomplete calendar. Keeping the existing card.")
    return days


def streaks(values):
    run = best = 0
    for n in values:
        run = run + 1 if n else 0
        best = max(best, run)
    # An unfinished day does not break yesterday's streak.
    if not values[-1]:
        for n in reversed(values[:-1]):
            if not n:
                break
            run += 1
    return run, best



def repositories():
    query = """
    query($endCursor: String) {
      user(login: "SONURAY0900") {
        repositories(first: 50, after: $endCursor, privacy: PUBLIC, ownerAffiliations: OWNER) {
          pageInfo { hasNextPage endCursor }
          nodes {
            isFork stargazerCount
            languages(first: 100) { edges { size node { name } } }
          }
        }
      }
    }
    """
    pages = json.loads(subprocess.check_output([
        'gh', 'api', 'graphql', '--paginate', '--slurp', '-f', 'query='+query
    ]))
    return [repo for page in pages for repo in page['data']['user']['repositories']['nodes']]


def languages(repos):
    counts = Counter()
    for repo in repos:
        if not repo['isFork']:
            for edge in repo['languages']['edges']:
                counts[edge['node']['name']] += edge['size']
    total = sum(counts.values())
    if not total:
        raise ValueError("Missing language data")
    groups = counts.most_common(6)
    if len(counts) > 6:
        groups = groups[:5] + [('Other', total - sum(n for _, n in groups[:5]))]
    return [(name, size*100/total) for name, size in groups]


def render(days, repos):
    values = [v for _,v in days]
    current, best = streaks(values)
    stars = sum(repo['stargazerCount'] for repo in repos)
    stamp = days[-1][0].strftime('%d %b %Y')
    stats = [('Contributions',sum(values)),('Repos',len(repos)),('Stars',stars),('Streak',current),('Best streak',best)]
    shares = languages(repos)
    print(stamp, stats, shares)
    summary = ', '.join(f'{escape(name)} {pct:.1f}%' for name,pct in shares)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="310" viewBox="0 0 1100 310" font-family="Segoe UI,Arial,sans-serif">',
             f'<title>Public activity through {stamp}. {sum(values)} contributions, {len(repos)} public repositories, {stars} stars. Streaks in days: current {current}, best {best}. Most used languages: {summary}</title>',
             '<style>@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}@keyframes shine{0%,20%{opacity:0;transform:translateX(-12px)}40%{opacity:.4}75%,100%{opacity:0;transform:translateX(205px)}}@media(prefers-reduced-motion:no-preference){.bar{animation:grow 1.4s ease-out both}.shine{animation:shine 5s ease-in-out infinite}}</style>',
             '<rect x="1" y="1" width="1098" height="308" rx="22" fill="#19191d" stroke="#3b3631"/><path d="M643 22V288" stroke="#4a4239"/>']
    def text(x,y,s,size,color='#fff9ec',weight=500,anchor='start'):
        parts.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}" font-size="{size}">{escape(str(s))}</text>')
    for i,(label,value) in enumerate(stats):
        x = [26,185,283,370,498][i]
        text(x,38,label,20,'#dad2c7')
        text(x,80,str(value)+('d' if i>=3 else ''),34,'#ffbf57',700)
    start = days[0][0]-timedelta(days=(days[0][0].weekday()+1)%7)
    step = 594/(((days[-1][0]-start).days//7)+1)
    last_label = -80
    for day,value in days:
        week, row = divmod((day-start).days,7)
        x = round(26+week*step,2)
        if day.day==1 and x-last_label>44 and x<587:
            text(x,121,day.strftime('%b'),16,'#c7bfae')
            last_label=x
        color = ['#38363a','#72512a','#ac752f','#e8a342','#ffda80'][sum(value>=k for k in (1,3,6,10))]
        parts.append(f'<rect x="{x}" y="{135+row*15}" width="9" height="12" rx="2.5" fill="{color}"><title>{day} · {value}</title></rect>')
    text(26,279,f'Last 365 days  ·  Through {stamp}',19,'#cfc7bb')
    text(671,40,'Most used languages',26,'#fff9ec',700)
    for i,(name,pct) in enumerate(shares):
        y = 78 + i*33
        color = ['#ffbd51','#ffda85','#ee9953','#f5d4ac','#d6ac6e','#ac9b8a'][i]
        text(671,y,name,18 if len(name)<13 else 15)
        text(1072,y,f'{pct:.1f}%',18,color,600,'end')
        w = round(184*pct/100,2)
        parts.append(f'<g transform="translate(813 {y-13})"><rect width="184" height="11" rx="5" fill="#393635"/>'
                     f'<clipPath id="clip{i}"><rect width="{w}" height="11" rx="5"/></clipPath>'
                     f'<g class="bar" style="animation-delay:{i*.1:.1f}s"><rect width="{w}" height="11" rx="5" fill="{color}"/>'
                     f'<g clip-path="url(#clip{i})"><rect class="shine" opacity="0" width="14" height="11" fill="white"/></g></g></g>')
    text(671,279,'By code bytes · Public repos excluding forks',17,'#cfc7bb')
    parts.append('</svg>')
    OUTPUT.write_text(chr(10).join(parts)+chr(10),encoding='utf8')


if __name__ == '__main__':
    render(calendar(), repositories())
