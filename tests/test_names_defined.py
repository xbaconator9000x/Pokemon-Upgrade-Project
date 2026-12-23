"""An import left out of an exporter only shows when a hack reaches that line."""
from pathlib import Path

import pytest


def test_no_undefined_names():
    pytest.importorskip("pyflakes")
    from pyflakes import api, reporter
    import io
    out = io.StringIO()
    for f in sorted((Path(__file__).parent.parent / "upc").glob("*.py")):
        api.checkPath(str(f), reporter.Reporter(out, out))
    assert "undefined name" not in out.getvalue(), out.getvalue()
