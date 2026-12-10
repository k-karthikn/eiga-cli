# Maintainer: k-karthikn <k-karthikn@users.noreply.github.com>
pkgname=eiga-cli-bin
pkgver=1.0.2
pkgrel=1
pkgdesc="Source-neutral media resolver runtime with external extensions"
arch=('x86_64' 'aarch64')
url="https://github.com/k-karthikn/eiga-cli"
license=('MIT')
depends=('glibc')
# PyInstaller one-file bundles: stripping can break the embedded payload.
options=('!strip')
provides=("${pkgname%-bin}")
conflicts=("${pkgname%-bin}")
source=("${pkgname%-bin}-${pkgver}.tar.gz::${url}/archive/refs/tags/v${pkgver}.tar.gz")
source_x86_64=("${pkgname}-${pkgver}-x86_64::${url}/releases/download/v${pkgver}/eiga-cli-${pkgver}-linux-x86_64")
source_aarch64=("${pkgname}-${pkgver}-aarch64::${url}/releases/download/v${pkgver}/eiga-cli-${pkgver}-linux-aarch64")
sha256sums=('SKIP')
sha256sums_x86_64=('0fe5f3f1bec1eee8ccb08793a0316b296b9c24a3e215feeeae30728a07c7dcb9')
sha256sums_aarch64=('04dd8b8d04870f616323f32a3080da887ee32ad460c9644d2722e1f98822b4e1')

package() {
    install -Dm755 "${srcdir}/${pkgname}-${pkgver}-${CARCH}" "${pkgdir}/usr/bin/${pkgname%-bin}"

    # Mark as externally managed so `eiga-cli self update` refuses to mutate it.
    install -dm755 "${pkgdir}/usr/share/${pkgname%-bin}"
    printf 'pacman\n' > "${pkgdir}/usr/share/${pkgname%-bin}/managed-by"

    cd "${srcdir}/${pkgname%-bin}-${pkgver}"
    install -Dm644 LICENSE "${pkgdir}/usr/share/licenses/${pkgname}/LICENSE"
    install -Dm644 README.md "${pkgdir}/usr/share/doc/${pkgname}/README.md"
}
