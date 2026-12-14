"""Tests for Plotting.save_plot: a saved plot is never overwritten."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

from whispy.utils import plotting  # noqa: E402
from whispy.utils.plotting import Plotting  # noqa: E402


class _FixedNow:
    """A datetime stand-in whose now() is always the same second."""

    @staticmethod
    def now():
        from datetime import datetime

        return datetime(2026, 12, 14, 17, 0, 0)


def test_save_plot_same_name_same_second_keeps_every_figure(tmp_path, monkeypatch):
    monkeypatch.setattr(plotting, "datetime", _FixedNow)
    paths = []
    for i in range(3):
        fig, ax = plt.subplots()
        ax.plot([0, 1], [0, i])
        paths.append(Plotting().save_plot(fig, name="staircase", results_dir=tmp_path))
        plt.close(fig)

    assert [p.name for p in paths] == [
        "staircase_20261214_170000.png",
        "staircase_20261214_170000_2.png",
        "staircase_20261214_170000_3.png",
    ]
    assert sorted((tmp_path / "plots").iterdir()) == sorted(paths)
