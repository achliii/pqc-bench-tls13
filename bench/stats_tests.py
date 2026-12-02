"""Pruebas de significancia para contrastar la hipótesis (Sección 1.2 del artículo).

Para cada escenario se compara Híbrido frente a Clásico con:

  * Mann-Whitney U (bilateral) sobre las latencias HANDSHAKE_OK: ¿una distribución
    tiende a valores mayores que la otra? No asume normalidad, adecuado para
    latencias con colas largas.
  * Correlación biserial por rangos (r_rb): tamaño del efecto de Mann-Whitney,
    de -1 a 1; positivo = el híbrido tiende a ser más lento.
  * Intervalo de confianza bootstrap (95 %, percentil) de ΔL para p50 y p95.
  * Prueba exacta de Fisher (bilateral) sobre las conexiones fallidas.
  * Corrección de Holm-Bonferroni sobre los escenarios evaluados, por familia de pruebas.

Se implementa sin SciPy para no añadir dependencias; tests/test_stats.py
verifica los resultados contra SciPy cuando está instalada.
"""

import math

import numpy as np
import pandas as pd

ALPHA = 0.05
BOOTSTRAP_RESAMPLES = 5000
BOOTSTRAP_SEED = 2026


def mann_whitney_u(x, y):
    """Mann-Whitney U bilateral, aproximación normal con corrección por empates y continuidad.

    Devuelve (U de x, p-valor, r_rb). r_rb > 0 significa que x tiende a ser mayor que y.
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    n1, n2 = len(x), len(y)
    if n1 == 0 or n2 == 0:
        return None, None, None
    ranks = pd.Series(np.concatenate([x, y])).rank(method="average").to_numpy()
    u1 = ranks[:n1].sum() - n1 * (n1 + 1) / 2.0
    n = n1 + n2
    _, ties = np.unique(np.concatenate([x, y]), return_counts=True)
    tie_term = float(((ties ** 3) - ties).sum()) / (n * (n - 1)) if n > 1 else 0.0
    sigma = math.sqrt(n1 * n2 / 12.0 * ((n + 1) - tie_term))
    mu = n1 * n2 / 2.0
    if sigma == 0:
        p = 1.0
    else:
        z = (abs(u1 - mu) - 0.5) / sigma
        p = min(1.0, math.erfc(max(z, 0.0) / math.sqrt(2.0)))
    r_rb = 2.0 * u1 / (n1 * n2) - 1.0
    return u1, p, r_rb


def _log_hypergeom(k, row1, col1, total):
    def lcomb(a, b):
        return math.lgamma(a + 1) - math.lgamma(b + 1) - math.lgamma(a - b + 1)
    return lcomb(col1, k) + lcomb(total - col1, row1 - k) - lcomb(total, row1)


def fisher_exact(a, b, c, d):
    """Prueba exacta de Fisher bilateral para la tabla [[a, b], [c, d]]."""
    row1, col1, total = a + b, a + c, a + b + c + d
    lo, hi = max(0, row1 + col1 - total), min(row1, col1)
    log_obs = _log_hypergeom(a, row1, col1, total)
    p = 0.0
    for k in range(lo, hi + 1):
        lp = _log_hypergeom(k, row1, col1, total)
        if lp <= log_obs + 1e-7:
            p += math.exp(lp)
    return min(1.0, p)


def holm(pvalues):
    """Ajuste de Holm-Bonferroni; conserva el orden de entrada (None se ignora)."""
    idx = [i for i, p in enumerate(pvalues) if p is not None]
    order = sorted(idx, key=lambda i: pvalues[i])
    adjusted = [None] * len(pvalues)
    running = 0.0
    m = len(order)
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


def bootstrap_delta_ci(classic, hybrid, q, resamples=BOOTSTRAP_RESAMPLES, seed=BOOTSTRAP_SEED):
    """IC 95 % (percentil) de ΔL = (Pq híbrido − Pq clásico) / Pq clásico × 100."""
    classic = np.asarray(classic, dtype=float)
    hybrid = np.asarray(hybrid, dtype=float)
    if len(classic) == 0 or len(hybrid) == 0:
        return None, None
    rng = np.random.default_rng(seed)
    c = np.percentile(rng.choice(classic, (resamples, len(classic)), replace=True), q, axis=1)
    h = np.percentile(rng.choice(hybrid, (resamples, len(hybrid)), replace=True), q, axis=1)
    deltas = (h - c) / c * 100.0
    return float(np.percentile(deltas, 2.5)), float(np.percentile(deltas, 97.5))


def compare_scenarios(raw_df, scenarios):
    """Devuelve un DataFrame con una fila por escenario y todas las pruebas."""
    rows = []
    for scn in scenarios:
        sub = raw_df[raw_df["scenario_id"] == scn]
        groups = {p: sub[sub["protocol_mode"] == p] for p in ("CLASSIC", "PQC_HYBRID")}
        if any(g.empty for g in groups.values()):
            continue
        lat = {p: g.loc[g["connection_status"] == "HANDSHAKE_OK", "handshake_time_ms"].astype(float).to_numpy()
               for p, g in groups.items()}
        fails = {p: int((g["connection_status"] != "HANDSHAKE_OK").sum()) for p, g in groups.items()}
        totals = {p: len(g) for p, g in groups.items()}

        _, p_mw, r_rb = mann_whitney_u(lat["PQC_HYBRID"], lat["CLASSIC"])
        ci50 = bootstrap_delta_ci(lat["CLASSIC"], lat["PQC_HYBRID"], 50)
        ci95 = bootstrap_delta_ci(lat["CLASSIC"], lat["PQC_HYBRID"], 95)
        p_fisher = fisher_exact(fails["PQC_HYBRID"], totals["PQC_HYBRID"] - fails["PQC_HYBRID"],
                                fails["CLASSIC"], totals["CLASSIC"] - fails["CLASSIC"])
        rows.append({
            "scenario_id": scn,
            "n_ok_clasico": len(lat["CLASSIC"]),
            "n_ok_hibrido": len(lat["PQC_HYBRID"]),
            "mw_p": p_mw,
            "r_rb": r_rb,
            "dl_p50_ci_low": ci50[0], "dl_p50_ci_high": ci50[1],
            "dl_p95_ci_low": ci95[0], "dl_p95_ci_high": ci95[1],
            "fallos_clasico": fails["CLASSIC"], "fallos_hibrido": fails["PQC_HYBRID"],
            "fisher_p": p_fisher,
        })
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["mw_p_holm"] = holm(df["mw_p"].tolist())
    df["fisher_p_holm"] = holm(df["fisher_p"].tolist())
    df["latencia_significativa"] = df["mw_p_holm"] < ALPHA
    df["fallos_significativos"] = df["fisher_p_holm"] < ALPHA
    return df


def effect_label(r_rb):
    """Etiqueta del tamaño del efecto (umbrales usuales para r_rb: 0.1 / 0.3 / 0.5)."""
    if r_rb is None or (isinstance(r_rb, float) and math.isnan(r_rb)):
        return "—"
    a = abs(r_rb)
    if a < 0.1:
        return "despreciable"
    if a < 0.3:
        return "pequeño"
    if a < 0.5:
        return "mediano"
    return "grande"
