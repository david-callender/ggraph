from ggraph.errors import InterpreterError

type Num = complex


class Vector:
    items: list[complex]

    def __init__(self, items: list[complex]):
        self.items = items

    def __len__(self) -> int:
        return len(self.items)

    def __add__(self, other: Vector):
        if len(self) != len(other):
            raise InterpreterError("Vector dimension mismatch")

        new_items = [a + b for (a, b) in zip(self.items, other.items)]
        return Vector(new_items)
