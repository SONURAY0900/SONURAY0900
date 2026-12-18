"""Render a rolling year of public GitHub activity. No authentication required."""
import json
import re
from datetime import date, timedelta
from pathlib import Path
from urllib.request import Request, urlopen

USER = "SONURAY0900"
OUTPUT = Path(__file__).resolve().parents[1] / "assets/portfolio/activity.svg"


def fetch(url):
    request = Request(url, headers={"User-Agent": "SonuRay-profile-activity"})
    with urlopen(request, timeout=35) as response:
        return response.read().decode()


def calendar(html):
    cells = re.findall(r'data-date="([0-9-]+)"[^>]*?id="(contribution-day-component-[0-9-]+)"', html)
    counts = dict(re.findall(r'for="(contribution-day-component-[0-9-]+)"[^>]*>\s*([0-9,]+|No) contributions? on', html))
    days = sorted((date.fromisoformat(day), int(counts[key].replace("No", "0").replace(",", ""))) for day, key in cells)[-365:]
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


def render(days, repos):
    values = [v for _,v in days]
    current, best = streaks(values)
    stars = sum(repo['stargazers_count'] for repo in repos)
    stamp = days[-1][0].strftime('%d %b %Y')
    stats = [('Contributions',sum(values)),('Public repos',len(repos)),('Stars',stars),('Current streak',current),('Best streak',best)]
    print(stamp, stats)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="368" viewBox="0 0 1100 368" font-family="Segoe UI,Arial,sans-serif">',
             f'<title>Public activity through {stamp}. {sum(values)} contributions. Current streak {current} days, best streak {best} days.</title>',
             '<style>@keyframes glow{50%{opacity:.4}}@media(prefers-reduced-motion:no-preference){.glow{animation:glow 3s infinite}}</style>',
             '<rect x="1" y="1" width="1098" height="366" rx="22" fill="#19191d" stroke="#3b3631"/>']
    def text(x,y,s,size,color='#fff9ec',weight=500):
        parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-weight="{weight}" font-size="{size}">{s}</text>')
    for i,(label,value) in enumerate(stats):
        x = [35,264,465,620,862][i]
        text(x,43,label,22,'#d5ccc1')
        text(x,98,value,48,'#ffbf57' if i!=4 else '#ffe4a4',700)
        if i>=3:
            text(x+30*len(str(value))+8,96,'day' if value==1 else 'days',22)
    start = days[0][0]-timedelta(days=(days[0][0].weekday()+1)%7)
    step = 1032/(((days[-1][0]-start).days//7)+1)
    last_label = -80
    for day,value in days:
        week, row = divmod((day-start).days,7)
        x = int(35+week*step)
        if day.day==1 and x-last_label>58 and x<1015:
            text(x,145,day.strftime('%b'),18,'#c7bfae')
            last_label=x
        color = ['#333237','#72512a','#ac752f','#e8a342','#ffda80'][sum(value>=k for k in (1,3,6,10))]
        parts.append(f'<rect x="{x}" y="{161+row*20}" width="16" height="16" rx="4" fill="{color}"><title>{day} · {value}</title></rect>')
    parts.append('<circle class="glow" cx="42" cy="333" r="6" fill="#ffbf57"/>')
    text(60,340,f'Last 365 days  ·  Through {stamp}',20,'#cfc7bb')
    text(706,340,'Less',18,'#cfc7bb')
    for i,c in enumerate(['#333237','#72512a','#ac752f','#e8a342','#ffda80']):
        parts.append(f'<rect x="{765+i*24}" y="325" width="16" height="16" rx="4" fill="{c}"/>')
    text(893,340,'More',18,'#cfc7bb')
    parts.append('</svg>')
    OUTPUT.write_text('\n'.join(parts)+'\n',encoding='utf8')


if __name__ == '__main__':
    days = calendar(fetch(f'https://github.com/users/{USER}/contributions'))
    repos = []
    for page in range(1,101):
        batch = json.loads(fetch(f'https://api.github.com/users/{USER}/repos?per_page=100&page={page}'))
        repos.extend(batch)
        if len(batch)<100:
            break
    render(days, repos)
