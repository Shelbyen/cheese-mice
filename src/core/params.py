"""Настройки стратегии: params.json, PARAMS_PATH и PARAMS_JSON."""
from __future__ import annotations

import json
import math
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path


@dataclass
class Params:
    # --- раунд / возврат ---
    round_turns: int = 900        # длина раунда в ходах (меняется организаторами)
    return_margin: int = 8        # запас ходов к времени возврата
    return_nearby_turns: int = 1  # сдавать даже неполный карман рядом с выходом
    return_coins: int = 0         # 0 -> возвращаться, когда карманы полны

    # --- ценность целей (в «ходах»: цена = ходы_пути - ценность) ---
    coin_value: float = 12.0
    cheese_value: float = 3.0
    bag_value: float = 4.0
    frontier_gain: float = 0.5    # бонус за размер неисследованного кластера
    gain_cap: int = 8
    center_pull: float = 0.7      # бонус за прогресс к центру (в ходах)
    stick: float = 3.0            # бонус за прежнюю цель (против дёрганья)
    goal_retry: int = 10         # temporary cooldown after failed goals
    revisit_penalty: float = 2.0 # cost of recently visited endpoints
    frontier_retry: int = 12     # повторно проверить тупиковый фронтир
    frontier_cell: int = 6        # размер корзины кластеризации фронтира
    idle_cost: float = 1e4        # стоимость «нет цели» в задаче назначений

    # --- бой ---
    attack_enabled: bool = True
    attack_min_coins: int = 2     # бить носителей >= N монет
    attack_min_hp: int = 51       # свой HP не ниже
    attack_max_own_coins: int = 3 # со своим грузом больше — не ввязываться
    dash_base_range: int = 11
    dash_boost_bonus: int = 3

    # --- ловушки ---
    trap_as_wall: bool = False     # узнанные ловушки считать стенами

    @classmethod
    def load(cls, path=None) -> "Params":
        """Defaults < JSON file < PARAMS_JSON. Explicit path wins over PARAMS_PATH."""
        env_path = os.environ.get("PARAMS_PATH") if path is None else None
        p = Path(path if path is not None else env_path or "params.json")
        data = {}
        if p.exists():
            data.update(cls._read_object(p.read_text(encoding="utf-8"), str(p)))
        elif env_path:
            raise FileNotFoundError(f"PARAMS_PATH does not exist: {p}")

        raw = os.environ.get("PARAMS_JSON")
        if raw is not None:
            data.update(cls._read_object(raw, "PARAMS_JSON"))

        values = {}
        for f in fields(cls):
            if f.name not in data:
                continue
            value = data[f.name]
            expected = type(f.default)
            if expected is float:
                valid = type(value) in (int, float) and math.isfinite(value)
            else:
                valid = type(value) is expected
            if not valid:
                raise ValueError(f"Invalid parameter {f.name}: expected {expected.__name__}")
            values[f.name] = value
        return cls(**values)

    @staticmethod
    def _read_object(raw: str, source: str) -> dict:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in {source}: {exc.msg}") from exc
        if not isinstance(data, dict):
            raise ValueError(f"{source} must contain a JSON object")
        return data

    def dump(self, path="params.json") -> None:
        Path(path).write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
