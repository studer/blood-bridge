.PHONY: build browser test app
build:
	blood build --release -o bridge-next
	mv bridge-next bridge

app: build browser
	set -eu; stage=$$(mktemp -d); \
	trap 'rm -rf "$$stage"' EXIT; \
	app="$$stage/Blood Bridge.app"; res="$$app/Contents/Resources"; \
	mkdir -p "$$app/Contents/MacOS" "$$res/.tools" "$$res/plugins" "$$res/notices"; \
	cp Info.plist "$$app/Contents/"; cp bridge "$$app/Contents/MacOS/Blood Bridge"; \
	cp Bridge.icns sites.txt fetch.js "$$res/"; cp plugins/*.json "$$res/plugins/"; \
	cp LICENSE "$$res/"; cp notices/*.txt "$$res/notices/"; \
	cp .tools/blood-browser "$$res/.tools/"; \
	codesign --force --sign - "$$app"; codesign --verify --strict "$$app"; \
	if test -e "Blood Bridge.app"; then \
		codesign --verify -R '=identifier "local.blood.bridge"' "Blood Bridge.app"; \
		mv "Blood Bridge.app" "$$stage/previous.app"; \
	fi; \
	mv "$$app" "Blood Bridge.app" || { trap - EXIT; echo "Builds preserved at $$stage"; exit 1; }; \
	codesign --verify "Blood Bridge.app"

browser: .tools/blood-browser

BROWSER_PLATFORM = $(shell uname -sm)
ifeq ($(BROWSER_PLATFORM),Darwin arm64)
BROWSER_ASSET = macos-arm64
BROWSER_HASH = 3b7034b0e16f6c9f7e8e8435f79a1896b282276b3d7fa11f0331a3e1addcfe70
else ifeq ($(BROWSER_PLATFORM),Linux x86_64)
BROWSER_ASSET = linux-x64
BROWSER_HASH = 415e7da0b603b87ada0b6d73ee000b3125f3924b2be27360ba12cc6a5bdd13cd
else ifeq ($(BROWSER_PLATFORM),Linux aarch64)
BROWSER_ASSET = linux-arm64
BROWSER_HASH = f3b0df5dc4b78b1e15170cfdef8dfdad90ca0632b6ed51c59e82dc6a634d992d
endif

.tools/blood-browser:
	@test -n "$(BROWSER_ASSET)" || { echo "Unsupported browser platform $(BROWSER_PLATFORM)"; exit 1; }
	mkdir -p .tools
	python3 -c 'from urllib.request import urlretrieve; urlretrieve("https://github.com/context-dot-dev/blood-browser/releases/download/v0.1.14/blood-browser-$(BROWSER_ASSET).gz", "$@.gz")'
	python3 -c 'import hashlib,sys; sys.exit(hashlib.sha256(open("$@.gz","rb").read()).hexdigest() != "$(BROWSER_HASH)")'
	gzip -dc .tools/blood-browser.gz > .tools/blood-browser.tmp
	chmod 755 .tools/blood-browser.tmp
	mv .tools/blood-browser.tmp .tools/blood-browser

test: build browser
	blood check
	blood lint
	blood test
	./bridge check
	python3 tests/test_bridge.py -v
	python3 tests/test_runbox.py -v

.PHONY: mail test-mail
.tools/mail-keychain: demo/keychain.swift
	mkdir -p .tools
	swiftc $< -o $@

mail: browser build .tools/mail-keychain
	python3 demo/mail.py

test-mail: browser build .tools/mail-keychain
	python3 tests/test_mail.py -v
