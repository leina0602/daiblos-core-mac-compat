.PHONY: test compile-launcher

test:
	python3 -m unittest discover -s tests -v

compile-launcher:
	./scripts/apply.sh --help
