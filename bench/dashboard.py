#!/usr/bin/env python3
"""Página interactiva de resultados de PQC-Bench TLS 1.3.

Lee lo mismo que analytics_plotter.py (manifiestos VALID_RUN, CSV crudos,
réplicas del mismo campaign_group y las pruebas de stats_tests.py) y escribe
un único HTML autocontenido: los datos van incrustados y no se carga nada de
Internet, así que se abre con doble clic y funciona sin conexión.

Es un complemento para explorar y exponer los resultados; las figuras del
artículo siguen siendo las de analytics_plotter.py.

Uso:
    python bench/dashboard.py                       # -> output/dashboard.html
    python bench/dashboard.py --input-dir /tmp/mock --output /tmp/mock/dashboard.html
"""

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import config
import load_runner
import stats_tests

TEMPLATE = Path(__file__).resolve().parent / "dashboard_template.html"
DATA_PLACEHOLDER = "/*__PQC_DATA__*/null"

SCENARIO_NAMES = {
    "SCN_01_LAN_IDEAL": "Red perfecta (LAN)",
    "SCN_02_4G_TYPICAL": "4G típico (Perú)",
    "SCN_03_MOBILE_HOSTILE": "Red móvil mala",
    "SCN_04_MTU_RESTRICTED": "VPN (MTU 1280)",
    "SCN_05_MTU_CONTROL": "Control (MTU 1500)",
}


def _clean(value):
    """NaN/inf -> None para que el JSON sea válido."""
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if hasattr(value, "item"):  # escalares de numpy
        return _clean(value.item())
    return value


def _load_manifests(base):
    manifests = {}
    for path in sorted((base / "manifests").glob("EXP_*_manifest.json")):
        m = json.loads(path.read_text(encoding="utf-8"))
        if m.get("run_status") == "VALID_RUN":
            manifests[m["experiment_id"]] = m
    return manifests


