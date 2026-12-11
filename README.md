# MuvLuv Auto

Bot del laberinto (Maze Dive) de **Muv-Luv Girls Garden X** de EROLABS, jugando
en la app de Android dentro de un emulador (probado en MuMu Player 12).

Hay dos caminos:

- `api`: habla con la API del juego. Rápido, pero hoy el servidor rechaza el
  token (401) y falta averiguar las cabeceras que pide.
- `adb`: maneja el juego por pantalla. Funciona hoy. Reconoce las pantallas,
  elige la ruta, salta batallas, compra en el tune-up y repite solo.

## Qué hace el camino ADB

1. Menú del laberinto → Prepare → Explore.
2. Batallas: pulsa SKIP.
3. Rutas: lee la etiqueta de cada nodo y **evita RISKY_BATTLE**.
4. Reliquia: elige la carta de `adb.relic_pick`.
5. Tienda de mitad de corrida: sale sin comprar (el oro es para el tune-up).
6. Ayudantes: elige el tipo `adb.helper_type` y recluta el botón
   `adb.helper_slot`.
7. Formación: OK.
8. Resumen y derrota: Next.
9. Tune-up: pone el multiplicador en **MAX**, recorre Daily, Type Gear, Mining
   y Artifacts y compra todo lo que pueda; después Done.
10. Vuelve a empezar.

## Instalación

1. Python 3.11 o más nuevo (probado con 3.15).
2. En esta carpeta:
   ```
   python -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. MuMu Player encendido con el juego instalado y ADB activo.
   La ruta de `adb.exe` y el puerto están en `config.yaml`.

## Uso

```
iniciar.bat --driver adb            # bot por pantalla
iniciar.bat --driver adb --dry-run  # solo dice qué pantalla ve
token.bat                           # saca el token de la app (necesita root)
plantillas.bat --snap route         # captura la pantalla para recortar plantillas
```

También se puede lanzar el `.exe` compilado:

```
build_exe.bat
dist\MuvLuvAuto.exe --driver adb
```

El `.exe` crea `config.yaml`, `logs/` y `assets/templates/` al lado de sí mismo.

## Configuración (`config.yaml`)

| Clave | Qué hace |
| --- | --- |
| `adb.relic_pick` | 1..3: qué carta de reliquia elegir |
| `adb.helper_type` | 1..3: tipo de ayudante (1 físico, 2 EN, 3 ágil) |
| `adb.helper_slot` | 1..6: qué botón Join pulsar |
| `adb.tuneup_buy` | `true` gasta el oro en el tune-up final, con multiplicador MAX |
| `adb.poll` | segundos entre capturas |
| `run.max_commands` | tope de pasos por sesión |

## Límites conocidos

- No lee la vida del equipo: no busca descanso ni compra Life Core.
- La reliquia y el ayudante se eligen por posición, no por su texto.
- Las plantillas son de 3440x1440. Si cambias la resolución del emulador,
  hay que rehacerlas con `tools/grab_templates.py`.
- Usar automatización puede ir contra los Términos de Servicio del juego.

## Pruebas

```
python tests/test_strategy.py
python tests/test_flow.py
```

## Créditos

La lógica de decisión sale de [Oxcygen/muvluv-auto-maze](https://github.com/Oxcygen/muvluv-auto-maze)
(MIT). La estructura y el control de bloqueo, de
[leydddddd/MuvLuvAssist](https://github.com/leydddddd/MuvLuvAssist) (GPL-3.0).
