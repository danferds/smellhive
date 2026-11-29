Refactor the file panoptic/core.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method '_run_scan' has a cyclomatic complexity of 28, exceeding the max of 6.
   - scope: Scanner._run_scan
   - lines: 313-494

2. Long method
   - DPy: Method '_run_scan' is too long (165 lines).
   - scope: Scanner._run_scan
   - lines: 313-494

3. Magic number
   - DPy: Magic number 0.1 used in _run_scan.
   - scope: Scanner._run_scan
   - line: 423

4. Missing default
   - DPy: Missing default case in _write_output.
   - scope: Scanner._write_output
   - line: 496

5. Long method
   - DPy: Method '_process_case' is too long (90 lines).
   - scope: Scanner._process_case
   - lines: 521-635

6. Long parameter list
   - DPy: _process_case has 6 parameters, exceeding the max of 5.
   - scope: Scanner._process_case
   - lines: 521-635

Only these occurrences are in scope. Edit the files in this repository directly.
