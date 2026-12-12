import json
import queue
import time
from collections import defaultdict
from math import ceil, floor

from .state import ArenaState, pocket, point, points

BG = (14, 17, 22)
PANEL = (22, 27, 35)
CARD = (29, 35, 44)
BORDER = (49, 59, 71)
TEXT = (235, 239, 244)
MUTED = (150, 163, 178)
ACCENT = (245, 202, 97)
MAP_BG = (10, 13, 18)
PALETTE = {
    'floor': (40, 49, 58),
    'memory': (22, 29, 37),
    'wall': (94, 109, 124),
    'oldwall': (45, 54, 65),
    'mouse': (89, 207, 240),
    'enemy': (244, 111, 115),
    'coin': ACCENT,
    'cheese': (250, 159, 83),
    'bag': (179, 147, 245),
    'ball': (244, 106, 176),
    'trap': (235, 113, 90),
    'exit': (89, 217, 153),
}
DIRECTIONS = {
    'up': (0, -1), 'down': (0, 1),
    'left': (-1, 0), 'right': (1, 0),
}
LEGEND = (
    ('mouse', 'Our mice'), ('enemy', 'Enemy'),
    ('coin', 'Coin'), ('cheese', 'Cheese'),
    ('bag', 'Loot bag'), ('ball', 'Rolling ball'),
    ('trap', 'Known trap'), ('exit', 'Exit'),
)


def action_label(cmd):
    if cmd.get('target'):
        return 'Attack + boost' if cmd.get('boost') else 'Attack'
    if 'heal' in cmd:
        return f'Heal x{cmd["heal"]}'
    if 'facing' in cmd:
        return f'Turn {cmd["facing"]}'
    if 'path' in cmd:
        return f'Move {len(cmd.get("path") or [])} cells'
    return 'No plan'


def hp_color(hp):
    if hp > 60:
        return PALETTE['exit']
    if hp > 25:
        return PALETTE['coin']
    return PALETTE['enemy']


def total_pocket(mice, key):
    values = (pocket(mouse, key) for mouse in mice)
    return sum(v for v in values if isinstance(v, int) and v >= 0)


