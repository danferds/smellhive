Refactor the file src/testfixtures/comparers.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long parameter list
   - DPy: _compare_mapping has 7 parameters, exceeding the max of 5.
   - scope: _compare_mapping
   - lines: 393-442

2. Complex conditional
   - DPy: A conditional in _compare_mapping has 3 conditions, more than the recommended 2 conditions.
   - scope: _compare_mapping
   - line: 413

3. Long statement
   - DPy: A statement with 151 chars in compare_call exceeds the maximum length of 100 characters.
   - scope: compare_call
   - line: 568

Only these occurrences are in scope. Edit the files in this repository directly.
