# Maintainer: Tomasz 'Ludvick' Niedzielski <ludvick0@gmail.com>
pkgname=puddletag-apple-music-git
_name=puddletag-apple-music
pkgver=0
pkgrel=1
pkgdesc="puddletag plugin: Apple Music (iTunes) tag source - album tags, track lists and covers in a chosen size"
arch=('any')
url="https://github.com/ludvick-btw/$_name"
license=('GPL-3.0-or-later')
depends=('puddletag' 'python')
optdepends=('python-numpy: cover scaled down by exact pixel averaging')
makedepends=('git')
provides=("$_name")
conflicts=("$_name")
source=("git+$url.git")
sha256sums=('SKIP')

pkgver() {
  cd "$_name"
  printf "%s.r%s.g%s" "$(grep -Po '^version = \K.*' info)" "$(git rev-list --count HEAD)" "$(git rev-parse --short HEAD)"
}

package() {
  cd "$_name"
  local site dest
  site=$(python -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')
  dest="$pkgdir$site/puddlestuff/plugins/apple_music"
  install -Dm644 info __init__.py -t "$dest"
  install -Dm644 translations/*.qm -t "$dest/translations"
  install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
