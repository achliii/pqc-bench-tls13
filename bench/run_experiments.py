#!/usr/bin/env python3
"""Orquesta la campaña completa dentro de pqc-client-orchestrator.

Para cada experimento aplica el flujo obligatorio del contrato 01:

    network_shaper.py --exp EXP_XX  -> network_state.json READY
    load_runner.py    --exp EXP_XX  -> EXP_XX_raw.csv + EXP_XX_manifest.json

Si cualquier paso termina en INVALID_ENV la campaña se detiene (fail-fast).
Al final restaura la red y, con --plot, genera las figuras y la página
interactiva (output/dashboard.html).

Réplicas (--replicas N): la campaña completa se repite N veces, alternando el
orden Clásico/Híbrido en cada réplica (contrabalanceo). La primera
escribe en ./output (la que usan las figuras y pruebas estadísticas, según el
contrato) y las demás en ./output/replicas/R02 ... RNN. Todas comparten un
campaign_group en campaign.json; analytics_plotter.py usa ese identificador
para medir la estabilidad entre campañas e ignora réplicas de grupos antiguos.

Uso:
    python bench/run_experiments.py                       # EXP_01..EXP_08
    python bench/run_experiments.py --replicas 3 --plot   # 3 campañas + figuras
    python bench/run_experiments.py --with-control        # añade EXP_09/EXP_10
    python bench/run_experiments.py --exp EXP_05 EXP_06
"""

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import config
import load_runner
import network_shaper

BENCH_DIR = Path(__file__).resolve().parent
REPLICA_PAUSE_S = 5.0


def _chown_output(output_dir):
    """Devuelve ./output al usuario del host (el contenedor corre como root)."""
    uid, gid = int(os.environ.get("HOST_UID", "0")), int(os.environ.get("HOST_GID", "0"))
    if uid == 0 or os.geteuid() != 0:
        return
    base = config.output_paths(output_dir)["base"]
    for path in [base, *base.rglob("*")]:
        try:
            os.chown(path, uid, gid)
        except OSError:
            pass


def _warn_if_busy():
    """Avisa si el equipo ya está ocupado: la carga ajena distorsiona la latencia."""
    try:
        load1 = os.getloadavg()[0]
    except OSError:
        return
    cpus = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count()
    if load1 > (os.cpu_count() or 1) * 0.5:
        print(f"[campaña] AVISO: carga del equipo alta (load1={load1:.2f} con {os.cpu_count()} CPU lógicas; "
              f"este contenedor usa {cpus}). Cierre otras aplicaciones para medir con menos ruido.")
    power = load_runner.power_state()
    if power["on_ac_power"] is False:
        print("[campaña] AVISO: el equipo funciona con batería; la CPU baja su frecuencia y la latencia "
              "varía más. Para la campaña final conecte el cargador.")
    if load_runner.power_saving(power):
        print(f"[campaña] AVISO: política de CPU '{power['cpu_governor']}/{power['cpu_energy_preference']}'. "
              "Para la campaña final use el perfil de energía 'Rendimiento'.")


def counterbalanced(cfg, exp_ids, replica):
    """En réplicas pares invierte el orden Clásico/Híbrido dentro de cada escenario.

    Así la deriva del equipo (temperatura, frecuencia de la CPU) no favorece
    siempre al protocolo que se mide primero.
    """
    if replica % 2 == 1:
        return list(exp_ids)
    groups = {}
    for exp_id in exp_ids:
        groups.setdefault(config.get_experiment(cfg, exp_id)["scenario_id"], []).append(exp_id)
    return [e for scn_ids in groups.values() for e in reversed(scn_ids)]


