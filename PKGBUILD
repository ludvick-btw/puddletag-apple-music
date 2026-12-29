# Maintainer: ludvick-btw
pkgname=puddletag-apple-music
pkgver=0.3.1
pkgrel=1
pkgdesc="puddletag plugin: Apple Music (iTunes) tag source - album tags, track lists and covers in a chosen size"
arch=('any')
url="https://github.com/ludvick-btw/puddletag-apple-music"
license=('GPL-3.0-or-later')
depends=('puddletag' 'python')
source=('info' '__init__.py')
sha256sums=('SKIP' 'SKIP')

package() {
  local site
  site=$(python -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')
  install -Dm644 info        "$pkgdir$site/puddlestuff/plugins/apple_music/info"
  install -Dm644 __init__.py "$pkgdir$site/puddlestuff/plugins/apple_music/__init__.py"
}
