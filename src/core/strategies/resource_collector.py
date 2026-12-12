from enum import Enum


class FreeType(Enum):
    COIN = -1
    CHEESE = 0
    CAP = 1
    ARMOR = 2
    BOOTS = 3
    BELT = 4


class ResourceCollector:
    def __init__(self, global_map):
        self.global_map = global_map
        self.cell_priority_map = {}

    def set_priority_to_goal(self, mouse, cell_pos, cell) -> float:
        if mouse.is_full(cell):
            return 0

        k = 0
        match cell:
            case FreeType.COIN:
                k = 3
            case FreeType.CHEESE:
                k = 2
            case _:
                k = int(cell)

        path = self.global_map.find_path(mouse.pos, cell_pos)

        if not path:
            return 0.0

        distance = max(1, len(path) - 1)

        return k / distance

    def collect(self, mouse):
        priority_list = [(pos, cell_type) for pos, cell_type in self.global_map.game_map.items()]
        priority_list.sort(key=lambda p: self.set_priority_to_goal(mouse, p[0], p[1]), reverse=True)
        return self.global_map.find_path(mouse.pos, priority_list[0][0])
