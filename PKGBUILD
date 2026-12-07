# Maintainer: Haimiya <349125465+HaimiyaKurotsuki@users.noreply.github.com>
pkgname=eiga-cli-bin
pkgver=0.9.0
pkgrel=1
pkgdesc="Source-neutral media resolver runtime with external extensions"
arch=('x86_64' 'aarch64')
url="https://github.com/HaimiyaKurotsuki/eiga-cli"
license=('MIT')
depends=('glibc')
# PyInstaller one-file bundles: stripping can break the embedded payload.
options=('!strip')
provides=("${pkgname%-bin}")
conflicts=("${pkgname%-bin}")
source=("${pkgname%-bin}-${pkgver}.tar.gz::${url}/archive/refs/tags/v${pkgver}.tar.gz")
source_x86_64=("${pkgname}-${pkgver}-x86_64::${url}/releases/download/v${pkgver}/eiga-cli-${pkgver}-linux-x86_64")
source_aarch64=("${pkgname}-${pkgver}-aarch64::${url}/releases/download/v${pkgver}/eiga-cli-${pkgver}-linux-aarch64")
sha256sums=('df75d8808b3555f07fdbfacccc2a5e414df80f8c12840a145ef50d22de929d73')
sha256sums_x86_64=('ca9c1121bd9b5499019a6c1cb63962912315bab137a263076fd448e3b8b60dba')
sha256sums_aarch64=('deebad3cc7f62cbe76e08c57b15e8ef48aca09d1fc2def2b4605a8ccbf93a7de')

package() {
    install -Dm755 "${srcdir}/${pkgname}-${pkgver}-${CARCH}" "${pkgdir}/usr/bin/${pkgname%-bin}"

    # Mark as externally managed so `eiga-cli self update` refuses to mutate it.
    install -dm755 "${pkgdir}/usr/share/${pkgname%-bin}"
    printf 'pacman\n' > "${pkgdir}/usr/share/${pkgname%-bin}/managed-by"

    cd "${srcdir}/${pkgname%-bin}-${pkgver}"
    install -Dm644 LICENSE "${pkgdir}/usr/share/licenses/${pkgname}/LICENSE"
    install -Dm644 README.md "${pkgdir}/usr/share/doc/${pkgname}/README.md"
}
