# GAOT harness -- convenience shim only.
#
# `make` is not installed on every supported host. The documented entry point is
# `python make.py <target>`; every target below is a one-line delegation so the two
# cannot diverge. If you have make, `make verify` and `python make.py verify` are the
# same command.

PYTHON ?= python

.PHONY: verify test run health clean help

verify:            ## run every declared suite; red if anything fails or a suite is missing
	$(PYTHON) make.py verify

test:              ## fast loop: harness suites + kernel interface checks
	$(PYTHON) make.py test

run:               ## serve on 127.0.0.1:3210 (GAOT_HOST/GAOT_PORT to override)
	$(PYTHON) make.py run

health:            ## GET /v1/health on the running service
	$(PYTHON) make.py health

clean:             ## remove caches and harness-local run artifacts
	$(PYTHON) make.py clean

help:
	@$(PYTHON) make.py help
