import numpy as np
import pandas as pd
import pytest

import load_runner
import stats_tests

scipy_stats = pytest.importorskip("scipy.stats")


def _sample(seed, loc, n=400):
    rng = np.random.default_rng(seed)
    return np.round(rng.lognormal(np.log(loc), 0.3, n), 2)  # redondeo => empates, como en el CSV


def test_mann_whitney_matches_scipy():
    x, y = _sample(1, 110), _sample(2, 100)
    u, p, r = stats_tests.mann_whitney_u(x, y)
    ref = scipy_stats.mannwhitneyu(x, y, alternative="two-sided", method="asymptotic", use_continuity=True)
    assert u == pytest.approx(ref.statistic)
    assert p == pytest.approx(ref.pvalue, rel=1e-6)
    assert r > 0  # x tiende a ser mayor


def test_fisher_matches_scipy():
    for table in ([[3, 497], [0, 500]], [[14, 486], [4, 496]], [[0, 500], [0, 500]]):
        (a, b), (c, d) = table
        assert stats_tests.fisher_exact(a, b, c, d) == pytest.approx(scipy_stats.fisher_exact(table)[1], rel=1e-6)


def test_holm():
    assert stats_tests.holm([0.01, 0.04, 0.03, None]) == [0.03, 0.06, 0.06, None]


def test_bootstrap_ci_contains_true_shift():
    c, h = _sample(3, 100, 500), _sample(4, 120, 500)
    lo, hi = stats_tests.bootstrap_delta_ci(c, h, 50, resamples=1000)
    assert lo < 20 < hi


def test_compare_scenarios_flags_real_difference():
    rows = []
    for proto, loc in (("CLASSIC", 100), ("PQC_HYBRID", 130)):
        for v in _sample(5 if proto == "CLASSIC" else 6, loc, 500):
            rows.append({"scenario_id": "SCN_X", "protocol_mode": proto,
                         "connection_status": "HANDSHAKE_OK", "handshake_time_ms": v})
    res = stats_tests.compare_scenarios(pd.DataFrame(rows), ["SCN_X"])
    assert bool(res.loc[0, "latencia_significativa"]) and not bool(res.loc[0, "fallos_significativos"])


def test_summary_reports_iteration_variability():
    rows = []
    for it, base in ((1, 10.0), (2, 20.0)):
        for v in (base, base + 1, base + 2):
            rows.append({"iteration": it, "connection_status": "HANDSHAKE_OK", "handshake_time_ms": v,
                         "tcp_packets_estimated": 9, "tcp_connect_ms": 1, "tls_bytes_sent": 1,
                         "tls_bytes_received": 1, "tcp_retransmissions": 0})
    s = load_runner.summarize(rows)
    assert [p["p50_median"] for p in s["per_iteration"]] == [11.0, 21.0]
    assert s["iteration_p50_variability"]["min"] == 11.0 and s["iteration_p50_variability"]["max"] == 21.0
