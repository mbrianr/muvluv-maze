"""Camino A: hablar con la API del juego.

El servidor responde msgpack; si el cuerpo viene comprimido, son trozos LZ4
dentro de una lista con un mapa {"type": 98} al principio. El decodificador es
puro Python a propósito: no hace falta ninguna librería nativa.
"""

from __future__ import annotations

import time
import urllib.error
import urllib.request
import uuid

import msgpack

from core import payloads as P
from core.models import Decision, MazeState
from drivers.base import Driver, DriverError

ENDPOINT_STATE = "/api/maze/1"
ENDPOINT_START = "/api/maze/1/start"
ENDPOINT_COMMAND = "/api/maze/1/command"


def lz4_decompress(src: bytes) -> bytes:
    """Descompresor LZ4 en bloque, sin dependencias."""
    dst = bytearray(max(len(src) * 4, 65536))
    s = 0
    d = 0
    while s < len(src):
        token = src[s]
        s += 1
        literals = token >> 4
        if literals == 15:
            while True:
                extra = src[s]
                s += 1
                literals += extra
                if extra != 255:
                    break
        if d + literals > len(dst):
            dst.extend(b"\x00" * max(len(dst), d + literals))
        dst[d : d + literals] = src[s : s + literals]
        d += literals
        s += literals
        if s >= len(src):
            break
        offset = src[s] | (src[s + 1] << 8)
        s += 2
        length = (token & 0x0F) + 4
        if length == 19:
            while True:
                extra = src[s]
                s += 1
                length += extra
                if extra != 255:
                    break
        ref = d - offset
        if d + length > len(dst):
            dst.extend(b"\x00" * max(len(dst), d + length))
        for _ in range(length):
            dst[d] = dst[ref]
            d += 1
            ref += 1
    return bytes(dst[:d])


def decode_payload(buf: bytes):
    """msgpack, con trozos LZ4 si el juego comprimió la respuesta."""
    raw = bytes(buf)
    if not raw:
        return None
    if raw[0] == 144:  # mapa de 16 campos: se quita la cabecera
        raw = raw[1:]
    outer = msgpack.unpackb(raw, raw=False, strict_map_key=False)
    if isinstance(outer, list) and outer:
        head = outer[0]
        compressed = (isinstance(head, dict) and head.get("type") == 98) or (
            isinstance(head, list) and head and head[0] == "type"
        )
        if compressed:
            merged = b"".join(lz4_decompress(bytes(chunk)) for chunk in outer[1:])
            return msgpack.unpackb(merged, raw=False, strict_map_key=False)
    return outer


class ApiDriver(Driver):
    name = "api"
    can_start = True

    def __init__(
        self,
        base_url: str,
        headers: dict | None = None,
        party_id=None,
        timeout: float = 25,
        user_agent: str = "MuvLuvAuto/0.1",
        delay: tuple[float, float] = (0.85, 1.4),
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.headers = dict(headers or {})
        self.party_id = party_id
        self.timeout = timeout
        self.user_agent = user_agent
        self.delay = delay
        self.last_error_body = b""

    # -- HTTP ---------------------------------------------------------------
    def _post(self, endpoint: str, payload) -> tuple[int, bool, object]:
        body = b"" if payload is None else msgpack.packb(payload, use_bin_type=True)

        headers = {
            "Content-Type": "application/vnd.msgpack",
            "Accept": "*/*",
            "User-Agent": self.user_agent,
            "X-Request-Id": str(uuid.uuid4()),
        }
        headers.update({k: str(v) for k, v in self.headers.items()})

        request = urllib.request.Request(
            f"{self.base_url}{endpoint}", data=body, headers=headers, method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                status = response.status
                buf = response.read()
                ok = 200 <= status < 300
        except urllib.error.HTTPError as exc:
            self.last_error_body = exc.read() or b""
            return exc.code, False, None
        except (urllib.error.URLError, TimeoutError) as exc:
            raise DriverError(f"sin conexión con el servidor: {exc}") from exc

        if not ok:
            self.last_error_body = buf
            return status, False, None
        self.last_error_body = b""
        try:
            return status, True, decode_payload(buf)
        except Exception as exc:  # decodificación rota = payload nuevo
            raise DriverError(f"no pude decodificar la respuesta de {endpoint}: {exc}") from exc

    def pause(self) -> None:
        low, high = self.delay
        if high > 0:
            time.sleep(low + (high - low) * 0.5)

    # -- Driver -------------------------------------------------------------
    def get_state(self) -> MazeState | None:
        status, ok, data = self._post(ENDPOINT_STATE, None)
        if not ok:
            raise DriverError(f"estado del laberinto: HTTP {status}", status)
        return P.parse_state(data)

    def start(self, area: int) -> MazeState | None:
        if not self.party_id:
            raise DriverError(
                "falta party_id: usa tools/grab_token.py o ponlo en config.local.yaml"
            )
        status, ok, data = self._post(ENDPOINT_START, [self.party_id, int(area)])
        if not ok:
            raise DriverError(f"no pude iniciar el área {area}: HTTP {status}", status)
        self.pause()
        return P.parse_state(data)

    def act(self, decision: Decision) -> MazeState | None:
        if not decision.api:
            raise DriverError(f"la decisión {decision.kind} no trae comando")
        status, ok, data = self._post(ENDPOINT_COMMAND, decision.api)
        if not ok:
            raise DriverError(f"comando rechazado: HTTP {status}", status)
        self.pause()
        return P.parse_state(data)

    def describe(self) -> str:
        return f"api {self.base_url}"
