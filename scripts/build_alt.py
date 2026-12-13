"""Alternate-history national teams: what if old borders had held?

python -I -X utf8 scripts/build_alt.py [club site's clubs.json]   (after build_nations.py, fetch_players.py and
    fetch_player_clubs.py; default ../soccer-cross-era-sim/clubs.json) -> alt.json

For each union below and each year, the pool is every player capped by one of the member teams, or born in a
member country, who was active that year (start and end years of the national-team spell on Wikidata; with no start
year, from age 21; with no end year, about six caps a year, at most to age 36; caps missing on Wikidata count as 8).
A player blends his national team and his club: a player at one of the club site's 324 clubs that season counts the
club's era Elo (Elo minus the five leagues' average, plus 1500) plus 250, which puts a top club level with a top
national team; a player elsewhere counts his national team's Elo, less a discount that grows from nothing before 1960
to 200 by 2000, as the best players came to be in the five leagues. Caps add up to 40 for a regular, or take up to 40
off a fringe player:
    rating = 0.3 * Elo(team, year) + 0.7 * club + 80 * sqrt(min(caps, 100) / 100) - 40
The XI is the best 4-3-3 by rating (1 keeper, 4 defenders, 3 midfielders, 3 forwards); the bench is the next
seven. The union's Elo is the strongest member's Elo plus how much better the union XI rates than that
member's own best XI:  Elo(union) = Elo(best member) + mean rating(union XI) - mean rating(best member XI).
"""
import json, math, re, sys
from collections import defaultdict

CLUBS = sys.argv[1] if len(sys.argv) > 1 else '../soccer-cross-era-sim/clubs.json'

N = json.load(open('nations.json', encoding='utf-8'))
names = N['names']
NI = {n: i for i, n in enumerate(names)}
elo = {}   # (ni, year) -> end-of-year Elo
for r in N['years']:
    elo[(r[0], r[1])] = r[8]
first = {int(k): v for k, v in N['first'].items()}


def E(ni, y):
    """Elo at the end of year y, or the latest earlier year; None before the team's first game"""
    for yy in range(y, y - 40, -1):
        if (ni, yy) in elo:
            return elo[(ni, yy)]
    return None


