.PHONY: build setup run test smoke native-setup run-docker
build:
	docker build -f docker/Dockerfile --platform linux/amd64 -t hand-control:local .
setup:
	python3 -m venv .venv
	.venv/bin/python -m pip install -r requirements/desktop.txt
native-setup: build
	mkdir -p assets
	python3.11 -m venv .native
	.native/bin/python -m pip install -r requirements/native.txt
	docker run --rm --platform linux/amd64 --network none --entrypoint cat hand-control:local /app/assets/hand.task > assets/hand.task.tmp
	mv assets/hand.task.tmp assets/hand.task
run:
	@if test -x .native/bin/python && test -s assets/hand.task; then \
		.native/bin/python -m hand_control --engine native $(ARGS); \
	else \
		.venv/bin/python -m hand_control $(ARGS); \
	fi
run-docker:
	.venv/bin/python -m hand_control --engine docker $(ARGS)
test:
	.venv/bin/python -m unittest discover -s tests/unit -v
smoke:
	.venv/bin/python -m tests.integration.smoke

.PHONY: dashboard dashboard-setup
dashboard-setup:
	@envdir=.venv; \
	if test -x .native/bin/python && test -s assets/hand.task; then envdir=.native; fi; \
	if $$envdir/bin/python -m pip --version >/dev/null 2>&1; then \
		$$envdir/bin/python -m pip install -r requirements/dashboard.txt; \
	else \
		uv pip install --python $$envdir/bin/python -r requirements/dashboard.txt; \
	fi
dashboard:
	$(MAKE) run ARGS="--dashboard $(ARGS)"

.PHONY: voice-setup pause
voice-setup:
	@envdir=.venv; \
	if test -x .native/bin/python && test -s assets/hand.task; then envdir=.native; fi; \
	if $$envdir/bin/python -m pip --version >/dev/null 2>&1; then \
		$$envdir/bin/python -m pip install -r requirements/voice.txt; \
	else \
		uv pip install --python $$envdir/bin/python -r requirements/voice.txt; \
	fi
pause:
	@touch config/.pause

.PHONY: switch
switch:
	@touch config/.switch
