import dataclasses


@dataclasses.dataclass
class Mouse:
    mouse_pos: tuple[int, int]
    bag: tuple[int, int]
