Refactor the file bot/exts/info/codeblock/_parsing.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex conditional
   - DPy: A conditional in find_faulty_code_blocks has 3 conditions, more than the recommended 2 conditions.
   - scope: find_faulty_code_blocks
   - line: 99

2. Complex conditional
   - DPy: A conditional in find_faulty_code_blocks has 3 conditions, more than the recommended 2 conditions.
   - scope: find_faulty_code_blocks
   - line: 108

Only these occurrences are in scope. Edit the files in this repository directly.
