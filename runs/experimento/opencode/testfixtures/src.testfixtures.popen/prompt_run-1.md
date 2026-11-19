Refactor the file src/testfixtures/popen.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Magic number
   - DPy: Magic number 1234 used in __init__.
   - scope: PopenBehaviour.__init__
   - line: 56

2. Long parameter list
   - DPy: _resolve_behaviour has 6 parameters, exceeding the max of 5.
   - scope: MockPopen._resolve_behaviour
   - lines: 272-286

3. Long parameter list
   - DPy: set_default has 6 parameters, exceeding the max of 5.
   - scope: MockPopen.set_default
   - lines: 308-323

Only these occurrences are in scope. Edit the files in this repository directly.