class Viewer:
    auto_team = False

    def __init__(self, size=(1280, 800), title='Cheese Mice | DatsEscape'):
        import pygame as pg

        self.pg = pg
        pg.init()
        self.screen = pg.display.set_mode(size, pg.RESIZABLE)
        pg.display.set_caption(title)
        self.clock = pg.time.Clock()
        family = 'segoeui,dejavusans,arial'
        self.font = pg.font.SysFont(family, 15)
        self.small = pg.font.SysFont(family, 12)
        self.tiny = pg.font.SysFont(family, 10, bold=True)
        self.large = pg.font.SysFont(family, 24, bold=True)
        self.medium = pg.font.SysFont(family, 17, bold=True)
        self.state = ArenaState()
        self.inbox = queue.SimpleQueue()
        self.running = True
        self.selected = None
        self.follow = False
        self.auto_team = True
        self.memory = True
        self.show_routes = True
        self.zoom = 14.0
        self.cx = self.cy = 0.0
        self.drag_origin = None
        self.dragged = False
        self.status = 'Waiting for arena snapshot'
        self.updated_at = None
        self.rows = []
        self.buttons = []
        self._map_cache = None
        self._map_key = None
        self._layout()

    def _layout(self):
        pg = self.pg
        w, h = self.screen.get_size()
        sidebar = min(330, max(260, w // 4))
        self.map_panel = pg.Rect(14, 94, w - sidebar - 42, h - 152)
        self.map_rect = self.map_panel.inflate(-2, -2)
        self.map_rect.y += 39
        self.map_rect.height -= 39
        self.side = pg.Rect(self.map_panel.right + 14, 94, sidebar, h - 152)

    def publish(self, arena, commands=None, exit_pos=None, received_at=None):
        if received_at is None:
            received_at = time.monotonic()
        self.inbox.put(('arena', (arena, commands, exit_pos, received_at)))

    def publish_status(self, message):
        self.inbox.put(('status', str(message)))

    def update(self, arena, commands=None, exit_pos=None, received_at=None):
        if received_at is None:
            received_at = time.monotonic()
        old_round = self.state.round_id
        if not self.state.update(arena, commands, exit_pos):
            return
        self.updated_at = received_at
        self.status = 'Arena received'
        if old_round != self.state.round_id:
            self.selected = None
            self.fit()
        if self.selected not in self.state.numbers:
            self.selected = (
                self.state.mice[0].get('id') if self.state.mice else None
            )
        if self.auto_team:
            self.frame_team()
        elif self.follow:
            self.center_selected()

    def frame_team(self):
        positions = [pos for mouse in self.state.mice if (pos := point(mouse)) is not None]
        if not positions:
            return
        xs, ys = zip(*positions)
        self.cx = (min(xs) + max(xs) + 1) / 2
        self.cy = (min(ys) + max(ys) + 1) / 2
        # Leave room for stacked markers, health bars and the coordinate badge.
        width = max(xs) - min(xs) + 1
        height = max(ys) - min(ys) + 1
        self.zoom = min(24.0, (self.map_rect.width - 128) / width,
                        (self.map_rect.height - 112) / height)

    def fit(self):
        box = self.state.bounds()
        if box:
            x0, y0, x1, y1 = box
            self.cx = (x0 + x1 + 1) / 2
            self.cy = (y0 + y1 + 1) / 2
            zx = (self.map_rect.width - 34) / max(1, x1 - x0 + 1)
            zy = (self.map_rect.height - 34) / max(1, y1 - y0 + 1)
            self.zoom = max(0.05, min(36.0, zx, zy))

    def selected_mouse(self):
        return next(
            (m for m in self.state.mice if m.get('id') == self.selected),
            None,
        )

    def center_selected(self):
        p = point(self.selected_mouse())
        if p is not None:
            self.cx, self.cy = p[0] + 0.5, p[1] + 0.5

    def screen_pos(self, p, center=True):
        a = 0.5 if center else 0
        x = self.map_rect.centerx + (p[0] + a - self.cx) * self.zoom
        y = self.map_rect.centery + (p[1] + a - self.cy) * self.zoom
        return round(x), round(y)

    def world_pos(self, p):
        return (
            self.cx + (p[0] - self.map_rect.centerx) / self.zoom,
            self.cy + (p[1] - self.map_rect.centery) / self.zoom,
        )

    def zoom_at(self, p, factor):
        x, y = self.world_pos(p)
        self.zoom = max(0.05, min(48, self.zoom * factor))
        x2, y2 = self.world_pos(p)
        self.cx += x - x2
        self.cy += y - y2
        self.follow = self.auto_team = False

    def select_at(self, p):
        for rect, ident in self.rows:
            if rect.collidepoint(p):
                self.selected = ident
                if self.follow:
                    self.center_selected()
                return
        if not self.map_rect.collidepoint(p):
            return
        candidates = []
        for m in self.state.mice:
            pos = point(m)
            if pos is None:
                continue
            x, y = self.screen_pos(pos)
            d = (x - p[0]) ** 2 + (y - p[1]) ** 2
            if d <= max(9, self.zoom * 0.65) ** 2:
                ident = m.get('id')
                number = self.state.numbers.get(ident, 999)
                candidates.append((d, number, ident))
        if candidates:
            candidates.sort(key=lambda v: v[:2])
            ids = [v[2] for v in candidates]
            index = ids.index(self.selected) + 1 if self.selected in ids else 0
            self.selected = ids[index % len(ids)]
            if self.follow:
                self.center_selected()

    def toggle(self, name):
        if name == 'team':
            self.follow = False
            self.auto_team = True
            self.frame_team()
        elif name == 'fit':
            self.follow = self.auto_team = False
            self.fit()
        elif name == 'memory':
            self.memory = not self.memory
        elif name == 'routes':
            self.show_routes = not self.show_routes
        elif name == 'follow':
            self.auto_team = False
            self.follow = not self.follow
            if self.follow:
                self.center_selected()

    def handle(self, event):
        pg = self.pg
        if event.type == pg.QUIT:
            self.running = False
        elif event.type == pg.VIDEORESIZE:
            size = max(800, event.w), max(620, event.h)
            self.screen = pg.display.set_mode(size, pg.RESIZABLE)
            self._layout()
            if self.auto_team:
                self.frame_team()
        elif event.type == pg.KEYDOWN:
            shortcuts = {
                pg.K_f: 'fit', pg.K_m: 'memory', pg.K_r: 'routes',
                pg.K_SPACE: 'follow', pg.K_a: 'team',
            }
            arrows = {
                pg.K_UP: (0, -1), pg.K_DOWN: (0, 1),
                pg.K_LEFT: (-1, 0), pg.K_RIGHT: (1, 0),
            }
            if event.key == pg.K_ESCAPE:
                self.running = False
            elif event.key in shortcuts:
                self.toggle(shortcuts[event.key])
            elif pg.K_1 <= event.key <= pg.K_9:
                n = event.key - pg.K_0
                self.selected = next(
                    (k for k, v in self.state.numbers.items() if v == n),
                    self.selected,
                )
                if self.follow:
                    self.center_selected()
            elif event.key in arrows:
                dx, dy = arrows[event.key]
                self.cx += dx * 45 / self.zoom
                self.cy += dy * 45 / self.zoom
                self.follow = self.auto_team = False
        elif event.type == pg.MOUSEWHEEL:
            p = pg.mouse.get_pos()
            if self.map_rect.collidepoint(p):
                self.zoom_at(p, 1.25 ** max(-6, min(6, event.y)))
        elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            for rect, name in self.buttons:
                if rect.collidepoint(event.pos):
                    self.toggle(name)
                    return
            if self.map_rect.collidepoint(event.pos):
                self.drag_origin = event.pos
                self.dragged = False
            else:
                self.select_at(event.pos)
        elif event.type == pg.MOUSEMOTION and self.drag_origin is not None:
            if not self.dragged:
                dx = event.pos[0] - self.drag_origin[0]
                dy = event.pos[1] - self.drag_origin[1]
                if max(abs(dx), abs(dy)) < 4:
                    return
                self.dragged = True
            else:
                dx, dy = event.rel
            self.cx -= dx / self.zoom
            self.cy -= dy / self.zoom
            self.follow = self.auto_team = False
        elif event.type == pg.MOUSEBUTTONUP and event.button == 1:
            if self.drag_origin is not None and not self.dragged:
                self.select_at(event.pos)
            self.drag_origin = None

    def label(self, txt, x, y, color=TEXT, font=None, max_width=None):
        f = font or self.font
        txt = str(txt)
        if max_width is not None:
            if max_width < f.size('...')[0]:
                return
            if f.size(txt)[0] > max_width:
                while txt and f.size(txt + '...')[0] > max_width:
                    txt = txt[:-1]
                txt += '...'
        self.screen.blit(f.render(txt, True, color), (x, y))

    def panel(self, rect, color=PANEL, radius=9):
        draw = self.pg.draw
        draw.rect(self.screen, color, rect, border_radius=radius)
        draw.rect(self.screen, BORDER, rect, 1, border_radius=radius)

    def _visible_cells(self, cells):
        x0, y0 = self.world_pos(self.map_rect.topleft)
        x1, y1 = self.world_pos(self.map_rect.bottomright)
        a, b = floor(x0) - 1, floor(y0) - 1
        c, d = ceil(x1) + 1, ceil(y1) + 1
        if (c - a + 1) * (d - b + 1) < len(cells):
            return (
                (x, y) for x in range(a, c + 1) for y in range(b, d + 1)
                if (x, y) in cells
            )
        return (p for p in cells if a <= p[0] <= c and b <= p[1] <= d)

    def draw_header(self, age):
        pg = self.pg
        s = self.state
        w = self.screen.get_width()
        pg.draw.rect(self.screen, ACCENT, (14, 14, 42, 42), border_radius=9)
        pg.draw.polygon(self.screen, BG, [(24, 45), (46, 45), (46, 24)])
        pg.draw.circle(self.screen, ACCENT, (41, 38), 3)
        self.label('CHEESE MICE', 67, 12, TEXT, self.large)
        self.label('DATSESCAPE / ARENA VIEWER', 68, 43, MUTED, self.tiny)
        remain = s.arena.get('nextTurnIn')
        countdown = '--'
        if isinstance(remain, (int, float)):
            countdown = f'{max(0, remain - (age or 0)):.1f}s'
        turn = s.turn if s.turn is not None else '--'
        metrics = (
            ('TURN', turn, TEXT),
            ('NEXT TURN', countdown, TEXT),
            ('CARRIED COINS', total_pocket(s.mice, 'coins'), ACCENT),
            ('ENEMIES', len(s.enemies), PALETTE['enemy']),
        )
        x0 = 286
        gap = 7
        width = (w - x0 - 14 - 3 * gap) // 4
        for i, (name, value, color) in enumerate(metrics):
            x = x0 + i * (width + gap)
            rect = pg.Rect(x, 12, width, 53)
            self.panel(rect, CARD, 7)
            self.label(name, x + 9, 18, MUTED, self.tiny, width - 18)
            self.label(value, x + 9, 34, color, self.medium, width - 18)
        rid = str(s.round_id or '--')
        self.label('ROUND  ' + rid, 14, 73, MUTED, self.small, w // 2)
        explored = f'{len(s.floor):,} known floor cells'
        if s.size is not None:
            explored += f' / {s.size[0]} x {s.size[1]}'
        size = self.small.size(explored)[0]
        self.label(explored, w - size - 14, 73, MUTED, self.small)

    def draw_toolbar(self):
        pg = self.pg
        r = self.map_panel
        self.buttons = []
        if r.width >= 600:
            self.label('TACTICAL MAP', r.x + 12, r.y + 13, TEXT, self.tiny)
        items = (
            ('ALL A', 'team', self.auto_team), ('FIT F', 'fit', False), ('MEM M', 'memory', self.memory),
            ('PATH R', 'routes', self.show_routes),
            ('FOLLOW', 'follow', self.follow),
        )
        x = r.right - 9
        for text, name, active in reversed(items):
            width = self.tiny.size(text)[0] + 20
            x -= width
            rect = pg.Rect(x, r.y + 8, width, 24)
            color = (54, 54, 42) if active else CARD
            pg.draw.rect(self.screen, color, rect, border_radius=5)
            line = ACCENT if active else BORDER
            pg.draw.rect(self.screen, line, rect, 1, border_radius=5)
            self.label(text, x + 10, rect.y + 5, line if active else MUTED,
                       self.tiny)
            self.buttons.append((rect, name))
            x -= 5

    def _draw_tiles(self):
        pg = self.pg
        s = self.state
        r = self.map_rect
        key = (s.round_id, s.revision, self.memory, self.zoom, self.cx,
               self.cy, r.size)
        if key != self._map_key:
            layer = pg.Surface(r.size)
            layer.fill(MAP_BG)
            groups = []
            if self.memory:
                groups.extend(((s.floor, 'memory'), (s.walls, 'oldwall')))
            groups.extend(((s.visible - s.visible_walls, 'floor'),
                           (s.visible_walls, 'wall')))
            for cells, name in groups:
                for p in self._visible_cells(cells):
                    x, y = self.screen_pos(p, False)
                    x2, y2 = self.screen_pos((p[0] + 1, p[1] + 1), False)
                    gap = 1 if self.zoom >= 9 else 0
                    rect = pg.Rect(x - r.x, y - r.y,
                                   max(1, x2 - x - gap),
                                   max(1, y2 - y - gap))
                    pg.draw.rect(layer, PALETTE[name], rect)
                    if name == 'wall' and self.zoom >= 16:
                        pg.draw.line(layer, (125, 139, 151),
                                     rect.topleft, rect.topright)
            self._map_cache = layer
            self._map_key = key
        self.screen.blit(self._map_cache, r.topleft)

    def draw_symbol(self, name, x, y, a):
        pg = self.pg
        draw = pg.draw
        color = PALETTE[name]
        if name == 'coin':
            draw.circle(self.screen, color, (x, y), a)
            if a >= 4:
                draw.circle(self.screen, (146, 104, 39), (x, y), a - 2, 1)
        elif name == 'cheese':
            draw.polygon(self.screen, color,
                         [(x - a, y + a), (x + a, y + a), (x + a, y - a)])
            if a >= 5:
                draw.circle(self.screen, BG, (x + 2, y + 1), 1)
        elif name == 'bag':
            draw.polygon(self.screen, color,
                         [(x, y - a), (x + a, y), (x, y + a), (x - a, y)])
        elif name == 'ball':
            draw.circle(self.screen, color, (x, y), a + 1, 2)
            draw.circle(self.screen, color, (x, y), max(1, a // 2))
        elif name == 'trap':
            rect = pg.Rect(x - a, y - a, 2 * a, 2 * a)
            draw.rect(self.screen, color, rect, 1)
            draw.line(self.screen, color, rect.topleft, rect.bottomright)
            draw.line(self.screen, color, rect.topright, rect.bottomleft)
        elif name == 'exit':
            rect = pg.Rect(x - a, y - a, 2 * a, 2 * a)
            draw.rect(self.screen, color, rect, 2, border_radius=2)
            draw.circle(self.screen, color, (x, y), max(1, a // 3))
        else:
            draw.circle(self.screen, color, (x, y), a)

    def draw_resources(self):
        s = self.state
        a = max(3, min(9, int(self.zoom * .34)))
        exits = s.exit_cells if self.memory else s.visible_exits
        for p in self._visible_cells(exits):
            self.draw_symbol('exit', *self.screen_pos(p), a + 2)
        for p in self._visible_cells(s.trap_events):
            self.draw_symbol('trap', *self.screen_pos(p), a)
        groups = ((s.coins, 'coin'), (s.cheese, 'cheese'),
                  (points(s.bags), 'bag'))
        for values, name in groups:
            for p in self._visible_cells(values):
                x, y = self.screen_pos(p)
                self.draw_symbol(name, x, y, a)
                if name in ('coin', 'cheese'):
                    if values[p] > 1 and self.zoom >= 14:
                        self.label(values[p], x + a, y - a, TEXT, self.small)

        for ball in s.balls:
            p = point(ball)
            if p is not None:
                self.draw_ball(ball, p, a)

    def draw_ball(self, ball, p, a):
        pg = self.pg
        x, y = self.screen_pos(p)
        active = ball.get('active')
        color = PALETTE['ball'] if active is not False else MUTED
        pg.draw.circle(self.screen, color, (x, y), a + 1, 2)
        if active is True:
            pg.draw.circle(self.screen, color, (x, y), max(1, a // 2))
        dx, dy = DIRECTIONS.get(ball.get('facing'), (0, 0))
        if dx or dy:
            end = x + dx * (a + 5), y + dy * (a + 5)
            pg.draw.line(self.screen, color, (x, y), end, 2)

    def draw_routes(self):
        pg = self.pg
        s = self.state
        for ident, trail in s.trails.items():
            if len(trail) > 1:
                pg.draw.lines(self.screen, (50, 86, 102), False,
                              [self.screen_pos(p) for p in trail], 1)
        for enemy in s.enemies:
            walked = [p for v in enemy.get('walked') or []
                      if (p := point(v)) is not None]
            if len(walked) > 1:
                pg.draw.lines(self.screen, (154, 76, 80), False,
                              [self.screen_pos(p) for p in walked], 1)
        for m in s.mice:
            ident = m.get('id')
            p = point(m)
            cmd = s.routes.get(ident, {})
            route = [q for v in cmd.get('path', []) or []
                     if (q := point(v)) is not None]
            if p is None or not route:
                continue
            strike = route.pop() if cmd.get('target') else None
            color = (PALETTE['mouse'] if ident == self.selected
                     else (95, 142, 156))
            if route:
                pg.draw.lines(self.screen, color, False,
                              [self.screen_pos(v) for v in [p] + route], 2)
                pg.draw.circle(self.screen, color,
                               self.screen_pos(route[-1]), 4, 1)
            if strike is not None:
                pg.draw.line(self.screen, PALETTE['enemy'],
                             self.screen_pos(route[-1] if route else p),
                             self.screen_pos(strike), 2)

    def draw_mouse(self, m, own, offset=(0, 0)):
        pg = self.pg
        p = point(m)
        if p is None:
            return
        x, y = self.screen_pos(p)
        x += offset[0]
        y += offset[1]
        a = max(5, min(14, int(self.zoom * .44)))
        color = PALETTE['mouse' if own else 'enemy']
        chosen = own and m.get('id') == self.selected
        if chosen:
            pg.draw.circle(self.screen, ACCENT, (x, y), a + 5, 2)
        pg.draw.circle(self.screen, MAP_BG, (x, y), a + 2)
        pg.draw.circle(self.screen, color, (x, y), a)
        if m.get('immunityTurns', 0) > 0:
            pg.draw.circle(self.screen, PALETTE['exit'], (x, y), a + 2, 1)
        dx, dy = DIRECTIONS.get(m.get('facing'), (0, 0))
        if dx or dy:
            nose = x + dx * (a + 5), y + dy * (a + 5)
            left = x + dx * a - dy * 4, y + dy * a + dx * 4
            right = x + dx * a + dy * 4, y + dy * a - dx * 4
            pg.draw.polygon(self.screen, color, [nose, left, right])
        if own and self.zoom >= 7:
            n = self.state.numbers.get(m.get('id'), '')
            surf = self.tiny.render(str(n), True, BG)
            self.screen.blit(surf, surf.get_rect(center=(x, y)))
        hp = m.get('hp')
        if isinstance(hp, (int, float)) and self.zoom >= 12:
            width = 2 * a + 2
            self.health_bar(x - a - 1, y + a + 6, width, hp, 3)

    def draw_map(self):
        pg = self.pg
        s = self.state
        r = self.map_rect
        self.panel(self.map_panel)
        self._draw_tiles()
        old = self.screen.get_clip()
        self.screen.set_clip(r)
        self.draw_resources()
        if self.show_routes:
            self.draw_routes()
        overlaps = defaultdict(list)
        for m in s.mice:
            p = point(m)
            if p is not None:
                overlaps[p].append(m)
        for m in s.enemies:
            self.draw_mouse(m, False)
        for group in overlaps.values():
            spacing = max(4, min(12, self.zoom * .45))
            for i, m in enumerate(group):
                offset = int((i - (len(group) - 1) / 2) * spacing), 0
                self.draw_mouse(m, True, offset)
        if s.turn is None:
            self.label('Waiting for data...', r.x + 20, r.y + 20, MUTED)
        coords = pg.mouse.get_pos()
        if r.collidepoint(coords):
            x, y = (floor(v) for v in self.world_pos(coords))
        else:
            x, y = floor(self.cx), floor(self.cy)
        info = f'X {x}   Y {y}   /   {self.zoom:.1f} px/cell'
        width = self.small.size(info)[0] + 18
        badge = pg.Rect(r.x + 9, r.bottom - 30, width, 22)
        pg.draw.rect(self.screen, BG, badge, border_radius=5)
        self.label(info, badge.x + 9, badge.y + 3, MUTED, self.small)
        if r.collidepoint(coords):
            self.draw_hover((x, y), coords)
        self.screen.set_clip(old)
        pg.draw.rect(self.screen, BORDER, r, 1)
        self.draw_toolbar()

    def draw_hover(self, cell, cursor):
        s = self.state
        lines = []
        for enemy in s.enemies:
            if point(enemy) != cell:
                continue
            lines.append('Enemy / team ' + str(enemy.get('teamId', '?')))
            hp = enemy.get('hp', '?')
            cd = enemy.get('dashCooldown', '?')
            imm = enemy.get('immunityTurns', '?')
            lines.append(f'HP {hp} / dash CD {cd} / immune {imm}')
            lines.append(f'Coins {pocket(enemy, "coins")} / '
                         f'cheese {pocket(enemy, "cheese")}')
            viewers = enemy.get('seenBy') or []
            ids = ', '.join(str(s.numbers.get(v, '?')) for v in viewers)
            lines.append('Seen by: ' + (ids or '--'))
        for bag in s.bags:
            if point(bag) != cell:
                continue
            if not any(point(m) == cell for m in s.mice):
                lines.append('Loot bag / contents hidden')
            else:
                keys = ('coins', 'cheese', 'boots', 'belt', 'armor', 'cap')
                items = [f'{k}: {bag[k]}' for k in keys if bag.get(k)]
                lines.append('Loot: ' + (', '.join(items) or 'empty/unknown'))
        for ball in s.balls:
            if point(ball) == cell:
                active = ball.get('active')
                status = {True: 'active', False: 'disarmed'}.get(active, '?')
                lines.append(f'Ball / {status} / {ball.get("facing", "?")}')
        if not lines:
            return
        r = self.map_rect
        width = min(r.width - 16, 300,
                    max(self.small.size(line)[0] for line in lines) + 18)
        height = 12 + 16 * len(lines)
        x = max(r.x + 4, min(cursor[0] + 15, r.right - width - 4))
        y = max(r.y + 4, min(cursor[1] + 15, r.bottom - height - 4))
        rect = self.pg.Rect(x, y, width, height)
        self.panel(rect, CARD, 6)
        for i, line in enumerate(lines):
            self.label(line, x + 8, y + 6 + 16 * i, TEXT,
                       self.small, width - 16)

    def health_bar(self, x, y, width, hp, height=5):
        pg = self.pg
        amount = max(0, min(100, hp)) if isinstance(hp, (int, float)) else 0
        rect = pg.Rect(x, y, width, height)
        pg.draw.rect(self.screen, BORDER, rect, border_radius=3)
        filled = int(width * amount / 100)
        if filled:
            rect.width = filled
            pg.draw.rect(self.screen, hp_color(amount), rect, border_radius=3)

    def draw_side(self):
        pg = self.pg
        s = self.state
        r = self.side
        self.rows = []
        self.panel(r)
        old = self.screen.get_clip()
        self.screen.set_clip(r)
        x, y = r.x + 12, r.y + 12
        width = r.width - 24
        self.label('SQUAD', x, y, TEXT, self.medium)
        alive = f'{len(s.mice)} alive'
        self.label(alive, r.right - 12 - self.small.size(alive)[0],
                   y + 4, PALETTE['exit'], self.small)
        y += 30
        compact = r.height < 550
        row_h = 43 if compact else 60
        for m in s.mice:
            ident = m.get('id')
            n = s.numbers.get(ident, '?')
            rect = pg.Rect(x, y, width, row_h)
            self.rows.append((rect, ident))
            chosen = ident == self.selected
            self.panel(rect, (35, 42, 51) if chosen else CARD, 6)
            if chosen:
                pg.draw.rect(self.screen, ACCENT, rect, 1, border_radius=6)
            pg.draw.circle(self.screen, PALETTE['mouse'], (x + 19, y + 17), 11)
            number = self.small.render(str(n), True, BG)
            self.screen.blit(number, number.get_rect(center=(x + 19, y + 17)))
            hp = m.get('hp', '?')
            self.label(f'Mouse {n}', x + 37, y + 5, TEXT, self.small)
            hp_text = f'{hp} HP'
            hx = rect.right - 8 - self.small.size(hp_text)[0]
            self.label(hp_text, hx, y + 5, TEXT, self.small)
            self.health_bar(x + 37, y + 21, width - 45, hp, 4)
            cy = y + (29 if compact else 37)
            self.draw_symbol('coin', x + 13, cy + 6, 4)
            self.label(pocket(m, 'coins'), x + 23, cy - 1, ACCENT, self.small)
            self.draw_symbol('cheese', x + 62, cy + 6, 4)
            self.label(pocket(m, 'cheese'), x + 72, cy - 1,
                       PALETTE['cheese'], self.small)
            speed = f'SPD {m.get("speed", "?")} / {m.get("facing", "?")}'
            self.label(speed, x + 108, cy - 1, MUTED, self.small, width - 116)
            y += row_h + 5
        if not s.mice:
            self.label('No active mice', x, y, MUTED, self.small)
            y += 25
        m = self.selected_mouse()
        if m is not None:
            y = self.draw_inspector(m, x, y + 4, width)
        self.draw_legend(x, max(y + 8, r.bottom - 82), width)
        self.screen.set_clip(old)

    def draw_inspector(self, m, x, y, width):
        pg = self.pg
        s = self.state
        n = s.numbers.get(m.get('id'), '?')
        pg.draw.line(self.screen, BORDER, (x, y), (x + width, y))
        self.label(f'SELECTED / MOUSE {n}', x, y + 7, MUTED, self.tiny)
        cmd = s.routes.get(self.selected, {})
        self.label(action_label(cmd), x, y + 22, ACCENT, self.medium, width)
        self.label(f'Position {point(m)}', x, y + 44, TEXT, self.small, width)
        gear = m.get('equipment')
        if isinstance(gear, dict):
            eq = ', '.join(str(k) for k, v in gear.items() if v) or 'None'
        else:
            eq = json.dumps(gear, ensure_ascii=True) if gear else 'None'
        self.label('Gear: ' + eq, x, y + 60, MUTED, self.small, width)
        cd = m.get('dashCooldown', '?')
        imm = m.get('immunityTurns', '?')
        self.label(f'Dash CD: {cd} / immune: {imm}', x, y + 76,
                   TEXT, self.small, width)
        moves = s.arena.get('moves') or []
        move = next(
            (v for v in moves if isinstance(v, dict)
             and v.get('mouseId') == self.selected),
            None,
        )
        if move is not None:
            steps = move.get('steps', '?')
            requested = move.get('requested', '?')
            reason = move.get('reason') or 'ok'
            action = move.get('action', '?')
            line = f'Last {action}: {steps}/{requested} {reason}'
            self.label(line, x, y + 92, MUTED, self.small, width)
            return y + 107
        return y + 92

    def draw_legend(self, x, y, width):
        if y + 72 > self.side.bottom:
            return
        self.label('MAP LEGEND', x, y, MUTED, self.tiny)
        for i, (name, text) in enumerate(LEGEND):
            xx = x + (i % 2) * (width // 2)
            yy = y + 16 + (i // 2) * 14
            self.draw_symbol(name, xx + 5, yy + 6, 4)
            self.label(text, xx + 15, yy - 1, MUTED, self.small,
                       width // 2 - 15)

    def draw(self):
        s = self.state
        self.screen.fill(BG)
        age = None
        if self.updated_at is not None:
            age = time.monotonic() - self.updated_at
        self.draw_header(age)
        self.draw_map()
        self.draw_side()
        y = self.map_panel.bottom + 11
        color = MUTED if age is None else hp_color(100 if age < 4 else 20)
        self.pg.draw.circle(self.screen, color, (19, y + 7), 4)
        status = self.status
        if age is not None:
            status += f'  /  Snapshot {age:.1f}s ago'
        self.label(status, 31, y - 2, TEXT, self.small,
                   self.screen.get_width() - 45)
        controls = ('Wheel: zoom   Drag: pan   1-9: select   '
                    'Space: follow   F: fit   M: memory   '
                    'R: routes   Esc: quit')
        self.label(controls, 14, y + 17, MUTED, self.small,
                   self.screen.get_width() - 28)
        self.pg.display.flip()

    def tick(self, fps=30):
        for event in self.pg.event.get():
            self.handle(event)
        if not self.running:
            return False
        for _ in range(32):
            try:
                kind, data = self.inbox.get_nowait()
            except queue.Empty:
                break
            if kind == 'status':
                self.status = data
            else:
                self.update(*data)
        self.draw()
        self.clock.tick(fps)
        return self.running

    def close(self):
        self.running = False
        self.pg.quit()


def main():
    from .preview import main as launch

    launch()


if __name__ == '__main__':
    main()
