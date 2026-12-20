# Week 9 Update — OOP Support

## Goal
Extend the Zara compiler to demonstrate object-oriented programming support: classes, inheritance hierarchies, object creation, and method calls.

## Delivered
- Added `samples/valid/week09_oop.zara` with a three-level class hierarchy:
  - `Animal` (base class with fields and methods)
  - `Dog extends Animal` (inherits methods and overrides `speak`)
  - `Puppy extends Dog` (deeper inheritance and another override)
- Demonstrated:
  - `new Dog()` / `new Puppy()` object creation
  - method calls on object references (`setName`, `getAge`, `speak`, `describe`)
  - inherited field/method access through subclasses
  - subclass-to-superclass assignment (`Animal a = pup;`) and a call through the base reference
- Added `src/week09_demo.py` and wired the `week9` command into `src/main.py`; the demo prints the typed class hierarchy, generated TAC (including `new`, `call_method`, `member_load`, and `member_store`), verification results, and a summary.
- Updated `README.md` with the Week 9 run command and module list.
- Refreshed `docs/architecture.svg` so the generated diagram matches the current source/README.

## Verification
- `python3 -m src.main week9 samples/valid/week09_oop.zara` completes successfully and reports `Verification Status: VALID`.
- Full standard-library test suite passes (`python3 -m unittest discover -s tests`): 99 tests.
