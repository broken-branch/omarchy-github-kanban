PREFIX ?= /usr/local
DESTDIR ?=

bindir := $(DESTDIR)$(PREFIX)/bin
datadir := $(DESTDIR)$(PREFIX)/share
appdir := $(datadir)/omarchy-kanban
desktopdir := $(datadir)/applications
icondir := $(datadir)/icons/hicolor/scalable/apps

.PHONY: install uninstall

install:
	install -d "$(bindir)" "$(appdir)/bin" "$(desktopdir)" "$(icondir)"
	install -m 755 bin/omarchy-kanban "$(bindir)/omarchy-kanban"
	rm -rf "$(appdir)/app"
	find app -type d -exec install -d "$(appdir)/{}" \;
	find app -type f ! -name '*.pyc' ! -path '*/__pycache__/*' -exec install -m 644 {} "$(appdir)/{}" \;
	install -m 644 backend.py backend_cards.py backend_config.py "$(appdir)/"
	install -m 755 bin/omarchy-kanban-store-token "$(appdir)/bin/omarchy-kanban-store-token"
	install -m 644 share/applications/io.github.broken-branch.kanban.desktop "$(desktopdir)/io.github.broken-branch.kanban.desktop"
	install -m 644 share/icons/hicolor/scalable/apps/io.github.broken-branch.kanban.svg "$(icondir)/io.github.broken-branch.kanban.svg"
	@if command -v desktop-file-validate >/dev/null 2>&1; then \
		desktop-file-validate "$(desktopdir)/io.github.broken-branch.kanban.desktop"; \
	fi

uninstall:
	rm -f "$(bindir)/omarchy-kanban"
	rm -rf "$(appdir)"
	rm -f "$(desktopdir)/io.github.broken-branch.kanban.desktop"
	rm -f "$(icondir)/io.github.broken-branch.kanban.svg"
