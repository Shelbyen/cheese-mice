from __future__ import annotations

from abc import ABC, abstractmethod


class Material:
    def __init__(self, cost):
        self.cost = cost


class Solver(ABC):
    @abstractmethod
    def step(self, state):
        ...
