from upc import audit


def _rep(rows):
    return {"rows": rows, "blocks": []}


def row(fn, cls, status, hooks=()):
    return {"function": fn, "module": "src/x", "class": cls, "status": status, "by": "", "changed": 3, "total": 10, "hooks": list(hooks)}


def test_summary_counts():
    rep = _rep([row("A", "data", "carried"), row("B", "logic", "handled"), row("C", "logic", "review")])
    assert audit.summary(rep) == {"carried": 1, "handled": 1, "reviewed": 0, "review": 1}


def test_render_lists_only_unhandled():
    rep = _rep([row("A", "data", "carried"), row("B", "logic", "handled"), row("Cfunc", "logic", "review")])
    t = audit.render(rep)
    assert "Cfunc" in t and "B " not in t.split("Not carried")[1]


def test_markdown_skips_carried():
    rep = _rep([row("Adata", "data", "carried"), row("Cfunc", "hook", "review")])
    m = audit.markdown(rep)
    assert "`Cfunc`" in m and "`Adata`" not in m


def test_audit_marks_known(monkeypatch):
    cls = {"StartNewGameScene": {"class": "logic", "module": "src/oak_speech", "changed_instructions": 5, "total_instructions": 9, "hooks": []},
           "GetMoveTarget": {"class": "hook", "module": "src/battle_util", "changed_instructions": 0, "total_instructions": 9, "hooks": ["new content at 0x89CCB0"]},
           "GetMoveTarget2": {"class": "hook", "module": "src/battle_util", "changed_instructions": 0, "total_instructions": 9, "hooks": ["new content at 0x1"]},
           "Q": {"class": "constant", "module": "src/m", "changed_instructions": 1, "total_instructions": 9, "hooks": []}}
    monkeypatch.setattr(audit.classify, "classify", lambda b, h, m: cls)
    monkeypatch.setattr(audit.classify, "clusters", lambda b, h, m, c: [])
    st = {r["function"]: r["status"] for r in audit.audit(b"", b"", "")["rows"]}
    assert st == {"GetMoveTarget": "handled", "GetMoveTarget2": "review", "Q": "carried", "StartNewGameScene": "handled"}


def test_ash_status_specials_recognised():
    import os
    from upc import native
    path = "/home/claude/rom/ashgray-bugfix.gba"
    if not os.path.exists(path):
        import pytest
        pytest.skip("hack ROM not available")

    class R:
        data = open(path, "rb").read()

    assert native.special_helper(R, 99) == "UpcAshGetStatus"
    assert native.special_helper(R, 100) == "UpcAshSetStatus"