UK4 = ['England', 'Scotland', 'Wales', 'Northern Ireland']
UNIONS = [
    ('gb', 'Great Britain', 'One team for the United Kingdom, as at the Olympics.', UK4),
    ('ie', 'United Ireland', 'One team for the whole island, as before 1921, when the IFA picked from all 32 counties.', ['Republic of Ireland', 'Northern Ireland']),
    ('be', 'British Empire', 'The Empire at its 1921 height: the four home nations, the dominions, the Raj, the African, Caribbean and Pacific colonies and the Middle East mandates.',
     UK4 + ['Republic of Ireland', 'India', 'Pakistan', 'Bangladesh', 'Sri Lanka', 'Myanmar', 'Malaysia', 'Singapore', 'Brunei', 'Hong Kong', 'Maldives',
            'Australia', 'New Zealand', 'Canada', 'South Africa', 'Nigeria', 'Ghana', 'Sierra Leone', 'Gambia', 'Kenya', 'Uganda', 'Tanzania', 'Zanzibar',
            'Zambia', 'Zimbabwe', 'Malawi', 'Botswana', 'Lesotho', 'Eswatini', 'Sudan', 'South Sudan', 'Egypt', 'Cyprus', 'Malta', 'Gibraltar',
            'Jamaica', 'Trinidad and Tobago', 'Barbados', 'Bahamas', 'Guyana', 'Belize', 'Grenada', 'Saint Lucia', 'Saint Vincent and the Grenadines',
            'Saint Kitts and Nevis', 'Antigua and Barbuda', 'Dominica', 'Bermuda', 'Cayman Islands', 'British Virgin Islands', 'Turks and Caicos Islands',
            'Anguilla', 'Montserrat', 'Mauritius', 'Seychelles', 'Fiji', 'Solomon Islands', 'Tonga', 'Iraq', 'Jordan', 'Palestine', 'Israel', 'Kuwait',
            'Bahrain', 'Qatar', 'United Arab Emirates', 'Yemen DPR']),
    ('fr', 'French colonial empire', 'France with North Africa, French West and Equatorial Africa, Madagascar, Indochina, the Levant mandates and the overseas departments, as in about 1930.',
     ['France', 'Algeria', 'Morocco', 'Tunisia', 'Senegal', 'Mali', 'Mauritania', 'Guinea', 'Ivory Coast', 'Burkina Faso', 'Niger', 'Benin', 'Togo',
      'Cameroon', 'Chad', 'Central African Republic', 'Gabon', 'Congo', 'Madagascar', 'Comoros', 'Djibouti', 'Syria', 'Lebanon', 'Vietnam',
      'Vietnam Republic', 'Laos', 'Cambodia', 'Martinique', 'Guadeloupe', 'French Guiana', 'New Caledonia', 'Tahiti', 'Saint Martin']),
    ('pt', 'Portuguese Empire', 'The United Kingdom of Portugal, Brazil and the Algarves of 1815, with Angola, Mozambique, Cape Verde, Guinea-Bissau, São Tomé, Macau and Timor.',
     ['Portugal', 'Brazil', 'Angola', 'Mozambique', 'Cape Verde', 'Guinea-Bissau', 'São Tomé and Príncipe', 'Macau', 'Timor-Leste']),
    ('es', 'Spanish Empire', 'Spain and its American viceroyalties of about 1790, from Mexico to the River Plate, with the Philippines, Guam and Equatorial Guinea.',
     ['Spain', 'Mexico', 'Guatemala', 'Honduras', 'El Salvador', 'Nicaragua', 'Costa Rica', 'Panama', 'Cuba', 'Dominican Republic', 'Puerto Rico',
      'Colombia', 'Venezuela', 'Ecuador', 'Peru', 'Bolivia', 'Chile', 'Argentina', 'Uruguay', 'Paraguay', 'Philippines', 'Guam', 'Equatorial Guinea']),
    ('nl', 'Dutch Empire', 'The Netherlands with the East Indies, Suriname and the Antilles.',
     ['Netherlands', 'Indonesia', 'Suriname', 'Curaçao', 'Aruba', 'Bonaire', 'Sint Maarten']),
    ('ukn', 'United Kingdom of the Netherlands', 'The Low Countries as one kingdom, as from 1815 to 1830.', ['Netherlands', 'Belgium', 'Luxembourg']),
    ('bc', 'Belgium and the Congo', 'Belgium with the Belgian Congo and Ruanda-Urundi, as before 1960.', ['Belgium', 'DR Congo', 'Rwanda', 'Burundi']),
    ('su', 'Soviet Union', 'The fifteen republics as one team, as until 1991.',
     ['Russia', 'Ukraine', 'Belarus', 'Estonia', 'Latvia', 'Lithuania', 'Moldova', 'Georgia', 'Armenia', 'Azerbaijan', 'Kazakhstan', 'Uzbekistan',
      'Turkmenistan', 'Kyrgyzstan', 'Tajikistan']),
    ('yu', 'Yugoslavia', 'The six republics and Kosovo as one team, as until 1992.',
     ['Yugoslavia', 'Serbia', 'Croatia', 'Slovenia', 'Bosnia and Herzegovina', 'Montenegro', 'North Macedonia', 'Kosovo']),
    ('cs', 'Czechoslovakia', 'Czechs and Slovaks as one team, as until 1993.', ['Czechoslovakia', 'Czech Republic', 'Slovakia']),
    ('ah', 'Austria-Hungary', 'The Dual Monarchy of 1914, as far as today\'s borders allow: Austria, Hungary, the Czech lands, Slovakia, Croatia, Slovenia and Bosnia.',
     ['Austria', 'Hungary', 'Czechoslovakia', 'Czech Republic', 'Slovakia', 'Croatia', 'Slovenia', 'Bosnia and Herzegovina']),
    ('ot', 'Ottoman Empire', 'The empire at its 1683 height: Anatolia, the Balkans to Hungary, Egypt, the Maghreb coast, the Levant, Iraq and the Hejaz.',
     ['Turkey', 'Greece', 'Bulgaria', 'Romania', 'Serbia', 'Yugoslavia', 'Bosnia and Herzegovina', 'Montenegro', 'North Macedonia', 'Albania', 'Kosovo',
      'Hungary', 'Cyprus', 'Egypt', 'Libya', 'Tunisia', 'Algeria', 'Syria', 'Lebanon', 'Israel', 'Palestine', 'Jordan', 'Iraq', 'Saudi Arabia', 'Yemen']),
    ('de', 'Undivided Germany', 'West Germany, East Germany and the Saar as one team after 1945.', ['Germany', 'German DR', 'Saarland']),
    ('gc', 'Gran Colombia', 'Bolívar\'s republic of 1821 to 1831.', ['Colombia', 'Venezuela', 'Ecuador', 'Panama']),
    ('cf', 'Federal Republic of Central America', 'The federation of 1823 to 1841.', ['Guatemala', 'Honduras', 'El Salvador', 'Nicaragua', 'Costa Rica']),
    ('ku', 'Kalmar Union', 'The Nordic crowns under one king, as from 1397 to 1523, with Finland, Iceland and the Faroes.',
     ['Denmark', 'Norway', 'Sweden', 'Finland', 'Iceland', 'Faroe Islands']),
    ('ko', 'Korea', 'One Korea, as before 1945.', ['South Korea', 'North Korea']),
    ('cn', 'Greater China', 'China with Taiwan, Hong Kong and Macau.', ['China', 'Taiwan', 'Hong Kong', 'Macau']),
    ('raj', 'British Raj', 'India, Pakistan, Bangladesh and Burma as one, as before 1937.', ['India', 'Pakistan', 'Bangladesh', 'Myanmar']),
    ('uar', 'United Arab Republic', 'Egypt and Syria, as from 1958 to 1961.', ['Egypt', 'Syria']),
    ('fed', 'Rhodesia and Nyasaland', 'The Central African Federation of 1953 to 1963.', ['Zambia', 'Zimbabwe', 'Malawi']),
    ('eaf', 'East African Federation', 'The East African Community as the one state it plans to become.',
     ['Kenya', 'Uganda', 'Tanzania', 'Zanzibar', 'Rwanda', 'Burundi', 'South Sudan']),
]
for u in UNIONS:
    bad = [m for m in u[3] if m not in NI]
    assert not bad, (u[0], bad)

