# puddletag-apple-music

A [puddletag](https://github.com/puddletag/puddletag) plugin: **Apple Music** as a tag source.

- Searches Apple Music (the public iTunes Search API, no key or account needed) by artist and album.
- Retrieves album tags (album, artist, album artist, year, genre, copyright) and the track list.
- Optionally writes the number of tracks on the disc to both `tracktotal` and `totaltracks` (programs differ in which one they read).
- Optionally changes the letter case of titles, albums and artists (e.g. Mixed Case: "Song Of Mohammad").
- Optionally, after saving, offers to rename the album folder (pattern `%year% %album%` by default) when its name differs.
- The cover can go into the music files, into a file in the album folder (`cover.jpg` by default), or both.
- "Retrieve in the highest quality" tick: the cover as JPEG quality 100 with full colour (file about 4 times larger).
- "Scale the cover down here" tick: downloads the original and scales it down with smoothing (as GIMP does), for the music files and the cover file alike. With numpy installed, the pixels are averaged exactly (the closest to the original).
- Retrieves the front cover **in the size you choose** (100–10000 px; 10000 gives the largest Apple has), as JPEG or PNG.
- Store country chosen from a list.
- Fields you don't want changed (year, genre...) can be moved to the *Skipped fields* list in the settings; they go into the *Fields* box of the *Tag Sources* panel, e.g. `~year, genre`. Mass Tagging uses its own profile's fields.
- *Retrieve only the cover, no tags* in the settings retrieves just the cover, for files whose tags are fine already.
- Translatable (Qt Linguist); Polish included.

## Install

**Arch Linux:** put the `PKGBUILD` in an empty folder and run `makepkg -si` there.
It downloads the newest version from this repository (a `-git` package).

**Anywhere else:** copy `info`, `__init__.py` and the `translations` folder into
`~/.local/share/puddletag/plugins/apple_music/`.

Then in puddletag: *Edit → Preferences → Plugins*, tick **Apple Music**, and restart puddletag.
The source shows up in the *Tag Sources* panel; its settings are under the configure button next to it.

## Translations

**New translations are very welcome!** The plugin speaks the language puddletag runs in, when it has a translation for it.
Translations are Qt Linguist files in `translations/`: `apple_music_pl.ts` (Polish) and its compiled `apple_music_pl.qm`.

To add a language, e.g. German:

1. Copy `apple_music_pl.ts` to `apple_music_de.ts` and change `language="pl_PL"` to `language="de_DE"` at its top.
2. Translate it in Qt Linguist, then *File → Release As…* `apple_music_de.qm`.
3. Send both files as a pull request.

After changing texts in `__init__.py`, refresh the `.ts` files with
`pyside6-lupdate __init__.py -no-obsolete -ts translations/apple_music_pl.ts` (or `lupdate`).

## Note

Apple limits requests to about 20 a minute. When it says no, the plugin waits 10 seconds and tries again.

## License

GPL-3.0-or-later, like puddletag.
