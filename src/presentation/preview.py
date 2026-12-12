import argparse
import getpass
import json
import math
import os
import threading
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .demo import demo_frame
from .main import Viewer

SERVERS = {'test': 'https://games-test.datsteam.dev',
           'prod': 'https://games.datsteam.dev'}

MIN_POLL_DELAY = 0.35
TURN_MARGIN = 0.03
ERROR_DELAY = 3.0


def validate_arena(arena):
    required = {'roundId', 'turnNo', 'nextTurnIn', 'size'}
    if not isinstance(arena, dict) or not required <= arena.keys():
        raise ValueError('Arena is missing required OpenAPI fields')
    size = arena['size']
    if (not isinstance(size, list) or len(size) != 2
            or any(type(n) is not int or n <= 0 for n in size)):
        raise ValueError('Invalid map size')
    if (not isinstance(arena['roundId'], str)
            or type(arena['turnNo']) is not int
            or type(arena['nextTurnIn']) not in (int, float)
            or not math.isfinite(arena['nextTurnIn'])):
        raise ValueError('Invalid round, turn or timer')


def next_poll_delay(next_turn_in, received_at, now):
    deadline = received_at + max(0.0, next_turn_in) + TURN_MARGIN
    return max(MIN_POLL_DELAY, deadline - now)


def poll_live(view, token, server, stop):
    url = SERVERS[server] + '/api/arena'
    while not stop.is_set():
        delay = ERROR_DELAY
        try:
            request = Request(url, headers={'X-Auth-Token': token,
                                            'Accept': 'application/json'})
            with urlopen(request, timeout=5) as response:
                arena = json.load(response)
                received_at = time.monotonic()
            validate_arena(arena)
            view.publish(arena, received_at=received_at)
            view.publish_status(f'LIVE / {server.upper()} / read-only')
            delay = next_poll_delay(
                arena['nextTurnIn'], received_at, time.monotonic())
        except HTTPError as exc:
            view.publish_status(
                f'HTTP {exc.code} / {server} / check token or round')
            if exc.code in (401, 403):
                return
            if exc.code == 429:
                try:
                    delay = max(ERROR_DELAY, float(
                        exc.headers.get('Retry-After', '3')))
                except ValueError:
                    delay = ERROR_DELAY
        except (URLError, TimeoutError, ValueError, OSError) as exc:
            view.publish_status(f'Connection/data error: {type(exc).__name__}')
            delay = ERROR_DELAY
        stop.wait(delay)


def read_snapshot(path):
    payload = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(payload, dict):
        raise ValueError('Expected JSON object')
    if 'arena' in payload:
        return payload['arena'], payload.get('commands'), payload.get(
            'exit_pos')
    return payload, None, None


def main():
    parser = argparse.ArgumentParser(description='DatsEscape Pygame viewer')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--demo', action='store_true',
                       help='Offline synthetic demo (default)')
    group.add_argument('--live', action='store_true',
                       help='Read-only arena polling; stop the bot first')
    group.add_argument('--snapshot', type=Path,
                       help='Watch a local JSON snapshot file')
    parser.add_argument('--server', choices=SERVERS, default='test')
    args = parser.parse_args()
    token = None
    if args.live:
        print(
            'Live viewer calls GET /api/arena; this can spawn a squad.'
            ' Do not run alongside a bot with the same token.')
        token = (os.getenv('DATS_TOKEN') or getpass.getpass(
            'Team token: ')).strip()
        if not token:
            parser.error('Token is required for --live')
    view = Viewer()
    stop = threading.Event()
    worker = None
    if args.live:
        view.status = 'Connecting to ' + args.server
        worker = threading.Thread(target=poll_live,
                                  args=(view, token, args.server, stop),
                                  daemon=True)
        worker.start()
    turn = 0
    last = 0
    version = None
    try:
        while view.running:
            now = time.monotonic()
            if args.snapshot is not None and now - last >= 0.25:
                last = now
                try:
                    stat = args.snapshot.stat()
                    stamp = (stat.st_mtime_ns, stat.st_size)
                    if stamp != version:
                        view.update(*read_snapshot(args.snapshot))
                        version = stamp
                        view.status = 'FILE / ' + args.snapshot.name
                except (OSError, ValueError, TypeError) as exc:
                    view.status = 'Waiting for valid snapshot: ' + type(
                        exc).__name__
            elif not args.live and args.snapshot is None and now - last >= 1.5:
                last = now
                arena, commands = demo_frame(turn)
                view.update(arena, commands)
                view.status = 'DEMO / synthetic map, no connection'
                turn += 1
            if not view.tick():
                break
    finally:
        stop.set()
        view.close()
        if worker:
            worker.join(timeout=0.1)


if __name__ == '__main__':
    main()
