PY ?= .venv/bin/python
CONFIG ?= configs/sample.yaml
EVAL ?= configs/eval_mock.yaml

.PHONY: install smoke test sample selftest validate evaluate report demo dashboard full all

install:        ## create the environment and install VisiProbe
	uv venv --python 3.11 .venv || python3 -m venv .venv
	$(PY) -m pip install -r requirements.txt -e . || uv pip install --python $(PY) -r requirements.txt -e .

smoke:          ## 10-second end-to-end self-check in a temporary directory
	$(PY) -m visiprobe.cli smoke

test:           ## unit tests + small end-to-end test
	$(PY) -m pytest -q

sample:         ## generate the 12-scene sample dataset
	$(PY) -m visiprobe.cli generate --config $(CONFIG) --workers 4

selftest:       ## fault injection: does the validator catch broken data?
	$(PY) -m visiprobe.cli selftest --config $(CONFIG)

validate:       ## re-run every validation check on the stored dataset
	$(PY) -m visiprobe.cli validate --config $(CONFIG)

evaluate:       ## run the models of $(EVAL)
	$(PY) -m visiprobe.cli evaluate --config $(CONFIG) --eval-config $(EVAL)

report:         ## figures + research report
	$(PY) -m visiprobe.cli report --config $(CONFIG) --eval-config $(EVAL)

demo:           ## single-scene walk-through of the whole workflow
	$(PY) -m visiprobe.cli demo --config $(CONFIG) --index 7

dashboard:      ## launch the Streamlit dashboard
	$(PY) -m visiprobe.cli dashboard --config $(CONFIG)

full:           ## full 150-scene benchmark (run on Kaggle; resumable)
	$(PY) -m visiprobe.cli generate --config configs/kaggle_full.yaml --workers 4

all: sample selftest validate evaluate report
