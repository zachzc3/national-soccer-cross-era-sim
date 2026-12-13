"""Flags and badges for every national team, from Wikimedia Commons.

python -I scripts/fetch_marks.py     (needs nations.json) -> flags/<slug>.png, badges/<slug>.png, marks.json

Flags: "Flag of <name>.svg" (or a hand-picked file in FLAG) for every team, and for the Soviet Union, the name Russia
went by before 1992. Badges: the free image Wikipedia picks for each team's English article (page_image_free, which is only set when
the infobox crest is freely licensed: most federation crests are non-free and are left out, and those teams show
their flag), kept when its file name says it is a crest, badge, logo or emblem.

python -I scripts/fetch_marks.py badges    redoes only the badges marks.json records each file and its licence for the README.
Commons and Wikipedia API calls ask for at most 25 titles at a time.
"""
import io, json, os, sys, time, unicodedata, re, urllib.parse, urllib.request
from PIL import Image

UA = 'cross-era-sim-builder/1.0 (static site data build)'
COMMONS = 'https://commons.wikimedia.org/w/api.php?'
ENWP = 'https://en.wikipedia.org/w/api.php?'
NA = json.load(open('nations.json', encoding='utf-8'))
NAMES = NA['names'] + ['Soviet Union']
FLAG = {'China': "People's Republic of China", 'Congo': 'the Republic of the Congo', 'DR Congo': 'the Democratic Republic of the Congo',
        'Czechoslovakia': 'the Czech Republic', 'German DR': 'East Germany', 'Yugoslavia': ['SFR Yugoslavia', 'Yugoslavia (1946-1992)'],
        'Ivory Coast': "Côte d'Ivoire", 'Taiwan': 'Chinese Taipei for Olympic games', 'Tahiti': 'French Polynesia',
        'Vietnam Republic': 'South Vietnam', 'Yemen DPR': 'South Yemen', 'Saarland': ['Saar', 'Saar (1947–1956)'],
        'Northern Ireland': ['Northern Ireland (1953–1972)'], 'Timor-Leste': 'East Timor', 'Gambia': 'The Gambia',
        'Republic of Ireland': 'Ireland', 'Soviet Union': 'the Soviet Union', 'Saint Martin': ['Saint-Martin (fictional)', 'France'],
        'Guadeloupe': ['Guadeloupe (local)', 'France'], 'Martinique': ['Martinique', 'France'], 'French Guiana': 'French Guiana',
        'Bonaire': 'Bonaire', 'Zanzibar': 'Zanzibar', 'Macau': 'Macau', 'Hong Kong': 'Hong Kong'}
ARTICLE = {'United States': "United States men's national soccer team", 'Canada': "Canada men's national soccer team",
           'Australia': "Australia men's national soccer team", 'New Zealand': "New Zealand men's national football team",
           'Soviet Union': 'Soviet Union national football team', 'German DR': 'East Germany national football team',
           'Taiwan': 'Chinese Taipei national football team', 'Vietnam Republic': 'South Vietnam national football team',
           'Yemen DPR': 'South Yemen national football team', 'Saarland': 'Saarland national football team'}


def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def api(base, **p):
    url = base + urllib.parse.urlencode(dict(p, format='json', formatversion=2))
    for k in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60))
        except Exception as e:
            print('retry', k + 1, e, file=sys.stderr)
            time.sleep(5 * (k + 1))
    return {}


