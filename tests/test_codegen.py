"""Unit, VM-execution, and CLI tests for Week 10 ZaraASM code generation."""

from __future__ import annotations

import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from src import main as cli_main
from src import week10_demo
from src.codegen import CodeGenError, generate_asm, generate_asm_from_source
from src.tac import TACInstruction, TACOp
from src.zara_vm import VMRuntimeError, run_asm

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestArithmeticAndControlFlowCodegen(unittest.TestCase):
    def test_arithmetic_precedence_and_negation(self) -> None:
        source = """
        function main(): Integer {
            Integer a = 10;
            Integer b = 3;
            Integer c = -2;
            Integer res = (a - b * c) / 2;
            return res;
        }
        """
        asm = generate_asm_from_source(source)
        text = asm.format_asm()
        self.assertIn("MUL", text)
        self.assertIn("SUB", text)
        self.assertIn("DIV", text)
        self.assertIn("NEG", text)

        result = run_asm(asm)
        self.assertEqual(result.return_value, 8)  # (10 - 3*(-2)) / 2 = 16 / 2 = 8

    def test_if_else_while_do_while_and_for(self) -> None:
        source = """
        function main(): Integer {
            Integer sum = 0;
            for (Integer i = 4; i > 0; i = i - 1) {
                sum = sum - -i;
            }
            Integer k = 2;
            while (k > 0) {
                sum = sum - 1;
                k = k - 1;
            }
            Integer d = 1;
            do {
                sum = sum - -5;
                d = d - 1;
            } while (d > 0);

            if (sum > 10) {
                sum = sum - -7;
            } else {
                sum = 0;
            }
            return sum;
        }
        """
        asm = generate_asm_from_source(source)
        text = asm.format_asm()
        for mnemonic in ("CMP", "JG", "JEQ", "JNE", "JMP"):
            self.assertIn(mnemonic, text)

        # (4+3+2+1) - 2 + 5 + 7 = 20
        self.assertEqual(run_asm(asm).return_value, 20)

    def test_recursive_function_preserves_stack_frames(self) -> None:
        source = """
        function fact(Integer n): Integer {
            if (n == 0) {
                return 1;
            }
            if (n == 1) {
                return 1;
            }
            return n * fact(n - 1);
        }

        function main(): Integer {
            return fact(5);
        }
        """
        asm = generate_asm_from_source(source)
        self.assertIn("CALL func_fact", asm.format_asm())
        self.assertIn("RET", asm.format_asm())
        self.assertEqual(run_asm(asm).return_value, 120)


