.PHONY: test test-geo test-ui lint typecheck verify version-check audit demo web docker-build clean

test:
	python -m pytest tests/ -q

test-geo:
	python -m pytest tests/ --geo -q

test-ui:
	python -m pytest ui_tests/ -q

lint:
	ruff check ragevda sovra tests ui_tests

typecheck:
	mypy ragevda sovra

version-check:
	python -c "import pathlib,re; root=pathlib.Path('.'); v=re.search(r'__version__ = \"([^\"]+)\"', (root/'ragevda/version.py').read_text()).group(1); p=re.search(r'^version = \"([^\"]+)\"', (root/'pyproject.toml').read_text(), re.M).group(1); r=re.search(r'version-([0-9.]+)-black', (root/'README.md').read_text()).group(1); assert v==p==r=='3.0.0', (v,p,r); print('SOVRA version', v)"
	@python -c "import pathlib,sys; bad='RAG-Corpus-Entity-Vector-Distance-Auditor'; hits=[str(f) for f in pathlib.Path('.').rglob('*') if f.is_file() and f.suffix in ('.py','.toml','.md','.yaml','.yml','.html','.json') and '.venv' not in str(f) and '.git/' not in str(f).replace(chr(92),'/') and bad in f.read_text(encoding='utf-8', errors='ignore')]; assert not hits, f'legacy repo slug still present in: {hits}'; print('legacy slug check OK')"

verify: test-geo lint version-check
	@echo "Accessibility/static UI gates (test_ui_static.py) are included in test-geo above."
	@echo "Run 'make test-ui' for Playwright + axe-core WCAG 2.2 AA + visual snapshots."

audit:
	pip-audit

demo:
	sovra run -c examples/offline_demo/config.yaml

web:
	sovra web --port 9000

docker-build:
	docker build -t sovra .

clean:
	python -c "import shutil; [shutil.rmtree(p,ignore_errors=True) for p in ['web_output/jobs/temp','ragevda_output']]"
