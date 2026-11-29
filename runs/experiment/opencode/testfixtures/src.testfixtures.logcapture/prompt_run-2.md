Refactor the file src/testfixtures/logcapture.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long Lambda Function
   - DPy: A Lambda with 88 chars in build_actual_extractor exceeds the maximum length of 80 characters.
   - scope: build_actual_extractor
   - line: 60

2. Long statement
   - DPy: A line with 169 chars in atexit exceeds the maximum length of 100 characters.
   - scope: LogCapture.atexit
   - line: 208

Only these occurrences are in scope. Edit the files in this repository directly.
