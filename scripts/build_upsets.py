"""Biggest international upsets (lowest pregame win chance for the winner).

python -I scripts/build_upsets.py     (needs nations.json) -> upsets.json
"""
import json, datetime, collections

NA = json.load(open('nations.json', encoding='utf-8'))
N0 = datetime.date(1872, 1, 1)


def chance(g):
    pw, pd = g[10] / 1000, g[11] / 1000
    if g[3] > g[4]:
        return pw
    if g[4] > g[3]:
        return 1 - pw - pd
    return None


def keep(rows, year, teams, per_team):
    """The 400 lowest chances overall, the 150 lowest since 1945, 1992 and 2010 (the page's start-year filter),
    and each team's own lowest, so the team filter has rows for every team."""
    rows.sort(key=lambda g: g[12])
    out = {id(g): g for g in rows[:400]}
    for y0 in (1945, 1992, 2010):
        for g in [g for g in rows if year(g) >= y0][:150]:
            out[id(g)] = g
    n = collections.Counter()
    for g in rows:
        for t in (g[1], g[2]):
            if t in teams and n[t] < per_team:
                n[t] += 1
                out[id(g)] = g
    return sorted(out.values(), key=lambda g: g[12])


nat = []
for g in NA['games']:
    p = chance(g)
    if p is not None and p < 0.15:
        nat.append(g[:12] + [round(p * 1000)])
rows = keep(nat, lambda g: (N0 + datetime.timedelta(days=g[0])).year, set(range(len(NA['names']))), 10)
json.dump(dict(n=rows), open('upsets.json', 'w', encoding='utf-8'), separators=(',', ':'))
print(len(nat), 'kept', len(rows))
