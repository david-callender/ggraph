import math
from typing import assert_never

from ggraph.builtins import construct_builtin_map
from ggraph.errors import InterpreterError
from ggraph.parser import TokenVarAssignEnd
from ggraph.tokens import Token, TokenFuncEnd, TokenType
from ggraph.types import Num, Vector, num_add, num_div, num_mul, num_pow, num_sub


class RuntimeFunc:
    name: str
    args: list[str]
    body: list[Token]

    def __init__(self, name: str, args: list[str], body: list[Token]):
        self.name = name
        self.args = args
        self.body = body


class Env:
    parent: Env | None
    vars: dict[str, Num]
    funcs: dict[str, RuntimeFunc]

    def __init__(self, parent: Env | None):
        self.parent = parent
        self.vars = {
            "i": 1j,
            "e": math.e,
        }
        self.funcs = {}

    def search_var(self, name: str) -> Num | None:
        env = self
        while env is not None:
            if name in env.vars:
                return env.vars[name]
            env = env.parent

    def search_funcs(self, name: str) -> RuntimeFunc | None:
        env = self
        while env is not None:
            if name in env.funcs:
                return env.funcs[name]
            env = env.parent


def interpret(program: list[Token], start_env: Env) -> Num | None:
    builtins = construct_builtin_map()

    stack = []

    def pop_float() -> float:
        if len(stack) == 0:
            raise InterpreterError(
                "misaligned stack, tried to pop a float from an empty stack"
            )
        value = stack.pop()
        if isinstance(value, (int, float)):
            return value

        raise InterpreterError(
            f"expected float, got {value} of type {type(value).__name__}"
        )

    def pop_int() -> int:
        if len(stack) == 0:
            raise InterpreterError(
                "misaligned stack, tried to pop an int from an empty stack"
            )
        value = stack.pop()
        if isinstance(value, (int, float)):
            int_value = int(value)
            if value != float(int_value):
                raise InterpreterError(
                    f"Expected int to function {builtin.name}, got {value}"
                )

            return int_value

        raise InterpreterError(
            f"expected int, got {value} of type {type(value).__name__}"
        )

    def pop_complex() -> complex:
        if len(stack) == 0:
            raise InterpreterError(
                "misaligned stack, tried to pop a complex number from an empty stack"
            )

        value = stack.pop()
        if isinstance(value, (int, float, complex)):
            return value

        raise InterpreterError(
            f"expected complex, got {value} of type {type(value).__name__}"
        )

    def pop_vector() -> Vector:
        if len(stack) == 0:
            raise InterpreterError(
                "misaligned stack, tried to pop a vector from an empty stack"
            )

        value = stack.pop()
        if isinstance(value, Vector):
            return value

        raise InterpreterError(
            f"expected vector, got {value} of type {type(value).__name__}"
        )

    def pop_num() -> Num:
        if len(stack) == 0:
            raise InterpreterError(
                "misaligned stack, tried to pop a value from an empty stack"
            )

        return stack.pop()

    env = start_env

    while len(program) != 0:
        token = program.pop()
        match token.tag:
            case TokenType.NumLit:
                stack.append(token.value)

            case TokenType.Var:
                value = env.search_var(token.name)
                if value is None:
                    raise InterpreterError(f"Couldn't find variable {token.name}")
                stack.append(value)

            case TokenType.Add:
                a = pop_num()
                b = pop_num()
                stack.append(num_add(b, a))
                # stack.append(b + a)

            case TokenType.Sub:
                a = pop_num()
                b = pop_num()
                stack.append(num_sub(b, a))

            case TokenType.Mul:
                a = pop_num()
                b = pop_num()
                stack.append(num_mul(b, a))

            case TokenType.Div:
                a = pop_num()
                b = pop_num()
                stack.append(num_div(b, a))

            case TokenType.Pow:
                a = pop_num()
                b = pop_num()
                stack.append(num_pow(b, a))

            case TokenType.FuncCall:
                if token.name in builtins:
                    builtin = builtins[token.name]

                    match builtin.typed_impl:
                        case ("float->float", impl):
                            stack.append(impl(pop_float()))
                        case ("float->int", impl):
                            stack.append(impl(pop_float()))
                        case ("float,float->float", impl):
                            a = pop_float()
                            b = pop_float()
                            stack.append(impl(b, a))
                        case ("float,int->float", impl):
                            a = pop_int()
                            b = pop_float()
                            stack.append(impl(b, a))
                        case ("int,int->float", impl):
                            a = pop_int()
                            b = pop_int()
                            stack.append(impl(b, a))
                        case ("complex->float", impl):
                            stack.append(impl(pop_complex()))
                        case ("complex->complex", impl):
                            stack.append(impl(pop_complex()))
                        case ("complex,complex->complex", impl):
                            a = pop_complex()
                            b = pop_complex()
                            stack.append(impl(b, a))
                        case ("Vector,int->Num", impl):
                            a = pop_int()
                            b = pop_vector()
                            stack.append(impl(b, a))
                        case _:
                            assert_never(builtin.typed_impl)

                else:
                    func_object = env.search_funcs(token.name)
                    if func_object is None:
                        raise InterpreterError(f"Failed to find function {token.name}")

                    new_env = Env(env)
                    for arg_type in func_object.args:
                        value = stack.pop()
                        new_env.vars[arg_type] = value

                    program.append(TokenFuncEnd())
                    program.extend(func_object.body)
                    env = new_env

            case TokenType.FuncEnd:
                if env.parent is None:
                    raise InterpreterError("misaligned env stack")
                env = env.parent

            case TokenType.FuncDef:
                func_object = RuntimeFunc(token.name, token.args, token.body)
                env.funcs[token.name] = func_object

            case TokenType.Negate:
                a = pop_float()
                stack.append(-a)

            case TokenType.VarAssign:
                program.append(TokenVarAssignEnd(token.name))
                program.extend(token.body)

            case TokenType.VarAssignEnd:
                env.vars[token.name] = stack[-1]

            case TokenType.VecLit:
                if not token.init:
                    token.evaluated.append(pop_complex())

                token.init = False

                if len(token.items) == 0:
                    stack.append(Vector(token.evaluated))
                else:
                    next_unevaluated = token.items.pop()
                    program.append(token)
                    program.extend(next_unevaluated)

            case _:
                assert_never(token.tag)

    if len(stack) == 0:
        return None
    else:
        return stack[0]