def run_campaign(cfg, exp_ids, output_dir, extra, campaign_info):
    """Ejecuta una campaña completa en output_dir. Devuelve el código de salida."""
    out_args = ["--output-dir", str(output_dir)] if output_dir else []
    paths = config.output_paths(output_dir)
    paths["base"].mkdir(parents=True, exist_ok=True)
    (paths["base"] / "campaign.json").write_text(json.dumps(campaign_info, indent=2) + "\n", encoding="utf-8")
    for n, exp_id in enumerate(exp_ids, start=1):
        print(f"\n===== [{n}/{len(exp_ids)}] {exp_id} =====")
        exp = config.get_experiment(cfg, exp_id)
        try:
            state = network_shaper.apply_scenario(exp["scenario_id"], cfg, exp_id, output_dir)
        except network_shaper.ShaperError as exc:
            print(f"[shaper] INVALID_ENV: {exc}", file=sys.stderr)
            return 2
        print(f"[shaper] {exp['scenario_id']} READY (delay={state['applied_delay_ms']} ms, "
              f"loss={state['applied_loss_pct']} %, mtu={state['applied_mtu']})")
        rc = subprocess.call([sys.executable, str(BENCH_DIR / "load_runner.py"), "--exp", exp_id,
                              *out_args, *extra])
        if rc != 0:
            print(f"[campaña] {exp_id} terminó con código {rc}; se detiene la campaña.", file=sys.stderr)
            return rc
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Ejecuta la campaña de experimentos de PQC-Bench.")
    parser.add_argument("--exp", nargs="+", help="experimentos a ejecutar (por defecto EXP_01..EXP_08)")
    parser.add_argument("--with-control", action="store_true",
                        help="añade el escenario de control SCN_05 (EXP_09/EXP_10)")
    parser.add_argument("--replicas", type=int, default=1, help="número de campañas completas (por defecto 1)")
    parser.add_argument("--output-dir", help="directorio de salida (por defecto ./output)")
    parser.add_argument("--plot", action="store_true", help="ejecutar analytics_plotter.py al terminar")
    parser.add_argument("runner_args", nargs=argparse.REMAINDER,
                        help="tras `--`, argumentos extra para load_runner.py (p. ej. -- --concurrency 10)")
    args = parser.parse_args(argv)

    try:
        cfg = config.load_scenarios_config()
        exp_ids = args.exp or config.default_experiment_ids(cfg, args.with_control)
        for exp_id in exp_ids:
            config.get_experiment(cfg, exp_id)
        if args.replicas < 1:
            raise config.ConfigError("--replicas debe ser >= 1")
    except config.ConfigError as exc:
        print(f"[campaña] INVALID_ENV: {exc}", file=sys.stderr)
        return 2

    extra = [a for a in args.runner_args if a != "--"]
    base = config.output_paths(args.output_dir)["base"]
    group = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    _warn_if_busy()
    t0 = time.monotonic()
    status = 0
    try:
        for k in range(1, args.replicas + 1):
            out_dir = args.output_dir if k == 1 else base / "replicas" / f"R{k:02d}"
            if args.replicas > 1:
                print(f"\n########## Campaña {k}/{args.replicas} -> {config.output_paths(out_dir)['base']} ##########")
            order = counterbalanced(cfg, exp_ids, k)
            info = {"campaign_group": group, "replica": k, "replicas_total": args.replicas,
                    "experiments": order, "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "power": load_runner.power_state()}
            status = run_campaign(cfg, order, out_dir, extra, info)
            if status != 0:
                break
            if k < args.replicas:
                time.sleep(REPLICA_PAUSE_S)
    except KeyboardInterrupt:
        print("\n[campaña] Interrumpida por el usuario.", file=sys.stderr)
        status = 130
    finally:
        network_shaper.reset(cfg, args.output_dir)
        print("[shaper] Red restaurada (sin netem, MTU 1500).")

    if status == 0 and args.plot:
        in_args = ["--input-dir", args.output_dir] if args.output_dir else []
        status = subprocess.call([sys.executable, str(BENCH_DIR / "analytics_plotter.py"), *in_args])
        if status == 0:
            status = subprocess.call([sys.executable, str(BENCH_DIR / "dashboard.py"), *in_args])
    _chown_output(args.output_dir)
    print(f"\n[campaña] Fin en {time.monotonic() - t0:.0f} s (código {status}).")
    return status


if __name__ == "__main__":
    sys.exit(main())
