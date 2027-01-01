#!/bin/zsh
set -eu
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:$PATH"
make browser build .tools/mail-keychain
exec python3 demo/mail.py --open
