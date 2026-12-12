from lab.canary import StickyRouter


def test_sticky_across_ramp_and_reassignment():
    router = StickyRouter()
    sid = next(str(n) for n in range(1000) if 5 <= router.bucket(str(n)) < 25)
    for percent in (5, 25, 50):
        router.set_percent(percent)
        assert router.assign(sid) == "stable"
        new = f"new-{percent}"
        assert router.assign(new) == ("canary" if router.bucket(new) < percent else "stable")
    router.end_session(sid)
    assert router.assign(sid) == "canary"
    router.set_percent(0)
    assert router.assign(sid) == "canary"
    assert router.assign("fresh") == "stable"


def test_abort_drains_only_open_canaries_in_order():
    router = StickyRouter()
    assert router.assign("old") == "stable"
    router.set_percent(100)
    for sid in ("z", "a", "closed"):
        assert router.assign(sid) == "canary"
    router.end_session("closed")
    assert router.abort() == ["a", "z"]
    assert router.aborted and router.canary_percent == 0
    assert router.assign("z") == "canary"
    router.set_percent(100)
    assert router.assign("fresh") == "stable"
    router.end_session("a")
    assert router.abort() == ["z"]
