"""Все настраиваемые числа бота. Меняются без правок кода: params.json."""
from __future__ import annotations

import json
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
    def load(cls, path="params.json") -> "Params":
        p = Path(path)
        if not p.exists():
            return cls()
        data = json.loads(p.read_text(encoding="utf-8"))
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})

    def dump(self, path="params.json") -> None:
        Path(path).write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
