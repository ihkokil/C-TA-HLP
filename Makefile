.PHONY: smoke test all

OUT ?= reproduction-output

smoke:
	python -m scripts.reproduce smoke --out "$(OUT)"

test:
	python -m scripts.reproduce test --out "$(OUT)"

all:
	python -m scripts.reproduce all --out "$(OUT)"
