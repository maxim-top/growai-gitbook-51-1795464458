GITBOOK ?= gitbook

.PHONY: build serve refine package

build: build-native
	$(MAKE) refine

.PHONY: build-native
build-native:
	python3 scripts/build_languages.py $(GITBOOK)

PORT ?= 4000
serve: build
	python3 -m http.server $(PORT) --bind 127.0.0.1 --directory .build/_book

refine:
	python3 scripts/language_layout.py

package: build
	tar -czf book.tar.gz -C .build _book