T = json.load(open('raw/players/teams.json', encoding='utf-8'))
team_ni = T['team']
by_country = defaultdict(set)
for q, c in T['country'].items():
    by_country[c].add(team_ni[q])
c_ni = {c: next(iter(s)) for c, s in by_country.items() if len(s) == 1}   # UK and other shared countries: no birth match

POSL = json.load(open('raw/players/positions.json', encoding='utf-8'))


def pclass(qs):
    """0 keeper, 1 defender, 2 midfielder, 3 forward; None if unknown. Half-backs count as midfielders, centre-halves as defenders"""
    cls = []
    for q in qs:
        l = POSL.get(q, '').lower()
        if re.search(r'goalkeeper$|^goalkeeper|goaltender|portero', l):
            cls.append(0)
        elif re.search(r'half-back|halfback|wing half|midfield|playmaker', l):
            cls.append(2)
        elif re.search(r'back|defen|sweeper|libero|stopper|centre-?half|center-?half', l):
            cls.append(1)
        elif re.search(r'forward|striker|wing|attack|offense', l):
            cls.append(3)
    if 0 in cls:
        return 0
    return cls[0] if cls else None


rows = json.load(open('raw/players/players.json', encoding='utf-8'))
NOTHUMAN = set(json.load(open('raw/players/nothuman.json', encoding='utf-8')))
# club strength by season: era Elo of each club season (season = the year it starts)
CL = json.load(open(CLUBS, encoding='utf-8'))
cid = [t['id'] for t in CL['teams']]
cera = {(cid[r[0]], r[1]): r[12] - CL['era'][str(r[1])] + 1500 for r in CL['seasons']}
clubspell = defaultdict(list)
for q, c, s0, s1 in json.load(open('raw/players/clubspells.json', encoding='utf-8')):
    if s0.isdigit():
        a = int(s0)
        b = int(s1) if s1.isdigit() else a + 3
        clubspell[q].append((c, a, b))


def club_level(q, y):
    """best club era Elo + 250 for player q in calendar year y (the seasons starting in y-1 and y), or None"""
    best = None
    for c, a, b in clubspell.get(q, ()):
        for ss in (y - 1, y):
            if a <= ss + 1 and ss <= b and (c, ss) in cera:   # the season runs from ss into ss + 1
                v = cera[(c, ss)] + 250
                if best is None or v > best:
                    best = v
    return best
