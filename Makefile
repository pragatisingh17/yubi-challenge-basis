IMAGE := yubi-challenge-basis:latest

.PHONY: run test run-local ui

run:
	docker build -t $(IMAGE) .
	docker run --rm $(IMAGE)
	-docker rm -f basis-ui
	docker run -d --name basis-ui -p 8080:8080 $(IMAGE) python -m basis.web
	@echo Desk http://localhost:8080

ui:
	docker build -t $(IMAGE) .
	-docker rm -f basis-ui
	docker run -d --name basis-ui -p 8080:8080 $(IMAGE) python -m basis.web
	@echo Desk http://localhost:8080

test:
	python -m pytest -q

run-local:
	python -m basis