def chunks(xs, n=25):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def imageinfo(titles, **size):
    """Commons file info for these File: titles (after redirects), keyed by the title asked for"""
    out = {}
    for part in chunks(titles):
        r = api(COMMONS, action='query', titles='|'.join(part), redirects=1, prop='imageinfo',
                iiprop='url|extmetadata', iiextmetadatafilter='LicenseShortName|Artist', **size).get('query', {})
        back = {}
        for m in r.get('normalized', []) + r.get('redirects', []):
            back[m['to']] = back.get(m['from'], m['from'])
        for pg in r.get('pages', []):
            if pg.get('missing') or not pg.get('imageinfo'):
                continue
            ii = pg['imageinfo'][0]
            md = ii.get('extmetadata', {})
            rec = {'file': pg['title'][5:], 'thumb': ii.get('thumburl'), 'lic': md.get('LicenseShortName', {}).get('value', ''),
                   'by': re.sub('<[^>]+>', '', md.get('Artist', {}).get('value', ''))[:80]}
            t = pg['title']
            while t in back and back[t] != t:
                t = back[t]
            out[t] = rec
            out[pg['title']] = rec
        time.sleep(1)
    return out


def save(url, path, box):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    for k in range(4):
        try:
            data = urllib.request.urlopen(req, timeout=60).read()
            break
        except Exception as e:
            print('retry', k + 1, url, e, file=sys.stderr)
            time.sleep(5 * (k + 1))
    else:
        return False
    im = Image.open(io.BytesIO(data)).convert('RGBA')
    im.thumbnail(box)
    im.save(path, optimize=True)
    return True


os.makedirs('flags', exist_ok=True)
os.makedirs('badges', exist_ok=True)
ONLY_BADGES = sys.argv[1:] == ['badges']
marks = json.load(open('marks.json', encoding='utf-8')) if ONLY_BADGES else {'flags': {}, 'badges': {}}
marks['badges'] = {}

# ---- flags
cand = {}
for n in NAMES:
    fx = FLAG.get(n, [])
    fx = [fx] if isinstance(fx, str) else fx
    cand[n] = [f'File:Flag of {x}.svg' for x in fx + [n, 'the ' + n]]
info = {} if ONLY_BADGES else imageinfo(sorted({t for v in cand.values() for t in v}), iiurlwidth=96)
for n in ([] if ONLY_BADGES else NAMES):
    hit = next((info[t] for t in cand[n] if t in info), None)
    if not hit:
        print('no flag', n)
        continue
    if save(hit['thumb'], f'flags/{slug(n)}.png', (64, 64)):
        marks['flags'][slug(n)] = {k: hit[k] for k in ('file', 'lic', 'by')}
    time.sleep(0.5)
print('flags', len(marks['flags']), 'of', len(NAMES))

# ---- badges: the team article's infobox image, if it is a Commons (free) file and not just the flag
art = {n: ARTICLE.get(n, f'{n} national football team') for n in NAMES}
page_img = {}
for part in chunks(list(art.values())):
    r = api(ENWP, action='query', titles='|'.join(part), redirects=1, prop='pageprops', ppprop='page_image_free').get('query', {})
    back = {}
    for m in r.get('normalized', []) + r.get('redirects', []):
        back[m['to']] = back.get(m['from'], m['from'])
    for pg in r.get('pages', []):
        img = pg.get('pageprops', {}).get('page_image_free')
        if img:
            t = pg['title']
            while t in back and back[t] != t:
                t = back[t]
            page_img[t] = img
    time.sleep(1)
want = {n: 'File:' + page_img[a].replace('_', ' ') for n, a in art.items() if a in page_img}
want = {n: f for n, f in want.items() if re.search(r'crest|badge|logo|emblem|escudo|shield|insignia', f, re.I) and not re.match(r'File:Flag', f, re.I)}
print('free badge candidates', len(want), sorted(want.values())[:200])
info = imageinfo(sorted(set(want.values())), iiurlheight=96)
for n, f in want.items():
    hit = info.get(f)
    if not hit:
        continue   # not on Commons: a non-free crest, left out
    if save(hit['thumb'], f'badges/{slug(n)}.png', (64, 64)):
        marks['badges'][slug(n)] = {k: hit[k] for k in ('file', 'lic', 'by')}
    time.sleep(0.5)
print('badges', len(marks['badges']), 'of', len(NAMES), '| articles with a free image', len(page_img))
json.dump(marks, open('marks.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
