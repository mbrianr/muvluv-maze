"""CLI de muvluv-auto.

  python run.py --help
  python run.py --dry-run              # muestra la decisión del estado actual
  python run.py --runs 1               # una corrida real
  python run.py --once                 # una corrida y para en el tune-up
  python run.py --driver adb --dry-run # camino B: qué ve en pantalla
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import config as cfg_mod  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run.py",
        description="Automatiza el laberinto de Muv-Luv Girls Garden X (EROLABS).",
    )
    parser.add_argument("--driver", choices=["api", "adb"], help="api = API (por defecto), adb = pantalla")
    parser.add_argument("--area", type=int, help="zona del laberinto")
    parser.add_argument("--runs", type=int, help="cuántas corridas seguidas")
    parser.add_argument("--heal", type=int, dest="heal_below", help="umbral de vida para buscar cura, en por ciento")
    parser.add_argument("--once", action="store_true", help="una corrida y parar en el tune-up")
    parser.add_argument("--until-max", action="store_true", help="repetir hasta que el tune-up esté al máximo")
    parser.add_argument("--dry-run", action="store_true", help="no envía nada, solo muestra la decisión")
    parser.add_argument("--tuneup", action="store_true", help="solo comprar el tune-up pendiente")
    parser.add_argument("--config", help="ruta de config.yaml")
    parser.add_argument("--local", help="ruta de config.local.yaml")
    parser.add_argument("--verbose", action="store_true", help="detalle de cada puntaje")
    parser.add_argument("--driver-info", action="store_true", help="solo probar la conexión y salir")
    parser.add_argument("--version", action="store_true", help="muestra la versión y sale")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    from core import update as update_mod

    if args.version:
        print(f"MuvLuvAuto {update_mod.VERSION}")
        return 0
    cfg = cfg_mod.load(args.config, args.local)

    driver_name = args.driver or cfg_mod.get(cfg, "run.driver", "api")
    area = args.area if args.area is not None else int(cfg_mod.get(cfg, "run.area", 10))
    runs = args.runs if args.runs is not None else int(cfg_mod.get(cfg, "run.runs", 1))
    heal_below = args.heal_below if args.heal_below is not None else int(cfg_mod.get(cfg, "run.heal_below", 70))
    dry_run = bool(args.dry_run or cfg_mod.get(cfg, "run.dry_run", False))
    stop_at_tuneup = bool(args.once or cfg_mod.get(cfg, "run.stop_at_tuneup", False))
    max_commands = int(cfg_mod.get(cfg, "run.max_commands", 120))

    from core.log import Log

    log = Log(verbose=args.verbose)
    log.info(f"config: {cfg_mod.get(cfg, 'run', {})}")

    if driver_name == "adb":
        from drivers.adb_flow import AdbFlow

        flow = AdbFlow(
            cfg_mod.get(cfg, "adb", {}) or {},
            log,
            relic_pick=int(cfg_mod.get(cfg, "adb.relic_pick", 1)),
            helper_type=int(cfg_mod.get(cfg, "adb.helper_type", 2)),
            buy_tuneup=bool(cfg_mod.get(cfg, "adb.tuneup_buy", True)),
            target_area=int(cfg_mod.get(cfg, "adb.target_area", 0) or 0),
            tuneup_items=cfg_mod.get(cfg, "tuneup.items", {}) or {},
        )
        log.info(f"conductor: adb {flow.adb.serial} ({flow.adb.package})")
        if args.driver_info:
            log.info(flow.adb.connect())
            log.info(flow.adb.devices())
            return 0
        try:
            reason = flow.run(
                dry_run=dry_run,
                max_steps=max_commands,
                heal_below=heal_below,
                area=int(cfg_mod.get(cfg, "adb.target_area", 0) or 0),
            )
        except KeyboardInterrupt:
            log.warn("parado por el usuario")
            return 130
        log.info(f"fin: {reason}")
        return 0 if reason.startswith("dry-run") else 1

    from drivers.api_driver import ApiDriver
    from core.engine import Engine

    headers = cfg_mod.get(cfg, "api.headers", {}) or {}
    if not headers:
        log.error("no hay token: corre 'python tools/grab_token.py' o llena api.headers en config.local.yaml")
        return 2
    driver = ApiDriver(
        base_url=cfg_mod.get(cfg, "api.base_url", "https://www.liminalprotocol.com"),
        headers=headers,
        party_id=cfg_mod.get(cfg, "api.party_id"),
        timeout=float(cfg_mod.get(cfg, "api.timeout", 25)),
        user_agent=str(cfg_mod.get(cfg, "api.user_agent", "MuvLuvAuto/0.1")),
        delay=(
            float(cfg_mod.get(cfg, "api.delay_min", 0.85)),
            float(cfg_mod.get(cfg, "api.delay_max", 1.4)),
        ),
    )
    log.info(f"conductor: {driver.describe()}")

    if args.driver_info:
        try:
            state = driver.get_state()
        except Exception as exc:  # noqa: BLE001 - solo diagnóstico
            log.error(str(exc))
            return 1
        log.info("token válido" if state is not None else "respuesta vacía")
        return 0

    engine = Engine(
        driver,
        log,
        heal_below=heal_below,
        max_commands=max_commands,
        dry_run=dry_run,
        avoid_risky_only=bool(cfg_mod.get(cfg, "relics.avoid_risky_only", True)),
    )

    try:
        if args.tuneup:
            engine.run_tuneup_only()
        else:
            engine.run_maze(
                area=area,
                runs=runs,
                stop_at_tuneup=stop_at_tuneup,
                until_max=bool(args.until_max),
            )
    except KeyboardInterrupt:
        log.warn("parado por el usuario")
        return 130
    except Exception as exc:  # noqa: BLE001 - el usuario necesita ver el motivo
        log.error(str(exc))
        return 1
    finally:
        log.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