pl = defaultdict(list)   # player -> spells (ni, caps, goals, y0, y1, est)
info = {}                # player -> (name, pos, birth ni)
for q, nm, team, caps, goals, s, e, dob, poss, bc in rows:
    if team not in team_ni or not nm or re.fullmatch(r'Q\d+', nm) or q in NOTHUMAN:
        continue
    ni = team_ni[team]
    s, e, dob = (int(x) if x and x.lstrip('-').isdigit() else None for x in (s, e, dob))
    try:
        caps = int(float(caps)) if caps is not None else None
    except ValueError:
        caps = None
    if s is None and dob:
        s = dob + 21
    if s is None:
        continue
    est = caps is None
    if e is None:   # no end year: about six caps a year, at most to age 36; a player with no caps on record, two years
        e = s + (max(2, caps // 6) if caps else 2)
        if dob:
            e = min(e, dob + 36)
        e = min(e, 2026)
    if est:
        caps = 8
    try:
        goals = int(float(goals)) if goals else 0
    except ValueError:   # 'unknown value' comes as a blank node
        goals = 0
    pl[q].append((ni, caps, goals, s, e, est))
    if q not in info:
        info[q] = (nm, pclass([x for x in poss.split(',') if x]), c_ni.get(bc, -1))

print('players', len(pl))
# a player picked for one country's B or Olympic side keeps the senior team only once: merge duplicates
names_out, nidx = [], {}


def rating(ni, caps, y, q):
    e = E(ni, y)
    if e is None:
        return None
    c = club_level(q, y)
    if c is None:   # outside the five leagues: no discount before 1960, rising to 200 by 2000, when the best had moved there
        c = e - max(0, min(200, (y - 1960) * 5))
    return 0.3 * e + 0.7 * c + 80 * math.sqrt(min(caps, 100) / 100) - 40


ACTIVE = defaultdict(list)   # year -> (player, spell) active that year, players with a known position only
for q, sp in pl.items():
    if info[q][1] is None:
        continue
    for x in sp:
        for yy in range(max(1872, x[3]), min(2026, x[4]) + 1):
            ACTIVE[yy].append((q, x))


def pool(y, members, birth=True):
    out = {}
    byq = defaultdict(list)
    for q, x in ACTIVE[y]:
        if x[0] in members or (birth and info[q][2] in members):
            byq[q].append(x)
    for q, sp in byq.items():
        nm, pc, bn = info[q]
        best = None
        for ni, caps, g, s, e, est in sp:
            if True:
                r = rating(ni, caps, y, q)
                if r is not None and (best is None or r > best[0]):
                    best = (r, ni, caps, g)
        if best:
            out[q] = (best[0], best[1], best[2], best[3], pc, bn)
    return out


NEED = [1, 4, 3, 3]


def pick(P):
    """best 4-3-3 and the next seven; short positions filled by the nearest outfield line"""
    srt = sorted(P.items(), key=lambda kv: -kv[1][0])
    xi, used = [], set()
    for c in range(4):
        got = [kv for kv in srt if kv[1][4] == c and kv[0] not in used][:NEED[c]]
        for kv in got:
            used.add(kv[0])
        xi += [(kv, c) for kv in got]
        if len(got) < NEED[c] and c > 0:
            for kv in [kv for kv in srt if kv[1][4] > 0 and kv[0] not in used][:NEED[c] - len(got)]:
                used.add(kv[0])
                xi.append((kv, c))
    if len(xi) < 11 or not any(c == 0 for _, c in xi):
        return None
    bench = [kv for kv in srt if kv[0] not in used]
    gk2 = [kv for kv in bench if kv[1][4] == 0][:1]
    bench = gk2 + [kv for kv in bench if kv[1][4] > 0][:6]
    return xi, bench


def nid(q):
    if q not in nidx:
        nidx[q] = len(names_out)
        names_out.append(info[q][0])
    return nidx[q]


# pools per (year, nation) for the members' own best XIs
own_cache = {}


def own_mean(ni, y):
    k = (ni, y)
    if k not in own_cache:
        p = pick(pool(y, {ni}, birth=False))
        own_cache[k] = sum(kv[1][0] for kv, _ in p[0]) / 11 if p else None
    return own_cache[k]


out = {'unions': [], 'names': names_out, 'y': {}}
for k, nm, blurb, mem in UNIONS:
    members = {NI[m] for m in mem}
    out['unions'].append({'k': k, 'name': nm, 'blurb': blurb, 'members': sorted(members)})
    ys = {}
    for y in range(1900, 2027):
        active = [ni for ni in members if E(ni, y) is not None and first.get(ni, 9999) <= y]
        if not active:
            continue
        P = pool(y, members)
        p = pick(P)
        if not p:
            continue
        xi, bench = p
        RU = sum(kv[1][0] for kv, _ in xi) / 11
        # the strongest member with a full XI of its own that year
        cands = sorted(active, key=lambda ni: -E(ni, y))
        base = None
        for ni in cands:
            m = own_mean(ni, y)
            if m is not None:
                base = (ni, m)
                break
        if base is None:
            continue
        eu = E(base[0], y) + max(0, RU - base[1])
        row = lambda kv, c: [nid(kv[0]), kv[1][1], c, kv[1][2], kv[1][3], kv[1][5]]
        ys[y] = [round(eu), base[0], round(E(base[0], y)), [row(kv, c) for kv, c in xi], [row(kv, kv[1][4]) for kv in bench],
                 sorted({kv[1][1] for kv, _ in xi})]
    out['y'][k] = ys
    print(k, len(ys), 'years', (min(ys), max(ys)) if ys else '', 'e.g. 2018', ys.get(2018, [None])[0])

json.dump(out, open('alt.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
