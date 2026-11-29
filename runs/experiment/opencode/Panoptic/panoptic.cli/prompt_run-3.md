Refactor the file panoptic/cli.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long statement
   - DPy: A statement with 107 chars in parse_args exceeds the maximum length of 100 characters.
   - scope: parse_args
   - line: 92

2. Long statement
   - DPy: A statement with 106 chars in parse_args exceeds the maximum length of 100 characters.
   - scope: parse_args
   - line: 111

3. Magic number
   - DPy: Magic number 2 used in run.
   - scope: run
   - line: 444

4. Complex conditional
   - DPy: A conditional in run has 3 conditions, more than the recommended 2 conditions.
   - scope: run
   - line: 471

Only these occurrences are in scope. Edit the files in this repository directly.
