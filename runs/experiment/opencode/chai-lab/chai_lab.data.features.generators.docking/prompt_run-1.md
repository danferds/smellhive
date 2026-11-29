Refactor the file chai_lab/data/features/generators/docking.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Magic number
   - DPy: Magic number 16.0 used in __init__.
   - scope: DockingRestraintGenerator.__init__
   - line: 105

2. Long parameter list
   - DPy: _generate has 8 parameters, exceeding the max of 5.
   - scope: DockingRestraintGenerator._generate
   - lines: 176-204

Only these occurrences are in scope. Edit the files in this repository directly.
