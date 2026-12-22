"""Week 10 Machine Code Generation (ZaraASM) demo runner."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

from src.codegen import CodeGenError, generate_asm
from src.lexer import Lexer, format_errors as format_lex_errors
from src.optimizer import optimize_tac
from src.parser import Parser, format_errors as format_parse_errors
from src.semantic_analyzer import SemanticAnalyzer, format_errors as format_semantic_errors
from src.symbol_table import SymbolTable
from src.tac import TACError, TACGenerator
from src.zara_vm import VMRuntimeError, run_asm


def run_demo(
    source_path: Path,
    *,
    optimize: bool = False,
    show_layouts: bool = False,
    execute: bool = False,
    output_path: Optional[Path] = None,
) -> int:
    """Compile a Zara file through to ZaraASM and optionally execute it."""
    source_text = source_path.read_text(encoding="utf-8")
    lexer = Lexer(source_text)
    tokens = lexer.tokenize(raise_on_error=False)

    stage = "Week 8 Optimized TAC" if optimize else "Week 7 TAC"
    print(f"Week 10 Machine Code Generation Output ({source_path}, from {stage})\n")
    if lexer.errors:
        print(f"Lexical errors found: {len(lexer.errors)}")
        print(format_lex_errors(lexer.errors))
        return 1

    symbol_table = SymbolTable()
    parser = Parser(tokens, source=source_text, symbol_table=symbol_table)
    program = parser.parse(raise_on_error=False)
    if parser.errors:
        print(f"Syntax errors found: {len(parser.errors)}")
        print(format_parse_errors(parser.errors))
        return 1

    sem_result = SemanticAnalyzer(program, source=source_text, raise_on_error=False).analyze()
    if sem_result.errors:
        print(f"Semantic errors found: {len(sem_result.errors)}")
        print(format_semantic_errors(sem_result.errors))
        return 1

    generator = TACGenerator(symbol_table=symbol_table, semantic_result=sem_result)
    try:
        tac_program = generator.generate(program, verify=True)
    except TACError as exc:
        print(f"TAC generation error: {exc}")
        return 1

    if optimize:
        try:
            tac_input = optimize_tac(tac_program, verify=True)
        except RuntimeError as exc:
            print(f"Optimization error: {exc}")
            return 1
    else:
        tac_input = tac_program

    try:
        asm_program = generate_asm(tac_input)
    except CodeGenError as exc:
        print(f"Code generation error: {exc}")
        return 1

    if show_layouts:
        print("=== Class & Stack Frame Layouts ===")
        print(asm_program.format_layouts())
        print()

    asm_text = asm_program.format_asm()
    print("=== Generated ZaraASM ===")
    print(asm_text)

    if output_path is not None:
        output_path.write_text(asm_text + "\n", encoding="utf-8")
        print(f"\nWrote ZaraASM output to {output_path}")

    if execute:
        print("\n=== ZaraVM Execution ===")
        try:
            vm_result = run_asm(asm_program)
        except VMRuntimeError as exc:
            print(f"VM runtime error: {exc}")
            return 1
        print(f"Return value (R0): {vm_result.return_value}")
        print(f"Instructions executed: {vm_result.steps}")
        if vm_result.globals_state:
            summary = ", ".join(f"{k}={v}" for k, v in vm_result.globals_state.items())
            print(f"Globals: {summary}")

    st = asm_program.stats()
    print(
        f"\nSummary: {st['tac_instructions']} TAC -> {st['asm_instructions']} ZaraASM instruction(s), "
        f"{st['labels']} label(s), {st['registers']} reg(s), {st['classes']} class(es), "
        f"{st['frames']} frame(s), {st['strings']} string(s), {st['globals']} global(s)."
    )
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run Week 10 Zara machine code generation demo.")
    parser.add_argument(
        "source",
        nargs="?",
        default="samples/valid/week10_codegen.zara",
        help="Path to the Zara source file.",
    )
    parser.add_argument(
        "--optimize",
        action="store_true",
        default=False,
        help="Run Week 8 TAC optimizations before lowering to ZaraASM.",
    )
    parser.add_argument(
        "--layouts",
        action="store_true",
        default=False,
        help="Print class field/vtable layouts and subprogram stack frames.",
    )
    parser.add_argument(
        "--run",
        dest="execute",
        action="store_true",
        default=False,
        help="Execute the generated ZaraASM on the lightweight ZaraVM verifier.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional output file path for the generated ZaraASM listing.",
    )
    args = parser.parse_args(argv)
    return run_demo(
        Path(args.source),
        optimize=args.optimize,
        show_layouts=args.layouts,
        execute=args.execute,
        output_path=args.out,
    )


if __name__ == "__main__":
    raise SystemExit(main())
