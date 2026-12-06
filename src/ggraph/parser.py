from collections.abc import Iterable, Iterator

from more_itertools import peekable

from ggraph.errors import ParserError
from ggraph.lexer import *
from ggraph.tokens import *


def lexeme_to_token(lexeme: Lexeme) -> Token:
    """Parses one simple lexeme (such as an operator or literal) into a token"""
    match lexeme.tag:
        case LexemeType.NumLit:
            return TokenNumLit(lexeme.value)
        case LexemeType.Plus:
            return TokenAdd()
        case LexemeType.Minus:
            return TokenSub()
        case LexemeType.Star:
            return TokenMul()
        case LexemeType.Slash:
            return TokenDiv()
        case LexemeType.Caret:
            return TokenPow()
        case LexemeType.UnaryMinus:
            return TokenNegate()
    raise ParserError(f"Non-simple token provided to lexeme_to_token: {lexeme}")


class Parser:
    lexeme_stream: peekable[Lexeme]
    stack: list[Lexeme]
    output: list[Token]
    last_func_args: int

    def __init__(self, lexeme_stream: Iterable[Lexeme], implicit=False) -> None:
        self.lexeme_stream = peekable(lexeme_stream)
        self.stack = []
        self.output = []
        self.last_func_args = 1
        self.is_implicit = implicit

    def __iter__(self) -> Iterator[Token]:
        return iter(self.parse())

    def parse(self) -> list[Token]:
        if not self.lexeme_stream:
            return self.output

        last_lexeme: Lexeme | None = None
        for lexeme in self.lexeme_stream:
            match lexeme.tag:
                case LexemeType.NumLit:
                    self.parse_numlit(lexeme)
                case LexemeType.Name:
                    self.parse_name(lexeme)
                case LexemeType.Comma:
                    self.parse_comma()
                case LexemeType.OpenParen:
                    self.stack.append(lexeme)
                case LexemeType.CloseParen:
                    self.parse_close_paren(last_lexeme)
                case LexemeType.OpenBracket:
                    self.parse_vector()
                # We have to explicitly catch the close bracket so it doesn't get fed to the operator parser,
                # but we don't actually do anything with it.
                case LexemeType.CloseBracket:
                    pass
                case LexemeType.Minus:
                    self.parse_minus(last_lexeme)
                case LexemeType.Eq:
                    if self.is_implicit:
                        self.parse_implicit_equals()
                    else:
                        self.parse_equals()
                # All of the special operators have now been dealt with,
                # and we can parse the regular operators.
                case _:
                    # Here it is safe to assume, as we have already checked for any other
                    # lexeme types, that lexeme is a LexemeOp. Thus, we change its type.
                    op: LexemeOp = lexeme
                    self.prevent_duplicate_ops()
                    self.parse_op(op)

            last_lexeme = lexeme

        self.reverse_stack_to_output()

        self.output.reverse()
        return self.output

    def parse_equals(self) -> None:
        left_side = self.output[::]
        self.output = []
        body = self.parse()

        match len(left_side):
            case l if l == 1:
                self.parse_var_assign(left_side, body)
            case l if l > 1:
                self.parse_func_def(left_side, body)

    def parse_var_assign(self, left_side: list[Token], body: list[Token]):
        if left_side[0].tag != TokenType.Var:
            raise ParserError("Variable names must be lowercased")

        # Clear the output so the VarAssign token lives alone
        self.output = []
        self.output.append(TokenVarAssign(left_side[0].name, body))

    def parse_func_def(self, left_side: list[Token], body: list[Token]):
        # After this, only the args should remain
        # We must also check to make sure the func_token is actually a FuncCall
        func_token = left_side.pop()
        if func_token.tag != TokenType.FuncCall:
            raise ParserError("Function definition has bad syntax")
        elif len(left_side) != func_token.num_args:
            raise ParserError("Function definition has incorrect number of commas")

        # We also have to check that the args list consists only of variables
        args: list[TokenVar] = left_side[::]
        for tok in left_side:
            if tok.tag != TokenType.Var:
                raise ParserError("Function definition has non-variable argument")

        args_strings = [tok.name for tok in args]

        # Clear the output so that the FuncDef token lives alone
        self.output = []
        self.output.append(TokenFuncDef(func_token.name, args_strings, body))

    def parse_implicit_equals(self):
        # Since this is an implicit equation, we reverse the stack into the output before starting to parse
        # the right hand side.
        self.reverse_stack_to_output()

        left_side = self.output
        self.output = []
        right_side = self.parse()[::-1]

        self.output = left_side + right_side + [TokenSub()]

    def parse_vector(self):
        next_lexeme = self.lexeme_stream.peek(None)
        curr_expression: list[Lexeme] = []
        vec_expressions: list[list[Token]] = []

        while next_lexeme is not None and next_lexeme.tag != LexemeType.CloseBracket:
            if next_lexeme.tag == LexemeType.Comma:
                p = Parser(curr_expression)
                vec_expressions.append(p.parse())
                curr_expression = []
                next(self.lexeme_stream)
            else:
                curr_expression.append(next(self.lexeme_stream))

            next_lexeme = self.lexeme_stream.peek(None)

        # Check to make sure that the vector was closed, but do not consume the trailing closing bracket.
        # The bracket may be used by parse_minus to signal subtraction.
        if next_lexeme is None:
            raise ParserError("Unclosed vec literal")

        # Annoyingly, we have to check to make sure the last expression is appended if there's no trailing comma
        if curr_expression:
            print([str(tok) for tok in curr_expression[::]])
            p = Parser(curr_expression)
            curr_expression = []
            vec_expressions.append(p.parse())

        # The vector of expressions which builds the vector is reversed for the interpreter's convenience
        vec_expressions.reverse()

        self.output.append(TokenVecLit(vec_expressions))

    def parse_close_paren(self, last_lexeme: Lexeme | None) -> None:
        if last_lexeme is not None and last_lexeme.tag == LexemeType.OpenParen:
            raise ParserError("Empty parentheses are not allowed")

        try:
            self.slurp_paren()
            if self.stack.pop().tag != LexemeType.OpenParen:
                raise ParserError(
                    "Unreachable: Non-left-parentheses left found after parsing right parentheses"
                )
            # Since only names representing a function call end up on the stack, that the
            # top of the stack is a name is enough information alone to guess a function
            if self.stack and self.stack[-1].tag == LexemeType.Name:
                # ty really doesn't like this but I don't know a way to signal that this
                # only happens if self.stack.pop().value is guaranteed to be a LexemeName
                stack_top: LexemeName = self.stack.pop()
                self.output.append(TokenFuncCall(stack_top.value, self.last_func_args))
                self.last_func_args = 1
            elif self.last_func_args != 1:
                raise ParserError("Comma inside non-function call")
        except IndexError:
            raise ParserError("Mismatched parentheses")

        self.insert_implicit_multiplication()

    def parse_comma(self) -> None:
        try:
            self.slurp_paren()
            self.last_func_args += 1
        except IndexError:
            raise ParserError("Comma placed outside of parentheses")

    def parse_name(self, lexeme: LexemeName) -> None:
        next_lexeme = self.lexeme_stream.peek(None)

        if lexeme.value[0].isupper():
            if (
                # We raise a ParserError if there is a function call not followed by parens
                # (it's at the end of the stream, or followed by anything other than a openparen)
                not next_lexeme or next_lexeme.tag != LexemeType.OpenParen
            ):
                raise ParserError("Function call is missing parentheses")
            # Only function call lexemes end up on the operator stack
            self.stack.append(lexeme)
        else:
            # ... vars go straight to the output, after checking for implicit multiplication
            self.insert_implicit_multiplication()
            self.output.append(TokenVar(lexeme.value))

    def parse_numlit(self, lexeme: LexemeNumLit) -> None:
        self.insert_implicit_multiplication()
        self.output.append(lexeme_to_token(lexeme))

    def parse_minus(self, last_lexeme: Lexeme | None) -> None:
        if last_lexeme is None or last_lexeme.tag not in [
            LexemeType.NumLit,
            LexemeType.Name,
            LexemeType.CloseParen,
            LexemeType.CloseBracket,
        ]:
            self.stack.append(LexemeUnaryMinus())
        else:
            self.prevent_duplicate_ops()
            self.parse_op(LexemeMinus())

    def parse_op(self, lexeme: LexemeOp) -> None:
        while self.stack_has_precedence(lexeme):
            self.output.append(lexeme_to_token(self.stack.pop()))

        self.stack.append(lexeme)

    def slurp_paren(self) -> None:
        while self.stack[-1].tag != LexemeType.OpenParen:
            self.output.append(lexeme_to_token(self.stack.pop()))

    # !!! NOTE !!! This method can modify the lexeme input stream!
    def insert_implicit_multiplication(self) -> None:
        if self.has_implicit_multiplication():
            self.lexeme_stream.prepend(LexemeStar())

    def has_implicit_multiplication(self) -> bool:
        next_lexeme = self.lexeme_stream.peek(None)
        return next_lexeme is not None and next_lexeme.tag in [
            LexemeType.NumLit,
            LexemeType.Name,
            LexemeType.OpenParen,
        ]

    def prevent_duplicate_ops(self) -> None:
        if self.lexeme_stream.peek().tag in [
            LexemeType.Plus,
            LexemeType.Star,
            LexemeType.Slash,
            LexemeType.Caret,
        ]:
            raise ParserError("Two operators cannot appear in a row")

    def stack_has_precedence(self, op: LexemeOp) -> bool:
        # If there's nothing on the stack, it doesn't have precedence
        if not self.stack:
            return False

        stack_top = self.stack[-1]

        if stack_top.tag == LexemeType.OpenParen:
            return False

        # Now it is safe to assume that the lexeme is an operator, as other prior functions
        # will have made sure that a name will not be found above its corresponding
        # left paren on the stack, so we change its type here via a self-assignment
        stack_top_op: LexemeOp = stack_top

        if stack_top_op.precedence > op.precedence:
            return True

        return (
            stack_top_op.precedence == op.precedence
            and stack_top_op.associativity == LexemeAssociativity.Left
        )

    def reverse_stack_to_output(self):
        # Dump the stack from top to bottom into the output
        for lexeme in self.stack[::-1]:
            # Only simple operators should be left by now.
            if lexeme.tag != LexemeType.OpenParen:
                self.output.append(lexeme_to_token(lexeme))
                # Clear the stack, which is necessary to prevent parse_equals from injecting spurious tokens
        self.stack = []
