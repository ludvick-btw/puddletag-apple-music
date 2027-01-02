"""Apple Music (iTunes Search API) as a puddletag tag source.

Searches albums by artist and album, retrieves their tracks and the cover.
Apple scales the cover itself: its address ends with the size, e.g.
500x500bb.jpg. A size larger than the original gives the original."""

import concurrent.futures
import difflib
import json
import re
import time
import urllib.parse

from puddlestuff import plugins
from puddlestuff.puddleobjects import PuddleConfig, gettaglist, language_locale, saved_language
from puddlestuff.audioinfo import get_mime, strlength
from puddlestuff.constants import CHECKBOX, COMBO, SPINBOX, TEXT
from puddlestuff.tagsources import RetrievalError, fetch, parse_searchstring, write_log
import os

from PyQt6.QtCore import QT_TRANSLATE_NOOP, QBuffer, QByteArray, QCoreApplication, QIODevice, QLocale, QObject, Qt, QTimer, QTranslator, pyqtSignal
from PyQt6.QtGui import QImage
from PyQt6.QtWidgets import QCheckBox, QMessageBox, QGridLayout, QLabel, QLineEdit, QListWidget, QPushButton, QVBoxLayout, QWidget

SEARCH_URL = 'https://itunes.apple.com/search?'
LOOKUP_URL = 'https://itunes.apple.com/lookup?'
FRONT_COVER = 3

# The plugin's texts are translated like puddletag's own: one .qm file per
# language in the translations folder (apple_music_pl.qm), made with Qt
# Linguist from the matching .ts file.
TRANSLATIONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'translations')
CONTEXT = 'Apple Music plugin'
_translators = []  # Must live as long as puddletag.


def _languages():
    """Our translations, by language name (pl, de, pt_BR)."""
    try:
        names = os.listdir(TRANSLATIONS)
    except OSError:
        return {}
    return {
        n[len('apple_music_') : -3]: os.path.join(TRANSLATIONS, n)
        for n in names
        if n.startswith('apple_music_') and n.endswith('.qm')
    }


def _chosen_language(langs):
    """The language puddletag runs in, as it chooses it: the one set in
    Preferences, else the system's."""
    lang = PuddleConfig().get('main', 'lang', 'auto')
    if lang == 'default':
        return None
    name = saved_language(lang, langs)
    if name is not None:
        return name
    for tag in QLocale.system().uiLanguages():
        wanted = language_locale(tag)
        if wanted is None:
            continue
        if wanted.language() == QLocale.Language.English:
            return None
        for name in sorted(langs):
            locale = language_locale(name)
            if locale is not None and locale.language() == wanted.language():
                return name
    return None


def _load_translation():
    langs = _languages()
    name = _chosen_language(langs)
    if name:
        translator = QTranslator()
        if translator.load(langs[name]):
            QCoreApplication.installTranslator(translator)
            _translators.append(translator)


_load_translation()


def translate(text):
    return QCoreApplication.translate(CONTEXT, text)


