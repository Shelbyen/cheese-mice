import argparse
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from core.common_map import CommonMap
from core.strategy import Strategy
from domain.models.arena_view import ArenaView, MouseState, Pocket
from domain.models.common import Coord, Direction


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--width', type=int, default=250)
    parser.add_argument('--height', type=int, default=200)
    parser.add_argument('--repeat', type=int, default=3)
    args = parser.parse_args()
    w, h = args.width, args.height
    if min(w, h) < 40 or args.repeat < 1:
        parser.error('width/height must be >= 40; repeat must be >= 1')
    cells = tuple(Coord(x, y) for x in range(1, w+1)
                  for y in range(1, h+1))
    mice = tuple(MouseState(str(i), Coord(w//2, 4+i*(h-8)//7),
                            Direction.RIGHT, 100, 8,
                            pocket=Pocket(2, 5) if i >= 3 else Pocket())
                 for i in range(7))
    coins = tuple(Coord(m.position.x+5, m.position.y) for m in mice[:3])
    cheese = tuple(Coord(m.position.x-5, m.position.y) for m in mice[:3])
    arena = ArenaView('bench', 1, 1.5, size=(max(823, w+2), max(823, h+2)),
                      mice=mice, coins=coins, cheese=cheese)
    game_map = CommonMap()
    if hasattr(game_map, 'set_size'):
        game_map.set_size(arena.size)
    start = time.perf_counter()
    game_map.update(cells, ())
    initial = time.perf_counter() - start
    solver = Strategy(game_map)
    times = []
    for _ in range(args.repeat):
        start = time.perf_counter()
        actions = solver.action(arena)
        times.append(time.perf_counter() - start)
        assert len(actions) == 7
    print(f'{len(cells):,} known cells; 7 mice; {args.repeat} runs')
    print(f'Initial map update: {initial:.4f} s')
    print(f'Median strategy: {statistics.median(times):.4f} s')
    print(f'Worst strategy: {max(times):.4f} s')


if __name__ == '__main__':
    main()
