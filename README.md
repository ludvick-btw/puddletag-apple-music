# puddletag-apple-music

A [puddletag](https://github.com/puddletag/puddletag) plugin: **Apple Music** as a tag source.

- Searches Apple Music (the public iTunes Search API, no key or account needed) by artist and album.
- Retrieves album tags (album, artist, album artist, year, genre, copyright) and the track list.
- Optionally writes the number of tracks on the disc to both `tracktotal` and `totaltracks` (programs differ in which one they read).
- Optionally changes the letter case of titles, albums and artists (e.g. Mixed Case: "Song Of Mohammad").
- Optionally, after saving, offers to rename the album folder (pattern `%year% %album%` by default) when its name differs.
- The cover can go into the music files, into a file in the album folder (`cover.jpg` by default), or both.
- "Retrieve in the highest quality" tick (JPEG 100, full colour) with three levels: Fast (quality 100 straight from Apple Music), Good (the original scaled down here, smoothly), Best (the original scaled down here by exact pixel averaging with numpy; slower).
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

## Versions

To build an older version, put its commit at the end of `source=` in the PKGBUILD, e.g. `git+…/puddletag-apple-music.git#commit=08fa513`.

| Version | Commit |
|---|---|
| 0.21.1 | `08fa513` |
| 0.21 | `589e2e9` |
| 0.20 | `3e8846c` |
| 0.19 | `6e40202` |
| 0.18 | `7a3de35` |
| 0.17.1 | `37afc3c` |
| 0.17 | `18cb27f` |
| 0.16.1 | `f794d20` |
| 0.16 | `032c346` |
| 0.15 | `985fdac` |
| 0.14 | `49fbfd9` |
| 0.13 | `64219e8` |
| 0.12.1 | `271a695` |
| 0.12 | `64d2cfe` |
| 0.11.1 | `2af9a07` |
| 0.11 | `54212d0` |
| 0.10 | `ad6a17b` |
| 0.9.1 | `388e27b` |
| 0.9 | `daa4c19` |
| 0.8.1 | `e77309d` |
| 0.8 | `a6c1540` |
| 0.7 | `d9889b5` |
| 0.6 | `f4f4800` |
| 0.5 | `08841b0` |
| 0.4 | `0256893` |
| 0.3.1 | `724af29` |
| 0.3 | `e809c64` |
