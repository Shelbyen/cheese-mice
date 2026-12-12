from dataclasses import fields, is_dataclass
from enum import Enum

from domain.models.action import Dash, Heal, Move, Turn
from domain.models.common import Coord


ALIASES = {
    'round_id': 'roundId',
    'turn_no': 'turnNo',
    'next_turn_in': 'nextTurnIn',
    'evacuation_cells': 'evacuationCells',
    'enemies': 'enemy',
    'team_id': 'teamId',
    'seen_by': 'seenBy',
    'dash_cooldown': 'dashCooldown',
    'immunity_turns': 'immunityTurns',
    'mouse_id': 'mouseId',
}


def _encode(value):
    if isinstance(value, Coord):
        return [value.x, value.y]
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return {
            ALIASES.get(f.name, f.name): _encode(getattr(value, f.name))
            for f in fields(value)
        }
    if isinstance(value, (tuple, list)):
        return [_encode(item) for item in value]
    return value


def arena_to_dict(arena):
    return _encode(arena)


def action_to_dict(action):
    result = {'id': action.mice_id}
    if isinstance(action, Move):
        result['path'] = _encode(action.path)
    elif isinstance(action, Dash):
        result.update(path=_encode(action.path), target=action.target_id,
                      boost=action.boost)
    elif isinstance(action, Heal):
        result['heal'] = action.count
    elif isinstance(action, Turn):
        result['facing'] = _encode(action.facing)
    else:
        raise TypeError(f'Unsupported action: {type(action).__name__}')
    return result