# Apple's store countries; the names are translated too.
COUNTRIES = [
    ('us', QT_TRANSLATE_NOOP('Apple Music plugin', 'United States')),
    ('pl', QT_TRANSLATE_NOOP('Apple Music plugin', 'Poland')),
    ('gb', QT_TRANSLATE_NOOP('Apple Music plugin', 'United Kingdom')),
    ('de', QT_TRANSLATE_NOOP('Apple Music plugin', 'Germany')),
    ('fr', QT_TRANSLATE_NOOP('Apple Music plugin', 'France')),
    ('it', QT_TRANSLATE_NOOP('Apple Music plugin', 'Italy')),
    ('es', QT_TRANSLATE_NOOP('Apple Music plugin', 'Spain')),
    ('pt', QT_TRANSLATE_NOOP('Apple Music plugin', 'Portugal')),
    ('nl', QT_TRANSLATE_NOOP('Apple Music plugin', 'Netherlands')),
    ('be', QT_TRANSLATE_NOOP('Apple Music plugin', 'Belgium')),
    ('lu', QT_TRANSLATE_NOOP('Apple Music plugin', 'Luxembourg')),
    ('at', QT_TRANSLATE_NOOP('Apple Music plugin', 'Austria')),
    ('ch', QT_TRANSLATE_NOOP('Apple Music plugin', 'Switzerland')),
    ('ie', QT_TRANSLATE_NOOP('Apple Music plugin', 'Ireland')),
    ('dk', QT_TRANSLATE_NOOP('Apple Music plugin', 'Denmark')),
    ('se', QT_TRANSLATE_NOOP('Apple Music plugin', 'Sweden')),
    ('no', QT_TRANSLATE_NOOP('Apple Music plugin', 'Norway')),
    ('fi', QT_TRANSLATE_NOOP('Apple Music plugin', 'Finland')),
    ('is', QT_TRANSLATE_NOOP('Apple Music plugin', 'Iceland')),
    ('ee', QT_TRANSLATE_NOOP('Apple Music plugin', 'Estonia')),
    ('lv', QT_TRANSLATE_NOOP('Apple Music plugin', 'Latvia')),
    ('lt', QT_TRANSLATE_NOOP('Apple Music plugin', 'Lithuania')),
    ('cz', QT_TRANSLATE_NOOP('Apple Music plugin', 'Czechia')),
    ('sk', QT_TRANSLATE_NOOP('Apple Music plugin', 'Slovakia')),
    ('hu', QT_TRANSLATE_NOOP('Apple Music plugin', 'Hungary')),
    ('si', QT_TRANSLATE_NOOP('Apple Music plugin', 'Slovenia')),
    ('hr', QT_TRANSLATE_NOOP('Apple Music plugin', 'Croatia')),
    ('ro', QT_TRANSLATE_NOOP('Apple Music plugin', 'Romania')),
    ('bg', QT_TRANSLATE_NOOP('Apple Music plugin', 'Bulgaria')),
    ('gr', QT_TRANSLATE_NOOP('Apple Music plugin', 'Greece')),
    ('cy', QT_TRANSLATE_NOOP('Apple Music plugin', 'Cyprus')),
    ('mt', QT_TRANSLATE_NOOP('Apple Music plugin', 'Malta')),
    ('ua', QT_TRANSLATE_NOOP('Apple Music plugin', 'Ukraine')),
    ('md', QT_TRANSLATE_NOOP('Apple Music plugin', 'Moldova')),
    ('tr', QT_TRANSLATE_NOOP('Apple Music plugin', 'Turkey')),
    ('il', QT_TRANSLATE_NOOP('Apple Music plugin', 'Israel')),
    ('ae', QT_TRANSLATE_NOOP('Apple Music plugin', 'United Arab Emirates')),
    ('sa', QT_TRANSLATE_NOOP('Apple Music plugin', 'Saudi Arabia')),
    ('eg', QT_TRANSLATE_NOOP('Apple Music plugin', 'Egypt')),
    ('za', QT_TRANSLATE_NOOP('Apple Music plugin', 'South Africa')),
    ('ng', QT_TRANSLATE_NOOP('Apple Music plugin', 'Nigeria')),
    ('ca', QT_TRANSLATE_NOOP('Apple Music plugin', 'Canada')),
    ('mx', QT_TRANSLATE_NOOP('Apple Music plugin', 'Mexico')),
    ('br', QT_TRANSLATE_NOOP('Apple Music plugin', 'Brazil')),
    ('ar', QT_TRANSLATE_NOOP('Apple Music plugin', 'Argentina')),
    ('cl', QT_TRANSLATE_NOOP('Apple Music plugin', 'Chile')),
    ('co', QT_TRANSLATE_NOOP('Apple Music plugin', 'Colombia')),
    ('pe', QT_TRANSLATE_NOOP('Apple Music plugin', 'Peru')),
    ('jp', QT_TRANSLATE_NOOP('Apple Music plugin', 'Japan')),
    ('kr', QT_TRANSLATE_NOOP('Apple Music plugin', 'South Korea')),
    ('cn', QT_TRANSLATE_NOOP('Apple Music plugin', 'China')),
    ('hk', QT_TRANSLATE_NOOP('Apple Music plugin', 'Hong Kong')),
    ('tw', QT_TRANSLATE_NOOP('Apple Music plugin', 'Taiwan')),
    ('sg', QT_TRANSLATE_NOOP('Apple Music plugin', 'Singapore')),
    ('my', QT_TRANSLATE_NOOP('Apple Music plugin', 'Malaysia')),
    ('th', QT_TRANSLATE_NOOP('Apple Music plugin', 'Thailand')),
    ('id', QT_TRANSLATE_NOOP('Apple Music plugin', 'Indonesia')),
    ('ph', QT_TRANSLATE_NOOP('Apple Music plugin', 'Philippines')),
    ('vn', QT_TRANSLATE_NOOP('Apple Music plugin', 'Vietnam')),
    ('in', QT_TRANSLATE_NOOP('Apple Music plugin', 'India')),
    ('au', QT_TRANSLATE_NOOP('Apple Music plugin', 'Australia')),
    ('nz', QT_TRANSLATE_NOOP('Apple Music plugin', 'New Zealand')),
]
CODES = [c[0] for c in COUNTRIES]


# The fields this source writes. Field names are shown as they are, untranslated,
# as everywhere in puddletag: these are the names to type in the Fields box.
FIELD_NAMES = [
    'title', 'artist', 'album', 'albumartist', 'year', 'genre', 'track', 'discnumber', 'copyright', 'itunes_album_id',
    'tracktotal', 'totaltracks',
]
COVER = '__image'


def all_fields():
    """The fields the settings list: those this source writes, then the rest of
    puddletag's own list, which includes the names the user added to it."""
    others = {f for f in gettaglist() if f and not f.startswith('__') and ',' not in f}
    return FIELD_NAMES + sorted(others.difference(FIELD_NAMES))


# Services whose fields are often written without an underscore,
# like accurateripcount or itunescomposersortorder.
KNOWN_PREFIXES = [
    'accuraterip', 'acoustid', 'bandcamp', 'beatport', 'discogs', 'deezer',
    'itunes', 'lastfm', 'musicbrainz', 'replaygain', 'spotify',
]


def group_of(field):
    """The group a field belongs to: a known service its name begins with,
    else the part of the name before the first underscore or space."""
    name = field.lower()
    for prefix in KNOWN_PREFIXES:
        if name.startswith(prefix) and name != prefix:
            return prefix
    match = re.match(r'([^_ ]+)[_ ].', name)
    return match.group(1) if match else None


def field_groups(fields):
    """Fields of the same group, like discogs_genre and discogs_label, at
    least three to a group. A field this source writes can be in a group
    too: hiding the group skips it, so that it isn't written out of sight."""
    groups = {}
    for field in fields:
        group = group_of(field)
        if group:
            groups.setdefault(group, []).append(field)
    return {name: members for name, members in sorted(groups.items()) if len(members) >= 3}


