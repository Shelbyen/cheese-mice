import math


def demo_frame(turn):
    size = 55
    floor, walls = set(), set()
    for y in range(size):
        for x in range(size):
            r = math.hypot(x - 27, y - 27)
            if r > 26:
                continue
            ring = (11 <= r <= 12.5 or 20 <= r <= 21.5)
            gap = abs(x - 27) <= 2 or abs(y - 27) <= 2 or abs(
                abs(x - 27) - abs(y - 27)) <= 1
            partition = (x % 8 == 0 and y % 9 not in (2, 3, 4)) or (
                    y % 9 == 0 and x % 8 not in (3, 4, 5))
            if r >= 25 or (ring and not gap) or (
                    partition and not gap and r > 4):
                walls.add((x, y))
            else:
                floor.add((x, y))
    bases = [(11, 27), (18, 26), (28, 19), (37, 27), (27, 38)]
    paths = []
    for x, y in bases:
        left = right = x
        while left > x - 2 and (left - 1, y) in floor:
            left -= 1
        while right < x + 2 and (right + 1, y) in floor:
            right += 1
        paths.append([(i, y) for i in range(left, right + 1)])
    mice = []
    commands = []
    for i, path in enumerate(paths):
        period = max(1, 2 * (len(path) - 1))
        phase = turn % period
        next_phase = (turn + 1) % period
        j = min(phase, 2 * (len(path) - 1) - phase)
        k = min(next_phase, 2 * (len(path) - 1) - next_phase)
        pos, nxt = path[j], path[k]
        facing = 'right' if nxt[0] > pos[0] else 'left'
        mice.append({'id': f'demo-{i + 1}', 'position': pos, 'facing': facing,
                     'hp': [100, 75, 50, 100, 100][i],
                     'speed': 7 if i == 0 else 5,
                     'pocket': {'coins': (i + turn // 3) % 6, 'cheese': i % 3},
                     'dashCooldown': (i + turn) % 4,
                     'immunityTurns': max(0, 5 - turn),
                     'equipment': {'boots': int(i == 0), 'belt': int(i == 4),
                                   'armor': 0, 'cap': 0}})
        commands.append({'id': f'demo-{i + 1}',
                         'path': [nxt] if nxt != pos else []})
    visible = {p for p in floor | walls if
               any(math.dist(p, m['position']) < 10 for m in mice)}
    if turn == 0:
        visible |= {p for p in floor | walls if p[0] < 14}
    coins = sorted(
        p for p in floor & visible if (p[0] * 13 + p[1] * 7) % 37 == 0)
    cheese = sorted(
        p for p in floor & visible if (p[0] * 5 + p[1] * 11) % 83 == 0)
    bags = [{'position': p, 'coins': 0, 'cheese': 0, 'boots': 0,
             'belt': 0, 'armor': 0, 'cap': 0}
            for p in sorted(floor & visible)
            if (p[0] * 7 + p[1] * 17) % 173 == 0]
    exits = {(27, 27), (27, 28), (28, 27), (28, 28)} & visible
    return {'roundId': 'DEMO', 'turnNo': turn, 'nextTurnIn': 1.5,
            'size': [size, size], 'evacuationCells': sorted(exits),
            'mice': mice, 'cells': list(floor & visible),
            'walls': list(walls & visible),
            'coins': coins, 'cheese': cheese, 'bags': bags,
            'enemy': [{'id': 'enemy-demo', 'position': [31, 27], 'hp': 80,
                       'facing': 'left', 'seenBy': ['demo-3'],
                       'teamId': 'demo-enemy-team', 'speed': 5,
                       'dashCooldown': 0, 'immunityTurns': 0,
                       'pocket': {'coins': 2, 'cheese': 1},
                       'equipment': {'boots': 0, 'belt': 0,
                                     'armor': 0, 'cap': 1},
                       'walked': [[33, 27], [32, 27], [31, 27]]}],
            'traps': [{'position': [27, 21 + turn % 6], 'type': 'ball',
                       'facing': 'down', 'active': turn % 5 != 0}],
            'moves': []}, commands
