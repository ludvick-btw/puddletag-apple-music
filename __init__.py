"""Apple Music (iTunes Search API) as a puddletag tag source.

Searches albums by artist and album, retrieves their tracks and the cover.
Apple scales the cover itself: its address ends with the size, e.g.
500x500bb.jpg. A size larger than the original gives the original."""

import json
import re
import time
import urllib.parse

from puddlestuff.audioinfo import get_mime, strlength
from puddlestuff.constants import CHECKBOX, COMBO, SPINBOX
from puddlestuff.tagsources import RetrievalError, fetch, parse_searchstring, write_log
from PyQt6.QtCore import QCoreApplication

SEARCH_URL = 'https://itunes.apple.com/search?'
LOOKUP_URL = 'https://itunes.apple.com/lookup?'
FRONT_COVER = 3

# The plugin's own texts in Polish. puddletag shows them when it runs in
# Polish itself (its "Shortcuts" is then "Skróty").
PL = {
    'Apple Music is busy, trying again in %s seconds.': 'Apple Music jest zajęte, ponowna próba za %s s.',
    "Apple Music's reply couldn't be read.": 'Nie udało się odczytać odpowiedzi Apple Music.',
    '<p>Searches Apple Music by artist and album.</p>'
    '<p>Type <b>artist;album</b>, or any words, to search by hand.</p>':
    '<p>Wyszukuje w Apple Music według wykonawcy i albumu.</p>'
    '<p>Aby szukać ręcznie, wpisz <b>wykonawca;album</b> albo dowolne słowa.</p>',
    'Retrieve cover': 'Pobieraj okładkę',
    'Cover size in pixels (10000 = the largest Apple has)': 'Rozmiar okładki w pikselach (10000 = największa, jaką ma Apple)',
    'Store country': 'Kraj sklepu',
    'Cover format (PNG is about 3 times larger)': 'Format okładki (PNG jest około 3 razy większy)',
    'Searching Apple Music for %s': 'Wyszukiwanie w Apple Music: %s',
    'Album or artist required.': 'Potrzebny jest album albo wykonawca.',
    'Retrieving cover: %s': 'Pobieranie okładki: %s',
    'Error retrieving cover: %s': 'Błąd pobierania okładki: %s',
}


def polish():
    return QCoreApplication.translate('Settings', 'Shortcuts') == 'Skróty'


def tr(text):
    return PL.get(text, text) if polish() else text


# Apple's store countries: code, English name, Polish name.
COUNTRIES = [
    ('us', 'United States', 'Stany Zjednoczone'),
    ('pl', 'Poland', 'Polska'),
    ('gb', 'United Kingdom', 'Wielka Brytania'),
    ('de', 'Germany', 'Niemcy'),
    ('fr', 'France', 'Francja'),
    ('it', 'Italy', 'Włochy'),
    ('es', 'Spain', 'Hiszpania'),
    ('pt', 'Portugal', 'Portugalia'),
    ('nl', 'Netherlands', 'Holandia'),
    ('be', 'Belgium', 'Belgia'),
    ('lu', 'Luxembourg', 'Luksemburg'),
    ('at', 'Austria', 'Austria'),
    ('ch', 'Switzerland', 'Szwajcaria'),
    ('ie', 'Ireland', 'Irlandia'),
    ('dk', 'Denmark', 'Dania'),
    ('se', 'Sweden', 'Szwecja'),
    ('no', 'Norway', 'Norwegia'),
    ('fi', 'Finland', 'Finlandia'),
    ('is', 'Iceland', 'Islandia'),
    ('ee', 'Estonia', 'Estonia'),
    ('lv', 'Latvia', 'Łotwa'),
    ('lt', 'Lithuania', 'Litwa'),
    ('cz', 'Czechia', 'Czechy'),
    ('sk', 'Slovakia', 'Słowacja'),
    ('hu', 'Hungary', 'Węgry'),
    ('si', 'Slovenia', 'Słowenia'),
    ('hr', 'Croatia', 'Chorwacja'),
    ('ro', 'Romania', 'Rumunia'),
    ('bg', 'Bulgaria', 'Bułgaria'),
    ('gr', 'Greece', 'Grecja'),
    ('cy', 'Cyprus', 'Cypr'),
    ('mt', 'Malta', 'Malta'),
    ('ua', 'Ukraine', 'Ukraina'),
    ('md', 'Moldova', 'Mołdawia'),
    ('tr', 'Turkey', 'Turcja'),
    ('il', 'Israel', 'Izrael'),
    ('ae', 'United Arab Emirates', 'Zjednoczone Emiraty Arabskie'),
    ('sa', 'Saudi Arabia', 'Arabia Saudyjska'),
    ('eg', 'Egypt', 'Egipt'),
    ('za', 'South Africa', 'Republika Południowej Afryki'),
    ('ng', 'Nigeria', 'Nigeria'),
    ('ca', 'Canada', 'Kanada'),
    ('mx', 'Mexico', 'Meksyk'),
    ('br', 'Brazil', 'Brazylia'),
    ('ar', 'Argentina', 'Argentyna'),
    ('cl', 'Chile', 'Chile'),
    ('co', 'Colombia', 'Kolumbia'),
    ('pe', 'Peru', 'Peru'),
    ('jp', 'Japan', 'Japonia'),
    ('kr', 'South Korea', 'Korea Południowa'),
    ('cn', 'China', 'Chiny'),
    ('hk', 'Hong Kong', 'Hongkong'),
    ('tw', 'Taiwan', 'Tajwan'),
    ('sg', 'Singapore', 'Singapur'),
    ('my', 'Malaysia', 'Malezja'),
    ('th', 'Thailand', 'Tajlandia'),
    ('id', 'Indonesia', 'Indonezja'),
    ('ph', 'Philippines', 'Filipiny'),
    ('vn', 'Vietnam', 'Wietnam'),
    ('in', 'India', 'Indie'),
    ('au', 'Australia', 'Australia'),
    ('nz', 'New Zealand', 'Nowa Zelandia'),
]
CODES = [c[0] for c in COUNTRIES]


