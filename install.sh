#!/bin/sh
# Installs the latest bokei release into ~/.local/bin, or into $BOKEI_INSTALL_DIR.
set -eu

die() { echo "bokei install: $*" >&2; exit 1; }

# In a function, so that a download cut short runs nothing.
main() {
    case "$(uname -sm)" in
        "Darwin arm64") name=bokei-macos-arm64 ;;
        "Linux x86_64") name=bokei-linux-x86_64 ;;
        "Linux aarch64") name=bokei-linux-arm64 ;;
        *) die "no prebuilt binary for $(uname -sm); see the README to build it" ;;
    esac
    url=https://github.com/huanglizhuo/blood-tokei/releases/latest/download
    dir=${BOKEI_INSTALL_DIR:-$HOME/.local/bin}

    mkdir -p "$dir"
    tmp=$(mktemp -d "$dir/.bokei.XXXXXX")
    trap 'rm -rf "$tmp"' EXIT
    trap 'exit 1' HUP INT TERM

    for f in "$name.tar.gz" SHA256SUMS; do
        curl -fsSL --proto '=https' -o "$tmp/$f" "$url/$f" || die "cannot download $url/$f"
    done
    want=$(awk -v f="$name.tar.gz" '$2 == f { print $1 }' "$tmp/SHA256SUMS")
    if command -v sha256sum >/dev/null; then
        got=$(sha256sum "$tmp/$name.tar.gz")
    else
        got=$(shasum -a 256 "$tmp/$name.tar.gz")
    fi
    [ -n "$want" ] && [ "${got%% *}" = "$want" ] || die "wrong checksum for $name.tar.gz"

    tar xzf "$tmp/$name.tar.gz" -C "$tmp"
    version=$("$tmp/$name/bokei" --version) ||
        die "the binary does not run here; it needs macOS 15, or Linux with glibc 2.34"
    mv -f "$tmp/$name/bokei" "$dir/bokei"

    echo "Installed ${version%% (*} to $dir/bokei"
    case ":$PATH:" in
        *":$dir:"*) ;;
        *) echo "Add $dir to your PATH to run it as bokei." ;;
    esac
}

main
