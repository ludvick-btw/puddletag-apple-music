# puddletag-apple-music

A [puddletag](https://github.com/puddletag/puddletag) plugin: **Apple Music** as a tag source.

- Searches Apple Music (the public iTunes Search API, no key or account needed) by artist and album.
- Retrieves album tags (album, artist, album artist, year, genre, copyright) and the track list.
- Retrieves the front cover **in the size you choose** (100–10000 px; 10000 gives the largest Apple has), as JPEG or PNG.
- Store country chosen from a list.
- Polish texts when puddletag runs in Polish.

## Install

**Arch Linux:** in this folder run `makepkg -si`.

**Anywhere else:** copy `info` and `__init__.py` into
`~/.local/share/puddletag/plugins/apple_music/`.

Then in puddletag: *Edit → Preferences → Plugins*, tick **Apple Music covers**, and restart puddletag.
The source shows up in the *Tag Sources* panel; its settings are under the configure button next to it.

## Note

Apple limits requests to about 20 a minute. When it says no, the plugin waits 10 seconds and tries again.

## License

GPL-3.0-or-later, like puddletag.