def country_labels():
    pl = polish()
    return [f'{code} – {pln if pl else en}' for code, en, pln in COUNTRIES]


def _fetch(url):
    """Apple answers 403 when it gets too many requests (about 20 a
    minute): wait and ask again, twice at most."""
    for attempt in range(3):
        try:
            return fetch(url, gap=3)
        except RetrievalError as e:
            if getattr(e, 'code', None) != 403 or attempt == 2:
                raise
            write_log(tr('Apple Music is busy, trying again in %s seconds.'), 10)
            time.sleep(10)


def _get(url, params):
    data = _fetch(url + urllib.parse.urlencode(params))
    try:
        return json.loads(data.decode('utf-8'))['results']
    except (ValueError, KeyError):
        raise RetrievalError(tr("Apple Music's reply couldn't be read.")) from None


FORMATS = ['jpg', 'png']


def cover_url(small_url, size, ext='jpg'):
    return re.sub(r'/\d+x\d+[^/]*\.(jpg|png|webp)$', f'/{size}x{size}bb.{ext}', small_url)


def album_info(item):
    info = {
        'album': item.get('collectionName', ''),
        'artist': item.get('artistName', ''),
        'albumartist': item.get('artistName', ''),
        'year': item.get('releaseDate', '')[:4],
        'genre': item.get('primaryGenreName', ''),
        'copyright': item.get('copyright', ''),
        'itunes_album_id': str(item['collectionId']),
        '#album_id': item['collectionId'],
        '#artwork': item.get('artworkUrl100', ''),
    }
    if item.get('collectionViewUrl'):
        info['#extrainfo'] = ('Apple Music', item['collectionViewUrl'])
    return {k: v for k, v in info.items() if v}


def track_info(item):
    track = {
        'title': item.get('trackName', ''),
        'artist': item.get('artistName', ''),
        'track': str(item.get('trackNumber', '')),
        'discnumber': str(item.get('discNumber', '')),
        '__length': strlength(item['trackTimeMillis'] // 1000) if item.get('trackTimeMillis') else '',
    }
    return {k: v for k, v in track.items() if v}


class AppleMusic:
    name = 'Apple Music'
    group_by = ['album', 'artist']

    def __init__(self):
        self.tooltip = tr(
            '<p>Searches Apple Music by artist and album.</p>'
            '<p>Type <b>artist;album</b>, or any words, to search by hand.</p>'
        )
        self.get_cover = True
        self.size = 500
        self.country = 'pl' if polish() else 'us'
        self.ext = 'jpg'
        self.preferences = [
            [tr('Retrieve cover'), CHECKBOX, True, 'Retrieve cover'],
            [tr('Cover size in pixels (10000 = the largest Apple has)'), SPINBOX, [100, 10000, 500], 'Cover size'],
            [tr('Store country'), COMBO, [country_labels(), CODES.index(self.country)], 'Store country'],
            [tr('Cover format (PNG is about 3 times larger)'), COMBO, [['JPEG', 'PNG'], 0], 'Cover format'],
        ]

    def applyPrefs(self, args):
        self.get_cover = bool(args[0])
        self.size = int(args[1])
        country = args[2]
        # Version 0.2 saved the country as typed text.
        if isinstance(country, str) and not country.isdigit():
            self.country = country.strip().lower() or 'us'
        else:
            self.country = CODES[int(country)] if 0 <= int(country) < len(CODES) else 'us'
        self.ext = FORMATS[int(args[3])] if len(args) > 3 else 'jpg'

    def _search(self, term):
        write_log(tr('Searching Apple Music for %s'), term)
        params = {'term': term, 'entity': 'album', 'country': self.country, 'limit': 25}
        return [(album_info(item), []) for item in _get(SEARCH_URL, params) if 'collectionId' in item]

    def keyword_search(self, text):
        try:
            pairs = parse_searchstring(text)
        except RetrievalError:
            pairs = None
        if pairs:
            return self._search(' '.join(pairs[0]))
        return self._search(text.strip())

    def search(self, album, artists):
        if hasattr(artists, 'keys'):
            artists = list(artists.keys())
        artist = artists[0] if len(artists) == 1 else ''
        term = f'{artist} {album}'.strip()
        if not term:
            raise RetrievalError(tr('Album or artist required.'))
        return self._search(term)

    def retrieve(self, info):
        params = {'id': info['#album_id'], 'entity': 'song', 'country': self.country}
        results = _get(LOOKUP_URL, params)
        tracks = [track_info(z) for z in results if z.get('wrapperType') == 'track']
        tracks.sort(key=lambda t: (int(t.get('discnumber', 1)), int(t.get('track', 0))))
        info = dict(info)
        if self.get_cover and info.get('#artwork'):
            url = cover_url(info['#artwork'], self.size, self.ext)
            write_log(tr('Retrieving cover: %s'), url)
            try:
                data = _fetch(url)
                info['__image'] = [{'data': data, 'mime': get_mime(data), 'imagetype': FRONT_COVER}]
            except RetrievalError as e:
                write_log(tr('Error retrieving cover: %s'), e)
        return info, tracks


tagsources = [AppleMusic]
