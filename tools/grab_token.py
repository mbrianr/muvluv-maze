"""Saca el token de la app de EROLABS con root y lo prueba contra la API.

Uso:
  python tools/grab_token.py                # busca, prueba y guarda en config.local.yaml
  python tools/grab_token.py --check        # solo prueba lo que ya está guardado
  python tools/grab_token.py --dump-candidates   # muestra candidatos sin guardar

Antes: MuMu -> Ajustes -> Otros -> Root, y reinicia el emulador.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import config as cfg_mod  # noqa: E402
from drivers.api_driver import ENDPOINT_STATE, ApiDriver  # noqa: E402
from tools.adb import Adb  # noqa: E402

JWT_PATTERN = re.compile(r"eyJ[A-Za-z0-9_\-]{4,}\.[A-Za-z0-9_\-]{4,}\.[A-Za-z0-9_\-]{10,}")
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_\-\.=:]{24,4000}")
SKIP_HINTS = ("http://", "https://", "AndroidManifest", "com.", "unity", "Unity")


def _test(driver: ApiDriver, value: str) -> bool:
    driver.headers = dict(driver.headers or {})
    prefix = "" if value.lower().startswith("bearer ") else "Bearer "
    for header_value in (prefix + value, value):
        driver.headers = {"Authorization": header_value}
        try:
            status, ok, data = driver._post(ENDPOINT_STATE, None)
        except Exception:  # noqa: BLE001 - candidato malo
            continue
        driver.headers = {"Authorization": header_value}
        if ok and isinstance(data, list) and len(data) > 2:
            return True
    return False


def tokens_from_prefs(folder: Path) -> list[str]:
    """Lee los tokens guardados en shared_prefs (Unity PlayerPrefs)."""
    import xml.etree.ElementTree as ET

    found: list[str] = []
    prefs = folder / "shared_prefs"
    if not prefs.exists():
        return found
    ordered: list[tuple[int, str]] = []
    for path in sorted(prefs.glob("*.xml")):
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError:
            continue
        for node in root:
            name = (node.get("name") or "").upper()
            value = (node.text or "").strip()
            if not value:
                continue
            if "TOKEN" not in name:
                continue
            rank = 0 if "ACCESS" in name else 1
            ordered.append((rank, value))
    for _, value in sorted(ordered, key=lambda row: row[0]):
        if value not in found:
            found.append(value)
    return found


def candidates_from_dump(folder: Path) -> list[str]:
    """Busca cadenas con pinta de token en los archivos que copiamos de la app."""
    found: list[str] = tokens_from_prefs(folder)
    if not folder.exists():
        return found
    for path in folder.rglob("*"):
        if not path.is_file() or path.stat().st_size > 1024 * 1024:
            continue
        if path.suffix.lower() in (".so", ".png", ".jpg", ".webp", ".mp3"):
            continue
        text = path.read_bytes().decode("utf-8", "replace")
        for match in JWT_PATTERN.findall(text) or []:
            if match not in found:
                found.append(match)
        for match in TOKEN_PATTERN.findall(text):
            if any(hint in match for hint in SKIP_HINTS):
                continue
            if match not in found and len(match) >= 24:
                found.append(match)
    return found


def explain_token(value: str) -> str:
    """Lee el payload del JWT (sin verificar) y muestra fechas útiles."""
    import base64
    import json
    from datetime import datetime

    try:
        body = value.split(".")[1]
        body += "=" * (-len(body) % 4)
        data = json.loads(base64.urlsafe_b64decode(body))
    except Exception:  # noqa: BLE001 - no es un JWT
        return "no es un JWT"
    fields = []
    for key in ("sub", "user_id", "device_id", "game_id"):
        if key in data:
            fields.append(f"{key}={data[key]}")
    for key in ("iat", "exp"):
        if key in data:
            fields.append(f"{key}={datetime.fromtimestamp(data[key]):%Y-%m-%d %H:%M}")
    return " ".join(fields)


def claims_of(value: str) -> dict:
    import base64
    import json

    try:
        body = value.split(".")[1]
        body += "=" * (-len(body) % 4)
        return json.loads(base64.urlsafe_b64decode(body))
    except Exception:  # noqa: BLE001 - no es un JWT
        return {}


def save_token(path: Path, authorization: str, party_id=None) -> Path:
    import yaml

    data = {}
    if path.exists():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    api = data.setdefault("api", {})
    headers = api.setdefault("headers", {})
    headers["Authorization"] = authorization
    if party_id is not None:
        api["party_id"] = party_id
    data.setdefault("_meta", {})["token_saved_at"] = datetime.now().isoformat(timespec="seconds")
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Token de EROLABS desde la app, con root.")
    parser.add_argument("--check", action="store_true", help="solo probar el token guardado")
    parser.add_argument("--dump-candidates", action="store_true", help="mostrar candidatos y salir")
    parser.add_argument("--probe", action="store_true", help="probar los comandos de root y salir")
    parser.add_argument("--explain", action="store_true", help="explicar el primer token y la respuesta del servidor")
    parser.add_argument("--try-headers", action="store_true", help="probar combinaciones de cabeceras")
    parser.add_argument("--package", default="com.erolabs.kms.muvluvgg")
    parser.add_argument("--serial", default="127.0.0.1:16384")
    parser.add_argument("--adb", default=None, help="ruta de adb.exe")
    parser.add_argument("--out", default=str(ROOT / "config.local.yaml"))
    args = parser.parse_args(argv)

    cfg = cfg_mod.load()
    driver = ApiDriver(
        base_url=cfg_mod.get(cfg, "api.base_url", "https://www.liminalprotocol.com"),
        headers={},
        timeout=float(cfg_mod.get(cfg, "api.timeout", 25)),
    )

    if args.check:
        saved = cfg_mod.get(cfg, "api.headers", {}) or {}
        value = saved.get("Authorization") or saved.get("authorization")
        if not value:
            print("no hay token guardado en config.local.yaml")
            return 2
        status, ok, data = driver._post(ENDPOINT_STATE, None)
        print(f"HTTP {status} {'ok' if ok else 'rechazado'}")
        return 0 if ok else 1

    adb = Adb(adb_path=args.adb, serial=args.serial, package=args.package)
    print(adb.connect())
    print("pide permiso de root en el emulador (KernelSU): toca Permitir")
    if not adb.is_root() and not adb.try_root():
        print(
            "sin root. Activa MuMu -> Ajustes -> Otros -> Root, reinicia el emulador\n"
            "y vuelve a correr este script."
        )
        return 2
    print(f"root: ok (via {'superusuario' if adb.su_needed else 'adb root'})")
    if args.probe:
        for command in (
            "id",
            f"ls /data/data/{args.package}",
            "ls -ld /data/local/tmp",
            "mkdir -p /data/local/tmp/muvluv_probe",
            "ls -ld /data/local/tmp/muvluv_probe",
        ):
            print(f"$ {command}\n{adb.root_shell(command)[:400]}")
        return 0

    dump = adb.dump_app_data(args.package, ROOT / "logs" / "app_dump")
    candidates = candidates_from_dump(dump)
    print(f"archivos copiados en {dump}")
    print(f"candidatos: {len(candidates)}")
    if args.try_headers and candidates:
        token = candidates[0]
        data = claims_of(token)
        device = data.get("device_id", "")
        from datetime import datetime, timezone

        version = ""
        listing = adb.shell(f"dumpsys package {args.package} | grep versionName")
        if "versionName=" in listing:
            version = listing.split("versionName=", 1)[1].split()[0].strip()
        timewarp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        print(f"versión de la app: {version or '?'} | timewarp: {timewarp}")

        base = {
            "X-Device": device,
            "X-Platform": "erolabs",
            "X-Language": "en",
            "X-Rating": "adult",
            "x-timewarp-date": timewarp,
        }
        with_version = dict(base)
        if version:
            with_version["x-client-version"] = version
            with_version["x-assets-version"] = version
        bases = []
        for field, value in (
            ("ACCESS-TOKEN", token),
            ("Authorization", f"Bearer {token}"),
            ("X-MOBILEAPI-ACCESS-TOKEN", token),
        ):
            bases.append({field: value, **base})
            bases.append({field: value, **with_version})
        for headers in bases:
            driver.headers = headers
            status, ok, payload = driver._post(ENDPOINT_STATE, None)
            names = ",".join(sorted(headers))
            print(f"HTTP {status} ok={ok} <- {names}")
            if ok and payload is not None:
                path = Path(args.out)
                import yaml

                data = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
                data = data or {}
                data.setdefault("api", {})["headers"] = headers
                path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
                print(f"  guardado en {path}. datos: {str(payload)[:200]}")
                return 0
        return 1

    if args.explain and candidates:
        token = candidates[0]
        print(f"token: {token[:40]}... ({len(token)} caracteres)")
        print(f"datos: {explain_token(token)}")
        for header in (f"Bearer {token}", token):
            driver.headers = {"Authorization": header}
            status, ok, data = driver._post(ENDPOINT_STATE, None)
            print(f"Authorization={header[:20]}... -> HTTP {status} ok={ok} tipo={type(data).__name__}")
            body = driver.last_error_body[:300]
            if body:
                print(f"  respuesta: {body!r}")
            if data is not None:
                print(f"  datos: {str(data)[:300]}")
        if args.explain and candidates:
            print(f"otros candidatos (nombres): {[c[:20] for c in candidates[1:6]]}")
        return 0
    if args.dump_candidates:
        for value in candidates[:40]:
            print(" ", value[:60] + ("..." if len(value) > 60 else ""))
        return 0

    for value in candidates:
        if _test(driver, value):
            authorization = value if value.lower().startswith("bearer ") else f"Bearer {value}"
            path = save_token(Path(args.out), authorization)
            print(f"token válido y guardado en {path}")
            return 0

    print("ningún candidato sirvió. Alternativa: capturar con mitmproxy (ver plan).")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
