"""MuseTalk's tqdm loops are swapped for a reporter so lip sync shows per-frame progress."""

from app.repo.lipsync_musetalk import _counted


def test_counted_reports_each_phase_forward_only():
    seen = []
    tqdm = _counted(lambda f, d: seen.append((round(f, 3), d)),
                    [(0.05, 0.1, "reading frame"), (0.1, 0.45, "face landmarks, frame")])
    assert list(tqdm(["a", "b"])) == ["a", "b"]
    assert list(tqdm(range(4))) == [0, 1, 2, 3]
    assert seen[0] == (0.075, "reading frame 1/2")
    assert seen[-1] == (0.45, "face landmarks, frame 4/4")
    fractions = [f for f, _ in seen]
    assert fractions == sorted(fractions)
