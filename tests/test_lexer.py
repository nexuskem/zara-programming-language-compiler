"""Unit and sample integration tests for the Week 2 Zara lexer."""

from __future__ import annotations

from pathlib import Path
import unittest

from src.lexer import (
    KEYWORDS,
    Lexer,
    LexerError,
    TokenType,
    format_errors,
    format_tokens,
    tokenize,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
VALID_WEEK01 = ROOT_DIR / "samples" / "valid" / "week01_symbols.zara"
VALID_WEEK02 = ROOT_DIR / "samples" / "valid" / "week02_lexer.zara"
INVALID_ERRORS = ROOT_DIR / "samples" / "invalid" / "week02_lexical_errors.zara"
INVALID_COMMENT = ROOT_DIR / "samples" / "invalid" / "week02_unclosed_comment.zara"


class TestLexerTokens(unittest.TestCase):
    def test_keywords_and_types_case_sensitivity(self) -> None:
        source = "Integer Float String Array Stack Void if else do while for function method class extends new return this super integer If"
        tokens = tokenize(source)
        types = [tok.type for tok in tokens[:-1]]

        expected = [
            TokenType.INTEGER,
            TokenType.FLOAT,
            TokenType.STRING,
            TokenType.ARRAY,
            TokenType.STACK,
            TokenType.VOID,
            TokenType.IF,
            TokenType.ELSE,
            TokenType.DO,
            TokenType.WHILE,
            TokenType.FOR,
            TokenType.FUNCTION,
            TokenType.METHOD,
            TokenType.CLASS,
            TokenType.EXTENDS,
            TokenType.NEW,
            TokenType.RETURN,
            TokenType.THIS,
            TokenType.SUPER,
            TokenType.IDENTIFIER,
            TokenType.IDENTIFIER,
        ]
        self.assertEqual(types, expected)
        self.assertEqual(tokens[-1].type, TokenType.EOF)

    def test_keyword_prefix_identifiers_stay_identifiers(self) -> None:
        tokens = tokenize("ifFlag forIndex returnCode _helper IntegerValue")
        for tok in tokens[:-1]:
            self.assertEqual(tok.type, TokenType.IDENTIFIER)

    def test_longest_match_operators_and_delimiters(self) -> None:
        tokens = tokenize("a == b = c * d / e - f > g; Array<Integer> arr[0]; obj.val(x, y): Void {}")
        types = [tok.type for tok in tokens[:-1]]
        self.assertEqual(
            types,
            [
                TokenType.IDENTIFIER,
                TokenType.EQ,
                TokenType.IDENTIFIER,
                TokenType.ASSIGN,
                TokenType.IDENTIFIER,
                TokenType.MUL,
                TokenType.IDENTIFIER,
                TokenType.DIV,
                TokenType.IDENTIFIER,
                TokenType.MINUS,
                TokenType.IDENTIFIER,
                TokenType.GT,
                TokenType.IDENTIFIER,
                TokenType.SEMICOLON,
                TokenType.ARRAY,
                TokenType.LT,
                TokenType.INTEGER,
                TokenType.GT,
                TokenType.IDENTIFIER,
                TokenType.LBRACKET,
                TokenType.INT_LITERAL,
                TokenType.RBRACKET,
                TokenType.SEMICOLON,
                TokenType.IDENTIFIER,
                TokenType.DOT,
                TokenType.IDENTIFIER,
                TokenType.LPAREN,
                TokenType.IDENTIFIER,
                TokenType.COMMA,
                TokenType.IDENTIFIER,
                TokenType.RPAREN,
                TokenType.COLON,
                TokenType.VOID,
                TokenType.LBRACE,
                TokenType.RBRACE,
            ],
        )

    def test_literals_and_decoded_values(self) -> None:
        source = r'Integer a = 42; Float b = 3.14; String s = "hi \"Zara\"\\n\t";'
        tokens = tokenize(source)
        int_tok = next(t for t in tokens if t.type == TokenType.INT_LITERAL)
        float_tok = next(t for t in tokens if t.type == TokenType.FLOAT_LITERAL)
        str_tok = next(t for t in tokens if t.type == TokenType.STRING_LITERAL)

        self.assertEqual(int_tok.lexeme, "42")
        self.assertEqual(int_tok.literal, 42)
        self.assertEqual(float_tok.lexeme, "3.14")
        self.assertEqual(float_tok.literal, 3.14)
        self.assertEqual(str_tok.literal, 'hi "Zara"\\n\t')

    def test_comments_whitespace_and_positions(self) -> None:
        source = (
            "// first line comment\n"
            "  Integer x = 5; /* inline */\n"
            "/* multi\n"
            "   line */ Float y = 1.5;\n"
        )
        tokens = tokenize(source)
        positions = [(t.type, t.lexeme, t.line, t.column) for t in tokens]
        self.assertEqual(
            positions,
            [
                (TokenType.INTEGER, "Integer", 2, 3),
                (TokenType.IDENTIFIER, "x", 2, 11),
                (TokenType.ASSIGN, "=", 2, 13),
                (TokenType.INT_LITERAL, "5", 2, 15),
                (TokenType.SEMICOLON, ";", 2, 16),
                (TokenType.FLOAT, "Float", 4, 12),
                (TokenType.IDENTIFIER, "y", 4, 18),
                (TokenType.ASSIGN, "=", 4, 20),
                (TokenType.FLOAT_LITERAL, "1.5", 4, 22),
                (TokenType.SEMICOLON, ";", 4, 25),
                (TokenType.EOF, "", 5, 1),
            ],
        )


class TestLexerErrors(unittest.TestCase):
    def test_bad_characters_raise_with_location(self) -> None:
        with self.assertRaises(LexerError) as ctx:
            tokenize("Integer a = 1 + 2;\nString b = @;")

        errors = ctx.exception.errors
        self.assertEqual(len(errors), 2)
        self.assertEqual((errors[0].line, errors[0].column, errors[0].lexeme), (1, 15, "+"))
        self.assertEqual((errors[1].line, errors[1].column, errors[1].lexeme), (2, 12, "@"))

    def test_malformed_numbers_detected(self) -> None:
        bad_cases = ["12.", ".5", "12.3.4", "42abc", "3.14f"]
        for expr in bad_cases:
            with self.subTest(expr=expr):
                with self.assertRaises(LexerError) as ctx:
                    tokenize(f"x = {expr};")
                self.assertEqual(len(ctx.exception.errors), 1)
                self.assertEqual(ctx.exception.errors[0].lexeme, expr)
                self.assertEqual(ctx.exception.errors[0].column, 5)

    def test_unclosed_string_literal_detected(self) -> None:
        source = 'String name = "unclosed\nInteger ok = 1;'
        lexer = Lexer(source)
        tokens = lexer.tokenize(raise_on_error=False)

        self.assertEqual(len(lexer.errors), 1)
        err = lexer.errors[0]
        self.assertEqual((err.line, err.column), (1, 15))
        self.assertIn("Unterminated string", err.message)
        # Scanning recovers on the next line.
        self.assertTrue(any(t.type == TokenType.INTEGER and t.line == 2 for t in tokens))

    def test_unclosed_block_comment_detected(self) -> None:
        source = INVALID_COMMENT.read_text(encoding="utf-8")
        with self.assertRaises(LexerError) as ctx:
            tokenize(source)

        self.assertEqual(len(ctx.exception.errors), 1)
        self.assertEqual((ctx.exception.errors[0].line, ctx.exception.errors[0].column), (4, 1))
        self.assertIn("block comment", ctx.exception.errors[0].message)


class TestWeek02SampleFiles(unittest.TestCase):
    def test_valid_week01_and_week02_samples(self) -> None:
        w1_tokens = tokenize(VALID_WEEK01.read_text(encoding="utf-8"))
        self.assertGreater(len(w1_tokens), 10)

        w2_tokens = tokenize(VALID_WEEK02.read_text(encoding="utf-8"))
        seen_types = {tok.type for tok in w2_tokens}
        for kw_type in KEYWORDS.values():
            self.assertIn(kw_type, seen_types)
        for expected_type in (
            TokenType.IDENTIFIER,
            TokenType.INT_LITERAL,
            TokenType.FLOAT_LITERAL,
            TokenType.STRING_LITERAL,
            TokenType.EQ,
            TokenType.ASSIGN,
            TokenType.MUL,
            TokenType.DIV,
            TokenType.MINUS,
            TokenType.GT,
            TokenType.LT,
            TokenType.SEMICOLON,
            TokenType.COMMA,
            TokenType.COLON,
            TokenType.DOT,
            TokenType.LPAREN,
            TokenType.RPAREN,
            TokenType.LBRACE,
            TokenType.RBRACE,
            TokenType.LBRACKET,
            TokenType.RBRACKET,
            TokenType.EOF,
        ):
            self.assertIn(expected_type, seen_types)

        table_text = format_tokens(w2_tokens)
        self.assertIn("INTEGER", table_text)
        self.assertIn("<EOF>", table_text)

    def test_invalid_sample_reports_all_errors(self) -> None:
        lexer = Lexer(INVALID_ERRORS.read_text(encoding="utf-8"))
        tokens = lexer.tokenize(raise_on_error=False)

        self.assertEqual(tokens[-1].type, TokenType.EOF)
        self.assertEqual(len(lexer.errors), 8)
        rendered = format_errors(lexer.errors)
        self.assertIn("line 3", rendered)
        self.assertIn("line 9", rendered)
        self.assertIn("line 10", rendered)


if __name__ == "__main__":
    unittest.main()
