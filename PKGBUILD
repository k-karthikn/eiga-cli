# Maintainer: k-karthikn <k-karthikn@users.noreply.github.com>
pkgname=eiga-cli-bin
pkgver=1.0.1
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
sha256sums=('dcb359a41ea40d3a3c628a9b44183cbba6f0504be0d8e7f02477f325e7fba412')
sha256sums_x86_64=('90bf9e8a9376af01236a10e3ddb35dafe8de23eed719ce93950fd43717fe9444')
sha256sums_aarch64=('2c50192f3c565a3fe2ccb3d2459d84a2672be4f768ca16fabd1c443607d2cde5')

package() {
    install -Dm755 "${srcdir}/${pkgname}-${pkgver}-${CARCH}" "${pkgdir}/usr/bin/${pkgname%-bin}"

    # Mark as externally managed so `eiga-cli self update` refuses to mutate it.
    install -dm755 "${pkgdir}/usr/share/${pkgname%-bin}"
    printf 'pacman\n' > "${pkgdir}/usr/share/${pkgname%-bin}/managed-by"

    cd "${srcdir}/${pkgname%-bin}-${pkgver}"
    install -Dm644 LICENSE "${pkgdir}/usr/share/licenses/${pkgname}/LICENSE"
    install -Dm644 README.md "${pkgdir}/usr/share/doc/${pkgname}/README.md"
}