def hidden_groups():
    groups = PuddleConfig().get('apple_music', 'hidden_groups', [])
    if isinstance(groups, str):
        groups = [groups]
    return [g for g in groups if isinstance(g, str) and g]


def hidden_written_fields():
    """The fields this source writes that are in a hidden group, and so
    skipped even if the saved list of skipped fields doesn't name them."""
    hidden = set(hidden_groups())
    return [f for f in FIELD_NAMES if group_of(f) in hidden]


def set_hidden_groups(groups):
    PuddleConfig().set('apple_music', 'hidden_groups', sorted(groups))


def protect(fields, protected):
    """The Fields box's list, changed so that the protected fields aren't
    written. '~' first in the list means: all but these."""
    if fields and not fields[0].startswith('~'):
        left = [f for f in fields if f not in protected]
        if left:
            return left
        # None left, and an empty list would mean every field.
        fields = []
    others = [f.lstrip('~').strip() for f in fields]
    known = all_fields()
    skipped = [f for f in others if f and f not in known] + list(protected)
    return ['~' + skipped[0]] + skipped[1:] if skipped else []


def fields_to_write(fields, protected, cover_only):
    """The Fields box's list for the settings: the cover alone, or all but
    the protected fields."""
    if cover_only:
        return [COVER]
    return protect([] if fields == [COVER] else fields, protected)


def set_fields_in_window(protected, cover_only):
    """Puts the fields to write in the Tag Sources window's Fields box.
    puddletag leaves those fields out itself, after it has matched the
    tracks to the files, which needs the artist, title and track."""
    from puddlestuff.mainwin.tagsources import FieldsEdit

    window = plugins.status['dialogs'].get('Tag Sources')
    edit = window.findChild(FieldsEdit) if window is not None else None
    if edit is not None:
        edit.setTags(fields_to_write(edit.tags(), protected, cover_only))


SKIPPED = 'Skipped fields'  # The name the setting is saved under.


def field_list(text):
    """The fields in a comma-separated list, in all_fields' order. One that has
    left puddletag's list since stays."""
    names = [f.strip() for f in text.split(',') if f.strip()]
    known = all_fields()
    return [f for f in known if f in names] + [f for f in dict.fromkeys(names) if f not in known]


def old_ticks():
    """The fields ticked in versions 0.6 and 0.7, which had a tick for each:
    the setting's value until it's first saved."""
    from puddlestuff.mainwin.tagsources import TAGSOURCE_CONFIG

    config = PuddleConfig(TAGSOURCE_CONFIG)
    return [f for f in FIELD_NAMES if config.get(AppleMusic.name, f'Keep {f}', False)]


