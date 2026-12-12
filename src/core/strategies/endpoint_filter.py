from domain.models.action import Move


class EndpointFilter:
    """Не заканчивать ход на клетке, куда уже идёт другая своя мышь."""

    def prepare(self, ctx):
        pass

    def apply(self, ctx, mouse, move):
        path = move.path
        reserved = (ctx.occupied - {mouse.position}) | ctx.endpoints
        reserved |= ctx.enemy_positions | ctx.danger
        while path and path[-1] in reserved:
            path = path[:-1]
        return move if len(path) == len(move.path) else Move(mouse.id, path)
