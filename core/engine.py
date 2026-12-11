"""Motor: leer estado -> decidir -> actuar, con topes y cortes.

La estrategia es la misma para los dos conductores. El conductor solo cambia
cómo se lee el estado y cómo se envía la decisión.
"""

from __future__ import annotations

from . import payloads as P
from .log import Log
from .models import Decision, MazeState
from .strategy import helper, relic, route, shop, tuneup
from drivers.base import Driver, DriverError


class Engine:
    def __init__(
        self,
        driver: Driver,
        log: Log,
        heal_below: int = 70,
        max_commands: int = 120,
        dry_run: bool = False,
        avoid_risky_only: bool = True,
    ) -> None:
        self.driver = driver
        self.log = log
        self.heal_below = int(heal_below)
        self.max_commands = int(max_commands)
        self.dry_run = dry_run
        self.avoid_risky_only = avoid_risky_only
        self.initial_slots = [0, 1, 2, 3, 5]

    # -- decisión -----------------------------------------------------------
    def decide(self, state: MazeState) -> Decision | None:
        sub = state.sub
        payload = state.payload
        team = state.team

        if sub in (P.Sub.BATTLE, P.Sub.SUMMARY, P.Sub.EVENT_DONE):
            return Decision("next", [[1, []]], f"estado {sub}: continuar")

        if sub == P.Sub.RELIC:
            relics = P.parse_relics(payload)
            if not relics:
                return Decision("relic", [[1, []]], "sin reliquias: saltar")
            ranked = relic.rank(relics, team, self.avoid_risky_only)
            for option in ranked:
                _, why = relic.score(option, team, self.avoid_risky_only)
                self.log.debug(f"  reliquia {option.name}: {option.score:.0f} ({why})")
            best = ranked[0]
            return Decision("relic", [[0, [best.choice]]], f"reliquia: {best.name} ({best.score:.0f})")

        if sub == P.Sub.ROUTE:
            nodes = P.parse_nodes(payload)
            if not nodes:
                return None
            ranked = route.rank(nodes, team, self.heal_below)
            for score, why, node in ranked:
                self.log.debug(f"  ruta {node.kind}: {score:.0f} ({why})")
            best = ranked[0][2]
            return Decision("route", [[0, [best.choice]]], f"ruta: {best.kind} #{best.choice}")

        if sub == P.Sub.EVENT:
            title, options = P.parse_event(payload)
            if not options:
                return Decision("event", [[1, []]], f"{title}: continuar")
            chosen = self._pick_event(title, options)
            label = P.get(chosen, 1, "?") if isinstance(chosen, (list, tuple)) else chosen
            index = P.get(chosen, 0) if isinstance(chosen, (list, tuple)) else chosen
            return Decision("event", [[0, [index]]], f"{title}: {label}")

        if sub == P.Sub.SHOP:
            items = P.parse_shop(payload)
            need_heal = team.min_hp < self.heal_below
            core = shop.find_life_core(items, team.ore) if need_heal else None
            if core:
                return Decision(
                    "shop",
                    [[0, [core.choice]]],
                    f"tienda: {core.name} (-{core.price} oro, vida {team.min_hp:.0f}%)",
                )
            why = "sin Life Core o sin oro" if need_heal else f"vida segura {team.min_hp:.0f}%"
            return Decision("shop", [[1, []]], f"tienda: nada ({why})")

        if sub == P.Sub.HELPER_POOL:
            pools = P.parse_helper_pools(payload)
            if not pools:
                return None
            chosen = next((p for p in pools if P.get(p, 3) is True), pools[0])
            return Decision("helper_pool", [[0, [P.get(chosen, 0)]]], f"bolsa de ayudantes #{P.get(chosen, 0)}")

        if sub == P.Sub.HELPER_PICK:
            candidates = P.parse_helpers(payload)
            best = helper.best_helper(candidates, team)
            if not best:
                return None
            return Decision(
                "helper_pick",
                [[0, [best.choice]]],
                f"ayudante #{best.choice} (poder {best.power})",
            )

        if sub == P.Sub.FORMATION:
            slots, self.initial_slots = helper.build_formation(team, self.initial_slots)
            filled = [s if s is not None else "-" for s in slots]
            note = f"rellené {team.dead_count} hueco(s)" if team.dead_count else "equipo completo"
            return Decision("formation", [[8, slots]], f"formación {filled} ({note})")

        self.log.warn(f"subestado {sub} desconocido: mando 'continuar'")
        return Decision("next", [[1, []]], f"estado {sub}: continuar")

    def _pick_event(self, title: str, options: list):
        safe_words = ("rest", "heal", "recover", "accept", "take", "open")
        if "begging pilot" in title.lower():
            for option in options:
                label = str(P.get(option, 1, "")).lower() if isinstance(option, (list, tuple)) else ""
                if "report" in label:
                    return option
        for option in options:
            label = str(P.get(option, 1, "")).lower() if isinstance(option, (list, tuple)) else ""
            if any(word in label for word in safe_words):
                return option
        return options[0]

    # -- corridas -----------------------------------------------------------
    def _ensure_started(self, area: int) -> MazeState | None:
        state = self.driver.get_state()
        if state is None:
            self.log.warn("no hay estado del laberinto")
            return None
        if not state.is_idle:
            self.log.info(f"corrida en curso: paso {state.team.step}/{state.team.max_step}")
            return state
        if not self.driver.can_start:
            self.log.warn("el conductor no puede iniciar la corrida: arráncala a mano")
            return None
        self.log.info(f"iniciando área {area}")
        return self.driver.start(area)

    def run_maze(self, area: int, runs: int, stop_at_tuneup: bool = False, until_max: bool = False) -> str:
        completed = 0
        reason = ""

        for run in range(1, runs + 1):
            label = f"[corrida {run}/{runs}]" if runs > 1 else "[corrida]"
            state = self._ensure_started(area)
            if state is None:
                reason = "no pude leer el estado inicial"
                break

            commands = 0
            stuck = 0  # respuestas idénticas seguidas
            last_sig = None
            errors = 0

            while state is not None and commands < self.max_commands:
                if state.sub in (P.Sub.TUNEUP, P.Sub.IDLE):
                    break

                decision = self.decide(state)
                if decision is None:
                    reason = f"sin decisión para el subestado {state.sub}"
                    break

                self.log.step(
                    f"{label} paso {state.team.step}/{state.team.max_step} "
                    f"vida {state.team.min_hp:.0f}% oro {state.team.ore} | {decision.text}"
                )
                if self.dry_run:
                    self.log.info("dry-run: no envío nada")
                    return "dry-run"

                try:
                    state = self.driver.act(decision)
                    commands += 1
                    errors = 0
                except DriverError as exc:
                    errors += 1
                    self.log.error(str(exc))
                    if errors >= 3:
                        reason = f"3 errores seguidos: {exc}"
                        break
                    try:
                        state = self.driver.get_state()
                    except DriverError:
                        state = None
                    continue

                if state is None:
                    reason = "el conductor dejó de dar estado"
                    break

                signature = state.signature()
                if signature == last_sig:
                    stuck += 1
                    if stuck == 3:
                        self.log.warn("el estado no avanza: sincronizo")
                        state = self.driver.get_state() or state
                    if stuck >= 5:
                        reason = f"atascado en el subestado {state.sub}"
                        break
                else:
                    last_sig = signature
                    stuck = 0

            if reason:
                break

            if state is not None and state.sub == P.Sub.TUNEUP:
                done = self._tuneup(state, stop_at_tuneup)
                completed += 1 if done else 0
                if done and until_max:
                    plan = tuneup.plan(state.raw)
                    if plan and (plan.remaining_upgrades == 0 or plan.upgrade_bought == 0):
                        reason = "tune-up al máximo o sin oro para más"
                        break
            else:
                completed += 1

        self.log.info(f"corridas completas: {completed} {('| ' + reason) if reason else ''}")
        return reason or "ok"

    def _tuneup(self, state: MazeState, stop_here: bool) -> bool:
        plan = tuneup.plan(state.raw)
        if plan is None:
            self.log.warn("no pude leer la pantalla de tune-up")
            return False
        self.log.info(f"tune-up: {len(plan.cart)} compra(s), gasto {plan.spent}/{plan.start_ore} oro")
        for line in plan.lines:
            self.log.info(line)
        if stop_here or self.dry_run:
            if self.dry_run:
                self.log.info("dry-run: no compro")
            else:
                self.log.info("paro aquí para que revises la pantalla")
            return False
        decision = Decision(
            "tuneup",
            [[5, [plan.cart]]],
            f"compra de {len(plan.cart)} objeto(s), gasto {plan.spent} oro",
        )
        try:
            self.driver.act(decision)
        except DriverError as exc:
            self.log.error(f"la compra falló: {exc}")
            return False
        return True

    def run_tuneup_only(self) -> str:
        state = self.driver.get_state()
        if state is None or state.sub != P.Sub.TUNEUP:
            message = "no estoy en la pantalla de tune-up"
            self.log.warn(message)
            return message
        self._tuneup(state, stop_here=False)
        return "ok"