class FieldPicker(QWidget):
    """Two lists of fields: those to change and those to skip. A click moves
    a field to the other list, and so do the buttons between them. The skipped
    fields are kept in edit, the text box puddletag reads the setting from."""

    def __init__(self, edit, parent=None):
        super().__init__(parent)
        self._edit = edit
        skipped = field_list(edit.text())
        self._fields = list(dict.fromkeys(all_fields() + skipped))
        self._groups = field_groups(self._fields)
        self._hidden = set(hidden_groups()) & set(self._groups)
        self.changed, self.skipped = QListWidget(), QListWidget()
        ticks = QGridLayout()
        for number, (name, members) in enumerate(self._groups.items()):
            tick = QCheckBox(f'{name} ({len(members)})')
            tick.setToolTip(QCoreApplication.translate('Apple Music plugin', 'Show the fields whose names begin with %s') % name)
            tick.setChecked(name not in self._hidden)
            tick.toggled.connect(lambda on, name=name: self._show_group(name, on))
            ticks.addWidget(tick, number // 4, number % 4)
        buttons = QVBoxLayout()
        buttons.addStretch()
        for text, tip, slot in [
            ('>', QCoreApplication.translate('Apple Music plugin', 'Skip this field'), lambda: self._move_current(self.changed)),
            ('>>', QCoreApplication.translate('Apple Music plugin', 'Skip all fields'), lambda: self._show(self._skipped() | (set(self._fields) - self._hidden_fields()))),
            ('<', QCoreApplication.translate('Apple Music plugin', 'Change this field'), lambda: self._move_current(self.skipped)),
            ('<<', QCoreApplication.translate('Apple Music plugin', 'Change all fields'), lambda: self._show([])),
        ]:
            button = QPushButton(text)
            button.setToolTip(tip)
            button.setAutoDefault(False)
            button.setFixedWidth(button.fontMetrics().horizontalAdvance('>>') + 24)
            button.clicked.connect(slot)
            buttons.addWidget(button)
        buttons.addStretch()
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        if self._groups:
            layout.addWidget(QLabel(QCoreApplication.translate('Apple Music plugin', 'Show in the lists the fields of:')), 0, 0, 1, 3)
            layout.addLayout(ticks, 1, 0, 1, 3)
        layout.addWidget(QLabel(QCoreApplication.translate('Apple Music plugin', 'Changed fields')), 2, 0)
        layout.addWidget(QLabel(QCoreApplication.translate('Apple Music plugin', 'Skipped fields')), 2, 2)
        layout.addWidget(self.changed, 3, 0)
        layout.addLayout(buttons, 3, 1)
        layout.addWidget(self.skipped, 3, 2)
        for fields in (self.changed, self.skipped):
            fields.itemClicked.connect(self._move)
            # Room for the fields this source writes without scrolling.
            fields.setMinimumHeight((fields.fontMetrics().height() + 6) * 10)
            # Wide enough for the longest field name, so nothing is cut off.
            longest = max((fields.fontMetrics().horizontalAdvance(f) for f in self._fields), default=0)
            fields.setMinimumWidth(longest + fields.verticalScrollBar().sizeHint().width() + 24)
            fields.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # A field this source writes in a group hidden before is skipped.
        skipped = set(skipped) | set(hidden_written_fields())
        self._show(skipped)

    def _hidden_fields(self):
        return {f for name in self._hidden for f in self._groups[name]}

    def _show_group(self, name, shown):
        (self._hidden.discard if shown else self._hidden.add)(name)
        set_hidden_groups(self._hidden)
        # The fields of the group this source writes: skipped while hidden,
        # changed again when the group is shown.
        written = {f for f in self._groups[name] if f in FIELD_NAMES}
        skipped = self._skipped()
        self._show(skipped - written if shown else skipped | written)

    def _skipped(self):
        return {self.skipped.item(i).text() for i in range(self.skipped.count())}

    def _show(self, skipped):
        hidden = self._hidden_fields()
        for fields, names in (
            # A hidden field still shows while it is skipped, so no skip is out of sight.
            (self.changed, [f for f in self._fields if f not in skipped and f not in hidden]),
            (self.skipped, [f for f in self._fields if f in skipped]),
        ):
            scrolled = fields.verticalScrollBar().value()
            fields.clear()
            fields.addItems(names)
            fields.verticalScrollBar().setValue(scrolled)
        self._edit.setText(', '.join(f for f in self._fields if f in skipped))

    def _move(self, item):
        source, row, field = item.listWidget(), item.listWidget().row(item), item.text()
        target = self.skipped if source is self.changed else self.changed
        self._show(self._skipped() ^ {field})
        source.setCurrentRow(min(row, source.count() - 1))
        for item in target.findItems(field, Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchCaseSensitive):
            target.scrollToItem(item)

    def _move_current(self, fields):
        item = fields.currentItem() or fields.item(0)
        if item is not None:
            self._move(item)


def use_field_picker():
    """puddletag's settings window has only ticks, lists and text boxes:
    in this source's, the picker takes the place of the text box."""
    from puddlestuff.mainwin import tagsources

    if hasattr(tagsources.SimpleDialog, 'field_picker'):
        return

    class SettingsWindow(tagsources.SimpleDialog):
        field_picker = None

        def __init__(self, title, controls, parent=None):
            super().__init__(title, controls, parent)
            if title != AppleMusic.name or controls[-1][-1] != SKIPPED:
                return
            edit = self.findChildren(QLineEdit)[-1]
            for label in self.findChildren(QLabel):
                if label.buddy() is edit:
                    label.hide()
            edit.hide()
            # Above OK and Cancel, and the stretch under them.
            self.field_picker = FieldPicker(edit, self)
            self.layout().insertWidget(self.layout().count() - 2, self.field_picker)
            arrange_settings(self, [c[3] for c in controls])

    tagsources.SimpleDialog = SettingsWindow


def _row(layout, widget):
    """The index of the layout's item that holds the widget."""
    for i in range(layout.count()):
        item = layout.itemAt(i)
        if item.widget() is widget:
            return i
        inner = item.layout()
        if inner is not None and any(inner.itemAt(j).widget() is widget for j in range(inner.count())):
            return i
    return -1


def arrange_settings(window, names):
    """Headings over the cover's and the fields' settings, and settings that
    make no sense with the ticks as they are greyed out."""
    controls = dict(zip(names, window._controls))
    layout = window.layout()
    labels = {label.buddy(): label for label in window.findChildren(QLabel) if label.buddy() is not None}

    def heading(text, before):
        i = _row(layout, labels.get(before) or before)
        if i >= 0:
            label = QLabel(f'<b>{text}</b>')
            label.setContentsMargins(0, 8, 0, 0)
            layout.insertWidget(i, label)

    heading(QCoreApplication.translate('Apple Music plugin', 'Cover'), controls['Cover size'])
    heading(QCoreApplication.translate('Apple Music plugin', 'Fields'), window.field_picker)

    def enable(name, on):
        control = controls[name]
        control.setEnabled(on)
        if control in labels:
            labels[control].setEnabled(on)

    def update(*_):
        cover = controls['Retrieve cover'].isChecked()
        cover_only = controls['Cover only'].isChecked() and cover
        tags = not cover_only
        enable('Cover only', cover)
        for name in ('Cover size', 'Cover format', 'Cover place'):
            enable(name, cover)
        enable('Cover quality', cover)
        enable('Cover level', cover and controls['Cover quality'].isChecked())
        enable('Cover file', cover and controls['Cover place'].currentIndex() != 0)
        enable('Track total', tags)
        enable('Letter case', tags)
        enable('Rename folder', tags)
        enable('Folder pattern', tags and controls['Rename folder'].isChecked())
        window.field_picker.setEnabled(tags)

    for name in ('Retrieve cover', 'Cover only', 'Rename folder'):
        controls[name].toggled.connect(update)
    controls['Cover place'].currentIndexChanged.connect(update)
    controls['Cover format'].currentIndexChanged.connect(update)
    controls['Cover quality'].toggled.connect(update)
    update()


def country_labels():
    return [f'{code} – {translate(name)}' for code, name in COUNTRIES]


def _fetch(url, gap=3):
    """Apple answers 403 when it gets too many requests (about 20 a
    minute): wait and ask again, twice at most. The gap between requests
    is for the search; the cover server needs none."""
    for attempt in range(3):
        try:
            return fetch(url, gap=gap)
        except RetrievalError as e:
            if getattr(e, 'code', None) != 403 or attempt == 2:
                raise
            write_log(QCoreApplication.translate('Apple Music plugin', 'Apple Music is busy, trying again in %s seconds.'), 10)
            time.sleep(10)


def _get(url, params):
    data = _fetch(url + urllib.parse.urlencode(params))
    try:
        return json.loads(data.decode('utf-8'))['results']
    except (ValueError, KeyError):
        raise RetrievalError(QCoreApplication.translate('Apple Music plugin', "Apple Music's reply couldn't be read.")) from None


FORMATS = ['jpg', 'png']

# Letter case for the text fields, as in puddletag's Case conversion.
CASES = [
    QT_TRANSLATE_NOOP('Apple Music plugin', 'As Apple Music has it'),
    QT_TRANSLATE_NOOP('Apple Music plugin', 'Mixed Case'),
    QT_TRANSLATE_NOOP('Apple Music plugin', 'Sentence case'),
    QT_TRANSLATE_NOOP('Apple Music plugin', 'lower case'),
    QT_TRANSLATE_NOOP('Apple Music plugin', 'UPPER CASE'),
]
CASE_FIELDS = ['title', 'album', 'artist', 'albumartist']

# Where the cover goes.
COVER_LEVELS = [
    QT_TRANSLATE_NOOP('Apple Music plugin', 'Fast: quality 100 straight from Apple Music'),
    QT_TRANSLATE_NOOP('Apple Music plugin', 'Good: scaled down here, smoothly'),
    QT_TRANSLATE_NOOP('Apple Music plugin', 'Best: scaled down here by exact pixel averaging (slower)'),
]

COVER_PLACES = [
    QT_TRANSLATE_NOOP('Apple Music plugin', 'In the music files'),
    QT_TRANSLATE_NOOP('Apple Music plugin', 'As a file in the album folder'),
    QT_TRANSLATE_NOOP('Apple Music plugin', 'Both'),
]


def change_case(text, case):
    """Text in one of CASES, by its index. Mixed Case only raises the first
    letter of each word and leaves the others, so AC/DC stays AC/DC."""
    if case == 1:
        return re.sub(r'(^|[\s(\[{"/-])(\w)', lambda m: m.group(1) + m.group(2).upper(), text)
    if case == 2:
        start = re.search(r'\w', text)
        if start is None:
            return text
        i = start.start()
        return text[:i] + text[i].upper() + text[i + 1 :].lower()
    if case == 3:
        return text.lower()
    if case == 4:
        return text.upper()
    return text


def with_case(info, case):
    return {k: change_case(v, case) if k in CASE_FIELDS and isinstance(v, str) else v for k, v in info.items()}


def cover_url(small_url, size, ext='jpg', best=False):
    """best: JPEG quality 100 with full colour (-100 in the name); Apple's own
    is about quality 94 with colour kept for every second pixel."""
    quality = '-100' if best and ext == 'jpg' else ''
    return re.sub(r'/\d+x\d+[^/]*\.(jpg|png|webp)$', f'/{size}x{size}bb{quality}.{ext}', small_url)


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
        '#artist_id': item.get('artistId'),
        '#artwork': item.get('artworkUrl100', ''),
        '#tracks': item.get('trackCount', 0),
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
        # Tracks on this disc, written to both fields when the user asks for it.
        '#tracktotal': str(item.get('trackCount', '')),
        '__length': strlength(item['trackTimeMillis'] // 1000) if item.get('trackTimeMillis') else '',
    }
    return {k: v for k, v in track.items() if v}


def _same(a, b):
    return ' '.join(a.casefold().split()) == ' '.join(b.casefold().split())


def best_matches(results, album, artist, files):
    """Apple also returns other albums of the artist (Live, Deluxe,
    Singles...). When some carry exactly the album's name, keep only the
    best of them, so that puddletag can retrieve it automatically: the one
    with as many tracks as there are files, else the first."""
    if not album:
        return results
    same = [r for r in results if _same(r[0].get('album', ''), album)]
    if artist:
        same = [r for r in same if _same(r[0].get('artist', ''), artist)] or same
    if not same:
        return results
    sized = [r for r in same if files and r[0].get('#tracks') == files]
    return (sized or same)[:1]


def similar_album(results, album, artist, files):
    """The artist's album whose name is most like the album's, if one is
    very much like it, as a list of one; else an empty list."""
    def ratio(a, b):
        return difflib.SequenceMatcher(None, a.casefold(), b.casefold()).ratio()

    def score(r):
        # Also without what's in brackets: The Final Cut (Remastered).
        name = r[0].get('album', '')
        return max(ratio(name, album), ratio(re.sub(r'\s*[(\[].*?[)\]]', '', name).strip(), album))

    mine = [r for r in results if _same(r[0].get('artist', ''), artist)]
    scored = [(score(r), r) for r in mine]
    close = [(s, r) for s, r in scored if s >= 0.8]
    if not close:
        return []
    best = max(s for s, r in close)
    top = [r for s, r in close if s == best]
    sized = [r for r in top if files and r[0].get('#tracks') == files]
    return (sized or top)[:1]


class AppleMusic:
    name = 'Apple Music'
    group_by = ['album', 'artist']

    def __init__(self):
        self.tooltip = QCoreApplication.translate(
            'Apple Music plugin',
            '<p>Searches Apple Music by artist and album.</p>'
            '<p>Type <b>artist;album</b>, or any words, to search by hand.</p>',
        )
        self.get_cover = True
        self.size = 500
        self.country = 'us'
        self.ext = 'jpg'
        self.best_cover = False
        self.cover_level = 0
        self.write_total = False
        self.cover_place = 0
        self.cover_file = 'cover'
        self.case = 0
        self.rename_folder = False
        self.folder_pattern = '%year% %album%'
        self.watcher = FolderWatcher(self)
        self.cover_writer = CoverWriter()
        self.cover_only = False
        # The settings window shows them in this order; the 4th item is the
        # name each is saved under, which applyPrefs reads them by.
        self.preferences = [
            [QCoreApplication.translate('Apple Music plugin', 'Store country'), COMBO, [country_labels(), CODES.index(self.country)], 'Store country'],
            [QCoreApplication.translate('Apple Music plugin', 'Retrieve cover'), CHECKBOX, True, 'Retrieve cover'],
            [QCoreApplication.translate('Apple Music plugin', 'Retrieve only the cover, no tags'), CHECKBOX, False, 'Cover only'],
            [QCoreApplication.translate('Apple Music plugin', 'Write the number of tracks to tracktotal and totaltracks'), CHECKBOX, False, 'Track total'],
            [QCoreApplication.translate('Apple Music plugin', 'After saving, offer to rename the album folder when its name differs'), CHECKBOX, False, 'Rename folder'],
            [QCoreApplication.translate('Apple Music plugin', 'Album folder name'), TEXT, '%year% %album%', 'Folder pattern'],
            [QCoreApplication.translate('Apple Music plugin', 'Letter case of titles, albums and artists'), COMBO,
             [[QCoreApplication.translate('Apple Music plugin', c) for c in CASES], 0], 'Letter case'],
            [QCoreApplication.translate('Apple Music plugin', 'Cover size in pixels (10000 = the largest Apple has)'), SPINBOX, [100, 10000, 500], 'Cover size'],
            [QCoreApplication.translate('Apple Music plugin', 'Cover format (PNG is about 3 times larger)'), COMBO, [['JPEG', 'PNG'], 0], 'Cover format'],
            [QCoreApplication.translate('Apple Music plugin', 'Retrieve in the highest quality (JPEG 100, file about 4 times larger)'), CHECKBOX, False, 'Cover quality'],
            [QCoreApplication.translate('Apple Music plugin', 'Highest quality level'), COMBO,
             [[QCoreApplication.translate('Apple Music plugin', q) for q in COVER_LEVELS], 0], 'Cover level'],
            [QCoreApplication.translate('Apple Music plugin', 'Cover file name in the album folder (without extension)'), TEXT, 'cover', 'Cover file'],
            [QCoreApplication.translate('Apple Music plugin', 'Put the cover'), COMBO,
             [[QCoreApplication.translate('Apple Music plugin', p) for p in COVER_PLACES], 0], 'Cover place'],
            [QCoreApplication.translate('Apple Music plugin', 'Fields to skip'), TEXT, ', '.join(old_ticks()), SKIPPED],
        ]
        use_field_picker()
        # The file table exists once puddletag's window is up.
        QTimer.singleShot(0, self.watcher.connect)
        self.written = None  # (protected fields, cover only), unknown until the saved settings are applied.

    def applyPrefs(self, args):
        v = dict(zip([p[3] for p in self.preferences], args))

        def index(name, count):
            try:
                i = int(v[name])
            except (TypeError, ValueError):
                return 0
            return i if 0 <= i < count else 0

        self.size = int(v['Cover size'])
        country = v['Store country']
        # Version 0.2 saved the country as typed text.
        if isinstance(country, str) and not country.isdigit():
            self.country = country.strip().lower() or 'us'
        else:
            self.country = CODES[index('Store country', len(CODES))] if str(country).isdigit() else 'us'
        self.ext = FORMATS[index('Cover format', len(FORMATS))]
        self.best_cover = bool(v['Cover quality'])
        self.cover_level = index('Cover level', len(COVER_LEVELS)) if self.best_cover else 0
        cover_only = bool(v['Cover only'])
        self.cover_only = cover_only
        self.get_cover = bool(v['Retrieve cover']) or cover_only
        self.write_total = bool(v['Track total'])
        self.case = index('Letter case', len(CASES))
        self.rename_folder = bool(v['Rename folder'])
        self.folder_pattern = str(v['Folder pattern']).strip() or '%year% %album%'
        self.cover_place = index('Cover place', len(COVER_PLACES))
        self.cover_file = safe_file_name(str(v['Cover file'])) or 'cover'
        written = (list(dict.fromkeys(field_list(v[SKIPPED]) + hidden_written_fields())), cover_only)
        # puddletag saves the Fields box itself, so at start there's nothing
        # to do; later, only a changed setting may change what the user typed.
        if self.written is not None and written != self.written:
            set_fields_in_window(*written)
        self.written = written

    def _search(self, term, limit=25):
        write_log(QCoreApplication.translate('Apple Music plugin', 'Searching Apple Music for %s'), term)
        params = {'term': term, 'entity': 'album', 'country': self.country, 'limit': limit}
        return [(with_case(album_info(item), self.case), []) for item in _get(SEARCH_URL, params) if 'collectionId' in item]

    def keyword_search(self, text):
        try:
            pairs = parse_searchstring(text)
        except RetrievalError:
            pairs = None
        if pairs:
            return self._search(' '.join(pairs[0]))
        return self._search(text.strip())

    def search(self, album, artists):
        files = 0
        if hasattr(artists, 'keys'):
            files = sum(len(f) for f in artists.values())
            artists = list(artists.keys())
        artist = artists[0] if len(artists) == 1 else ''
        term = f'{artist} {album}'.strip()
        if not term:
            raise RetrievalError(QCoreApplication.translate('Apple Music plugin', 'Album or artist required.'))
        results = self._search(term)
        matches = best_matches(results, album, artist, files)
        if len(matches) == 1 or not (album and artist):
            return matches
        # No album of that name. Apple's word search leaves some albums out
        # (Pink Floyd's The Final Cut), and finds nothing by a misspelt name
        # (Excitre), so the artist's whole discography is looked through:
        # the album of that name, else the one with a very similar name.
        albums = self._discography(artist, results)
        exact = [r for r in best_matches(albums, album, artist, files) if _same(r[0].get('album', ''), album)]
        return exact[:1] or similar_album(albums, album, artist, files) or results

    def _discography(self, artist, results):
        ids = [r[0].get('#artist_id') for r in results if _same(r[0].get('artist', ''), artist)]
        artist_id = next((i for i in ids if i), None)
        if artist_id is None:
            params = {'term': artist, 'entity': 'musicArtist', 'country': self.country, 'limit': 5}
            found = [a for a in _get(SEARCH_URL, params) if _same(a.get('artistName', ''), artist)]
            if not found:
                return []
            artist_id = found[0]['artistId']
        write_log(QCoreApplication.translate('Apple Music plugin', 'Looking through all albums of %s'), artist)
        params = {'id': artist_id, 'entity': 'album', 'country': self.country, 'limit': 200}
        items = _get(LOOKUP_URL, params)
        return [
            (with_case(album_info(item), self.case), [])
            for item in items
            if item.get('wrapperType') == 'collection' and 'collectionId' in item
        ]

    def retrieve(self, info):
        # The cover is downloaded while the track list is: the time goes
        # on waiting for the servers, so both wait at once.
        cover_job = None
        if self.get_cover and info.get('#artwork'):
            pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
            cover_job = pool.submit(self._cover, info['#artwork'])
            pool.shutdown(wait=False)
        params = {'id': info['#album_id'], 'entity': 'song', 'country': self.country}
        try:
            results = _get(LOOKUP_URL, params)
        except Exception:
            if cover_job is not None:
                cover_job.cancel()
            raise
        tracks = [with_case(track_info(z), self.case) for z in results if z.get('wrapperType') == 'track']
        tracks.sort(key=lambda t: (int(t.get('discnumber', 1)), int(t.get('track', 0))))
        for track in tracks:
            total = track.pop('#tracktotal', '')
            if self.write_total and total:
                track['tracktotal'] = track['totaltracks'] = total
        info = with_case(dict(info), self.case)
        cover = None
        data = cover_job.result() if cover_job is not None else None
        if data:
            if self.cover_place in (0, 2):
                info['__image'] = [{'data': data, 'mime': get_mime(data), 'imagetype': FRONT_COVER}]
            if self.cover_place in (1, 2):
                cover = (f'{self.cover_file}.{self.ext}', data)
        if cover and self.cover_only:
            # No tags are written, so there's no saving to wait for.
            self.cover_writer.wanted.emit(*cover)
        elif (self.rename_folder or cover) and info.get('album'):
            self.watcher.expect(info, cover)
        return info, tracks

    def _cover(self, artwork):
        """The cover's data as it is to be written, or None."""
        here = self.cover_level > 0  # Scaled down here, from the original.
        size = 10000 if here else self.size
        url = cover_url(artwork, size, self.ext, self.best_cover)
        write_log(QCoreApplication.translate('Apple Music plugin', 'Retrieving cover: %s'), url)
        try:
            data = _fetch(url, gap=0)
        except RetrievalError as e:
            write_log(QCoreApplication.translate('Apple Music plugin', 'Error retrieving cover: %s'), e)
            return None
        if here:
            data = scale_cover(data, self.size, self.ext, 100, exact=self.cover_level == 2)
        return data


class FolderWatcher:
    """After the tags Apple Music retrieved are saved, writes the cover file
    into the album folder if asked to, and offers to rename the folder of the
    selected files when its name differs from the pattern.
    Saving ends the preview mode just before puddletag writes the files, so
    the check waits a little until the files hold the retrieved album."""

    def __init__(self, source):
        self.source = source
        self.album = None
        self.cover = None  # (file name, data) to write into the album folder.
        self.tries = 0
        self.timer = None
        self.connected = False

    def expect(self, info, cover=None):
        # Called in the search thread: only plain values are kept here.
        self.album = info.get('album')
        self.cover = cover

    def connect(self):
        if self.connected:
            return
        try:
            table = plugins.status['table']
        except (KeyError, TypeError):
            table = None
        if table is None:
            return
        table.previewModeChanged.connect(self.preview_mode_changed)
        self.timer = QTimer()
        self.timer.setInterval(300)
        self.timer.timeout.connect(self.check)
        self.connected = True

    def preview_mode_changed(self, on):
        if not on and self.album and (self.source.rename_folder or self.cover):
            self.tries = 0
            self.timer.start()

    def check(self):
        self.tries += 1
        files = plugins.status['selectedfiles'] or []
        dirs = {f.dirpath for f in files}
        saved = files and all(f.get('album') == [self.album] or f.get('album') == self.album for f in files)
        # A skipped album field never changes: give the saving a moment.
        if files and not saved and 'album' in (self.source.written or ([], False))[0]:
            saved = self.tries >= 3
        if not saved:
            if self.tries >= 30:  # About ten seconds: the preview was cleared, not saved.
                self.timer.stop()
                self.album = self.cover = None
            return
        self.timer.stop()
        self.album = None
        cover, self.cover = self.cover, None
        if len(dirs) != 1:
            return
        if cover:
            # Before the folder may be renamed: the file moves with it.
            write_cover_file(files[0].dirpath, *cover)
        if not self.source.rename_folder:
            return
        from puddlestuff.functions import tag_to_filename

        new = tag_to_filename(folder_pattern(self.source.folder_pattern), files[0], files[0], False, {}, True)
        old = files[0].dirpath
        if not new:
            return
        new_name = os.path.basename(str(new).rstrip('/'))
        old_name = os.path.basename(str(old).rstrip('/'))
        if not new_name or new_name == old_name:
            return
        answer = QMessageBox.question(
            None,
            QCoreApplication.translate('Apple Music plugin', 'Rename album folder'),
            QCoreApplication.translate(
                'Apple Music plugin', 'The folder is named <b>%1</b>, but by its tags it should be <b>%2</b>. Rename it?'
            ).replace('%1', html_escape(old_name)).replace('%2', html_escape(new_name)),
        )
        if answer == QMessageBox.StandardButton.Yes:
            from puddlestuff import findfunc
            from puddlestuff.mainwin.funcs import run_func

            func = findfunc.Function('tag_dir')
            func.args = [folder_pattern(self.source.folder_pattern)]
            func.tag = ['__dirpath_unused']  # tag_dir ignores it, as puddletag's own Rename Directories.
            run_func(files, func)


class CoverWriter(QObject):
    """Writes the cover file at once into the folder of the selected files,
    for Cover only. Made in the main thread: a signal emitted in the search
    thread runs write() in the main thread."""

    wanted = pyqtSignal(str, bytes)

    def __init__(self):
        super().__init__()
        self.wanted.connect(self.write)

    def write(self, name, data):
        try:
            files = plugins.status['selectedfiles'] or []
        except (KeyError, TypeError):
            files = []
        dirs = {str(f.dirpath) for f in files}
        if len(dirs) == 1:
            write_cover_file(dirs.pop(), name, data)
        else:
            write_log(QCoreApplication.translate('Apple Music plugin', 'Select the files of one folder to save the cover file.'))


def _area_weights(source, target):
    """How much of each source pixel falls into each target pixel."""
    import numpy

    scale = source / target
    starts = numpy.arange(target) * scale
    ends = starts + scale
    pixels = numpy.arange(source)
    overlap = numpy.minimum(ends[:, None], pixels[None, :] + 1) - numpy.maximum(starts[:, None], pixels[None, :])
    weights = numpy.clip(overlap, 0, None)
    return weights / weights.sum(axis=1, keepdims=True)


def box_scale(image, width, height):
    """The image scaled down by averaging the pixels each new pixel covers
    (the Box filter of ImageMagick), the closest to the original. Needs
    numpy; None without it, and the caller uses Qt's smooth scaling."""
    try:
        import numpy
    except ImportError:
        return None
    image = image.convertToFormat(QImage.Format.Format_RGB888)
    w, h, line = image.width(), image.height(), image.bytesPerLine()
    pixels = numpy.frombuffer(image.constBits().asstring(line * h), numpy.uint8).reshape(h, line)[:, : w * 3]
    pixels = pixels.reshape(h, w, 3).astype(numpy.float64)
    wy, wx = _area_weights(h, height), _area_weights(w, width)
    result = numpy.einsum('yh,hwc,xw->yxc', wy, pixels, wx, optimize=True)
    result = numpy.ascontiguousarray(numpy.clip(numpy.rint(result), 0, 255).astype(numpy.uint8))
    scaled = QImage(result.data, width, height, width * 3, QImage.Format.Format_RGB888)
    return scaled.copy()  # Its own copy of the pixels, which numpy frees.


def scale_cover(data, size, ext, quality, exact=True):
    """The cover scaled down to size by averaging pixels (or, without numpy,
    Qt's smoothing, close to GIMP's); the
    original when it isn't larger or can't be read. QImage works outside
    the main thread, so this runs in the search thread."""
    image = QImage.fromData(data)
    if image.isNull() or max(image.width(), image.height()) <= size:
        return data
    target = image.size().scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio)
    averaged = box_scale(image, target.width(), target.height()) if exact else None
    if averaged is not None:
        image = averaged
    else:
        image = image.scaled(target, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    scaled = QByteArray()
    buffer = QBuffer(scaled)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if ext == 'png':
        ok = image.save(buffer, 'PNG')
    else:
        ok = image.convertToFormat(QImage.Format.Format_RGB888).save(buffer, 'JPG', quality)
    return bytes(scaled) if ok and scaled.size() else data


def folder_pattern(pattern):
    """The folder name's pattern with only the year of a full date
    (2025-12-05 → 2025): folders are named by the year."""
    return pattern.replace('%year%', '$left(%year%,4)')


def write_cover_file(folder, name, data):
    path = os.path.join(str(folder), name)
    try:
        with open(path, 'wb') as cover:
            cover.write(data)
        write_log(QCoreApplication.translate('Apple Music plugin', 'Cover saved as %s'), path)
    except OSError as e:
        write_log(QCoreApplication.translate('Apple Music plugin', 'Error saving the cover: %s'), str(e))


def safe_file_name(text):
    """A file name without folders or characters most file systems refuse."""
    return re.sub(r'[\\/:*?"<>|]', '', text).strip().strip('.')


def html_escape(text):
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


tagsources = [AppleMusic]
