"""Flags and badges for every national team, from Wikimedia Commons.

python -I scripts/fetch_marks.py     (needs nations.json) -> flags/<slug>.png, badges/<slug>.png, marks.json

Flags: "Flag of <name>.svg" (or a hand-picked file in FLAG) for every team, and for the Soviet Union, the name Russia
went by before 1992. Badges: the crest in each team's English Wikipedia infobox (page_image; usually a non-free file there: the
federations' trademarks, shown small for identification), else the article's free image when it is a logo.
Teams with no crest found show their flag. marks.json records each file and its licence.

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
    for k in range(6):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60))
            if 'error' in r:
                raise RuntimeError(r['error'].get('code'))
            return r
        except Exception as e:
            print('retry', k + 1, e, file=sys.stderr)
            time.sleep(10 * (k + 1))
    print('GAVE UP', url[:120], file=sys.stderr)
    return {}


def chunks(xs, n=25):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def imageinfo(titles, base=COMMONS, **size):
    """Commons file info for these File: titles (after redirects), keyed by the title asked for"""
    out = {}
    for part in chunks(titles):
        r = api(base, action='query', titles='|'.join(part), redirects=1, prop='imageinfo',
                iiprop='url|extmetadata', iiextmetadatafilter='LicenseShortName|Artist', **size).get('query', {})
        back = {}
        for m in r.get('normalized', []) + r.get('redirects', []):
            back[m['to']] = back.get(m['from'], m['from'])
        for pg in r.get('pages', []):
            if not pg.get('imageinfo'):   # a Commons file seen from Wikipedia is 'missing' locally but has imageinfo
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

# ---- badges: the crest in each team's English Wikipedia infobox (page_image, often a non-free file there; the
# federations' trademarks, shown small for identification), else the article's free image if it is a logo
LOGOISH = re.compile(r'crest|badge|logo|emblem|escudo|shield|insignia|federation|association|federa|verband|union', re.I)
# the team article's free image is the crest itself for these (the shirt emblem, for Turkey and Poland)
FREE_OK = {'Greece', 'Albania', 'Jamaica', 'North Korea', 'French Guiana', 'Kosovo', 'Turkey', 'Poland'}
# where the team article has no crest, the federation's article
FED = {'Hungary': 'Hungarian Football Federation', 'Switzerland': 'Swiss Football Association', 'Israel': 'Israel Football Association',
       'Vietnam': 'Vietnam Football Federation', 'Pakistan': 'Pakistan Football Federation', 'Niger': 'Nigerien Football Federation',
       'Belarus': 'Football Federation of Belarus', 'Andorra': 'Andorran Football Federation', 'Liechtenstein': 'Liechtenstein Football Association',
       'Eritrea': 'Eritrean National Football Federation', 'Zanzibar': 'Zanzibar Football Association'}
def variants(n):
    base = [ARTICLE[n]] if n in ARTICLE else [f'{n} national football team', f"{n} men's national football team", f'{n} national soccer team', f"{n} men's national soccer team"]
    return base + ([FED[n]] if n in FED else [])
props = {}   # title asked -> (page_image, page_image_free)
titles = sorted({t for n in NAMES for t in variants(n)})
for part in chunks(titles):
    r = api(ENWP, action='query', titles='|'.join(part), redirects=1, prop='pageprops', ppprop='page_image|page_image_free').get('query', {})
    back = {}
    for m in r.get('normalized', []) + r.get('redirects', []):
        back[m['to']] = back.get(m['from'], m['from'])
    for pg in r.get('pages', []):
        pp = pg.get('pageprops', {})
        if pp.get('page_image') or pp.get('page_image_free'):
            t = pg['title']
            asked = [k for k, v in back.items() if v and (k == t)]
            while t in back and back[t] != t:
                t = back[t]
            props[t] = (pp.get('page_image'), pp.get('page_image_free'))
            props[pg['title']] = props[t]
    time.sleep(1)
def pick(n):
    for t in variants(n):
        if t in props:
            img, free = props[t]
            if img and not re.match(r'(Flag|Roundel|Coat|Herb|Crown)', img, re.I) and (LOGOISH.search(img) or img.lower().endswith(('.svg', '.png'))):
                return 'File:' + img.replace('_', ' ')
            if free and (n in FREE_OK or LOGOISH.search(free) and not re.match(r'(Flag|Coat|Herb)', free, re.I)):
                return 'File:' + free.replace('_', ' ')
    return None
want = {n: pick(n) for n in NAMES}
print('no crest found:', [n for n, f in want.items() if not f])
want = {n: f for n, f in want.items() if f}
info = imageinfo(sorted(set(want.values())), base=ENWP, iiurlheight=96)
for n, f in want.items():
    hit = info.get(f)
    if not hit or not hit['thumb']:
        print('no file', n, f)
        continue
    if save(hit['thumb'], f'badges/{slug(n)}.png', (64, 64)):
        marks['badges'][slug(n)] = {k: hit[k] for k in ('file', 'lic', 'by')}
    time.sleep(0.5)
print('badges', len(marks['badges']), 'of', len(NAMES))
json.dump(marks, open('marks.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
