from ggraph.errors import InterpreterError


def safePow(base: complex, power: complex) -> complex:
    ans = base**power
    if isinstance(ans, (int, float, complex)):
        return ans
    raise InterpreterError("Invalid arguments to pow")

class Vector:
    items: list[Num]

    def __init__(self, items: list[Num]):
        self.items = items

    def __len__(self) -> int:
        return len(self.items)

    def __str__(self) -> str:
        return f"[{','.join(str(x) for x in self.items)}]"


type Num = complex | Vector


def num_add(a: Num, b: Num) -> Num:
    match (a, b):
        case (Vector(), Vector()):
            if len(a) != len(b):
                raise InterpreterError(
                    f"Vector dimension mismatch: cannot add {a} with dimension {len(a)} with {b} with dimension {len(b)}"
                )

            return Vector([num_add(x, y) for (x, y) in zip(a.items, b.items)])
        case (int() | float() | complex(), int() | float() | complex()):
            return a + b

    raise InterpreterError(
        f"Invalid types for addition: {a} of type {type(a).__name__} cannot be added to {b} of type {type(b).__name__}"
    )


def num_sub(a: Num, b: Num) -> Num:
    match (a, b):
        case (Vector(), Vector()):
            if len(a) != len(b):
                raise InterpreterError(
                    f"Vector dimension mismatch: cannot subtract {a} with dimension {len(a)} with {b} with dimension {len(b)}"
                )

            return Vector([num_sub(x, y) for (x, y) in zip(a.items, b.items)])
        case (int() | float() | complex(), int() | float() | complex()):
            return a - b

    raise InterpreterError(
        f"Invalid types for subtraction: {a} of type {type(a).__name__} cannot be subtracted with {b} of type {type(b).__name__}"
    )


def num_mul(a: Num, b: Num) -> Num:
    match (a, b):
        case (Vector(), int() | float() | complex()):
            return Vector([num_mul(x, b) for x in a.items])
        case (int() | float() | complex(), Vector()):
            return Vector([num_mul(a, y) for y in b.items])
        case (int() | float() | complex(), int() | float() | complex()):
            return a * b

    raise InterpreterError(
        f"Invalid types for multiplication: {a} of type {type(a).__name__} cannot be multiplied with {b} of type {type(b).__name__}"
    )


def num_div(a: Num, b: Num) -> Num:
    match (a, b):
        case (Vector(), int() | float() | complex()):
            return Vector([num_div(x, b) for x in a.items])
        case (int() | float() | complex(), Vector()):
            return Vector([num_div(a, y) for y in b.items])
        case (int() | float() | complex(), int() | float() | complex()):
            return a / b

    raise InterpreterError(
        f"Invalid types for division: {a} of type {type(a).__name__} cannot be divided with {b} of type {type(b).__name__}"
    )

def num_pow(a: Num, b: Num) -> Num:
    match (a, b):
        case (Vector(), int() | float() | complex()):
            return Vector([num_pow(x, b) for x in a.items])
        case (int() | float() | complex(), Vector()):
            return Vector([num_pow(a, y) for y in b.items])
        case (int() | float() | complex(), int() | float() | complex()):
            return safePow(a, b)

    raise InterpreterError(
        f"Invalid types for exponentiation: {a} of type {type(a).__name__} cannot be exponentiated with {b} of type {type(b).__name__}"
    )