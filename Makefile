IMAGE := yubi-challenge-basis:latest

.PHONY: run test run-local

run:
	docker build -t $(IMAGE) .
	docker run --rm $(IMAGE)

test:
	python -m pytest -q

run-local:
	python -m basis