def _campaign_info(base):
    try:
        return json.loads((base / "campaign.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _experiment_entry(m, raw):
    """Resumen de un experimento + latencias OK ordenadas para la distribución."""
    ok = raw[raw["connection_status"] == "HANDSHAKE_OK"]["handshake_time_ms"].astype(float) if raw is not None else []
    counts = m.get("status_counts", {})
    vol = m.get("handshake_volume", {})
    mm = m["metrics_ms"]
    return {
        "experiment_id": m["experiment_id"],
        "scenario_id": m["scenario_id"],
        "protocol_mode": m["protocol_mode"],
        "p50": mm.get("p50_median"), "p95": mm.get("p95"), "p99": mm.get("p99"),
        "mean": mm.get("mean"), "std": mm.get("std_dev"),
        "total": m.get("total_attempts"), "ok": m.get("successful_handshakes"),
        "timeouts": counts.get("TIMEOUT", 0), "resets": counts.get("TCP_RESET", 0),
        "bytes": vol.get("tls_bytes_total_mean"), "segments": vol.get("tcp_packets_mean"),
        "cv": m.get("iteration_p50_variability", {}).get("cv_pct"),
        "per_iteration": [p.get("p50_median") for p in m.get("per_iteration", [])],
        "latencies": sorted(round(float(v), 2) for v in ok),
    }


def build_data(input_dir=None):
    cfg = config.load_scenarios_config()
    paths = config.output_paths(input_dir)
    base = paths["base"]
    manifests = _load_manifests(base)
    if not manifests:
        raise SystemExit(f"[dashboard] No hay manifiestos VALID_RUN en {paths['manifests']}")

    raws = {}
    for exp_id in manifests:
        raw_path = paths["raw"] / f"{exp_id}_raw.csv"
        if raw_path.exists():
            raws[exp_id] = pd.read_csv(raw_path)
    raw_df = pd.concat(raws.values(), ignore_index=True) if raws else pd.DataFrame(columns=config.RAW_COLUMNS)

    present = {m["scenario_id"] for m in manifests.values()}
    order = [s for s in config.SCENARIOS + config.CONTROL_SCENARIOS if s in present]

    tests = []
    for row in stats_tests.compare_scenarios(raw_df, order).to_dict("records"):
        tests.append({
            "scenario_id": row["scenario_id"],
            "mw_p_holm": _clean(row["mw_p_holm"]),
            "latency_significant": bool(row["latencia_significativa"]),
            "r_rb": _clean(row["r_rb"]),
            "effect": stats_tests.effect_label(row["r_rb"]),
            "ci_p50": [_clean(row["dl_p50_ci_low"]), _clean(row["dl_p50_ci_high"])],
            "ci_p95": [_clean(row["dl_p95_ci_low"]), _clean(row["dl_p95_ci_high"])],
            "fails_classic": int(row["fallos_clasico"]), "fails_hybrid": int(row["fallos_hibrido"]),
            "fisher_p_holm": _clean(row["fisher_p_holm"]),
            "fails_significant": bool(row["fallos_significativos"]),
        })

    # Estabilidad: ΔL(p50) y p50 de cada campaña del mismo grupo (principal + réplicas).
    info = _campaign_info(base)
    campaigns = [base]
    if info:
        campaigns += sorted(d for d in (base / "replicas").glob("R*")
                            if d.is_dir() and (_campaign_info(d) or {}).get("campaign_group") == info.get("campaign_group"))
    stability = {}
    for k, d in enumerate(campaigns, start=1):
        ms = manifests if k == 1 else _load_manifests(d)
        for scn in order:
            c = next((m for m in ms.values() if m["scenario_id"] == scn and m["protocol_mode"] == "CLASSIC"), None)
            h = next((m for m in ms.values() if m["scenario_id"] == scn and m["protocol_mode"] == "PQC_HYBRID"), None)
            if c and h:
                stability.setdefault(scn, []).append({
                    "campaign": k,
                    "p50_classic": c["metrics_ms"]["p50_median"],
                    "p50_hybrid": h["metrics_ms"]["p50_median"],
                })

    first = next(iter(manifests.values()))
    env = first.get("environment", {})
    envs = [m.get("environment", {}) for m in manifests.values()]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data_source": "MOCK" if any(m.get("data_source") == "MOCK" for m in manifests.values()) else "TESTBED",
        "measured_at": first.get("started_at"),
        "campaign": {"group": info.get("campaign_group") if info else None, "count": len(campaigns) if info else 1},
        "parameters": {
            "concurrency": first.get("concurrency_level"),
            "iterations": first.get("parameters", {}).get("iterations", config.ITERATIONS_PER_EXPERIMENT),
            "timeout_ms": first.get("parameters", {}).get("handshake_timeout_ms", config.HANDSHAKE_TIMEOUT_MS),
        },
        "environment": {k: env.get(k) for k in (
            "cpu_model", "logical_cpus_host", "client_cpuset", "server_cpuset", "mem_total_mb", "kernel",
            "client_openssl", "on_ac_power", "cpu_governor", "cpu_energy_preference")} | {
            # Basta con que un experimento se haya medido así para avisar.
            "on_battery": any(e.get("on_ac_power") is False for e in envs),
            "power_saving": any(load_runner.power_saving(e) for e in envs),
        },
        "scenarios": [{
            "id": s,
            "name": SCENARIO_NAMES.get(s, s),
            "description": cfg["scenarios"][s].get("description", ""),
            "delay_ms": cfg["scenarios"][s]["delay_ms"],
            "loss_pct": cfg["scenarios"][s]["loss_pct"],
            "mtu_bytes": cfg["scenarios"][s]["mtu_bytes"],
            "control": s in config.CONTROL_SCENARIOS,
        } for s in order],
        "experiments": {e: _experiment_entry(m, raws.get(e)) for e, m in manifests.items()},
        "tests": tests,
        "stability": stability,
    }


def render(data, template=TEMPLATE):
    html = Path(template).read_text(encoding="utf-8")
    if DATA_PLACEHOLDER not in html:
        raise SystemExit(f"[dashboard] La plantilla no contiene {DATA_PLACEHOLDER}")
    # "</" escapado para que ningún texto de los datos pueda cerrar la etiqueta <script>.
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=_clean).replace("</", "<\\/")
    return html.replace(DATA_PLACEHOLDER, payload)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Genera la página interactiva de resultados.")
    parser.add_argument("--input-dir", help="directorio con raw/ y manifests/ (por defecto ./output)")
    parser.add_argument("--output", help="ruta del HTML (por defecto <input-dir>/dashboard.html)")
    args = parser.parse_args(argv)

    data = build_data(args.input_dir)
    out = Path(args.output) if args.output else config.output_paths(args.input_dir)["base"] / "dashboard.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(data), encoding="utf-8")
    print(f"[dashboard] {out} ({len(data['experiments'])} experimentos, {data['campaign']['count']} campaña(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