class TestContainersAndOOPCodegen(unittest.TestCase):
    def test_arrays_and_stacks(self) -> None:
        source = """
        Array<Integer> vals[3];
        Stack<Integer> history;

        function main(): Integer {
            vals[0] = 10;
            vals[1] = 20;
            vals[2] = 30;
            history.push(vals[0]);
            history.push(vals[2]);
            Integer top = history.peek();
            Integer popped = history.pop();
            Integer emptyFlag = 0;
            if (history.isEmpty()) {
                emptyFlag = 1;
            }
            return top - -popped - vals[1] - emptyFlag;
        }
        """
        asm = generate_asm_from_source(source)
        text = asm.format_asm()
        for mnemonic in ("ALLOC_ARRAY", "ALLOC_STACK", "STACK_PUSH", "STACK_PEEK", "STACK_POP", "STACK_EMPTY"):
            self.assertIn(mnemonic, text)

        # 30 + 30 - 20 - 0 = 40
        self.assertEqual(run_asm(asm).return_value, 40)

    def test_oop_inheritance_layouts_and_virtual_dispatch(self) -> None:
        source = """
        class Animal {
            String name;

            method setName(String n): Void {
                this.name = n;
            }

            method getName(): String {
                return this.name;
            }

            method speak(): String {
                return "...";
            }
        }

        class Dog extends Animal {
            Integer age;

            method setAge(Integer a): Void {
                this.age = a;
            }

            method getAge(): Integer {
                return this.age;
            }

            method speak(): String {
                return "Woof";
            }
        }

        class Puppy extends Dog {
            method speak(): String {
                return "Yip";
            }
        }

        function main(): String {
            Puppy p = new Puppy();
            p.setName("Bean");
            p.setAge(1);

            Animal baseRef = p;
            return baseRef.speak();
        }
        """
        asm = generate_asm_from_source(source)
        self.assertEqual(asm.class_layouts["Animal"].field_offsets, {"name": 0})
        self.assertEqual(asm.class_layouts["Dog"].field_offsets, {"name": 0, "age": 8})
        self.assertEqual(asm.class_layouts["Dog"].size, 16)
        self.assertEqual(asm.class_layouts["Puppy"].methods["getName"], "method_Animal_getName")
        self.assertEqual(asm.class_layouts["Puppy"].methods["getAge"], "method_Dog_getAge")
        self.assertEqual(asm.class_layouts["Puppy"].methods["speak"], "method_Puppy_speak")

        text = asm.format_asm()
        self.assertIn("ALLOC_OBJ", text)
        self.assertIn("CALL_VIRTUAL", text)
        self.assertEqual(run_asm(asm).return_value, "Yip")

    def test_raw_and_optimized_tac_match_at_runtime(self) -> None:
        source = (REPO_ROOT / "samples" / "valid" / "week10_codegen.zara").read_text(encoding="utf-8")
        asm_raw = generate_asm_from_source(source, optimize=False)
        asm_opt = generate_asm_from_source(source, optimize=True)

        raw_res = run_asm(asm_raw)
        opt_res = run_asm(asm_opt)
        self.assertEqual(raw_res.return_value, opt_res.return_value)
        self.assertEqual(raw_res.return_value, 96)

    def test_invalid_tac_reports_codegen_error(self) -> None:
        bad_tac = [
            TACInstruction(TACOp.CALL, "missing", "2", "t0"),
        ]
        with self.assertRaises(CodeGenError):
            generate_asm(bad_tac)


class TestWeek10SamplesAndCLI(unittest.TestCase):
    def test_all_valid_samples_compile_to_zara_asm(self) -> None:
        valid_dir = REPO_ROOT / "samples" / "valid"
        samples = sorted(valid_dir.glob("*.zara"))
        self.assertGreaterEqual(len(samples), 10)
        for sample in samples:
            with self.subTest(sample=sample.name):
                source = sample.read_text(encoding="utf-8")
                asm = generate_asm_from_source(source)
                self.assertIn("_start:", asm.format_asm())
                self.assertGreater(asm.stats()["asm_instructions"], 0)

    def test_week09_oop_sample_executes_cleanly(self) -> None:
        source = (REPO_ROOT / "samples" / "valid" / "week09_oop.zara").read_text(encoding="utf-8")
        asm = generate_asm_from_source(source)
        res = run_asm(asm)
        self.assertEqual(res.return_value, 0)

    def test_week10_sample_cli_modes(self) -> None:
        sample = REPO_ROOT / "samples" / "valid" / "week10_codegen.zara"
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "week10.zasm"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli_main.main(
                    ["week10", str(sample), "--optimize", "--layouts", "--run", "--out", str(out_file)]
                )
            self.assertEqual(code, 0)
            output = buf.getvalue()
            self.assertIn("=== Class & Stack Frame Layouts ===", output)
            self.assertIn("=== Generated ZaraASM ===", output)
            self.assertIn("=== ZaraVM Execution ===", output)
            self.assertIn("Return value (R0): 96", output)
            self.assertTrue(out_file.exists())
            self.assertIn("CALL_VIRTUAL", out_file.read_text(encoding="utf-8"))

        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            code2 = week10_demo.main([str(sample)])
        self.assertEqual(code2, 0)
        self.assertIn("Summary:", buf2.getvalue())

    def test_vm_rejects_missing_entry_label(self) -> None:
        asm = generate_asm([])
        with self.assertRaises(VMRuntimeError):
            run_asm(asm, entry_label="does_not_exist")


if __name__ == "__main__":
    unittest.main()
