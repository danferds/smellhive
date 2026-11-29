Refactor the file EvoScientist/stream/display.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex conditional
   - DPy: A conditional in create_streaming_display has 3 conditions, more than the recommended 2 conditions.
   - scope: create_streaming_display
   - line: 688

2. Magic number
   - DPy: Magic number 3 used in create_streaming_display.
   - scope: create_streaming_display
   - line: 821

Only these occurrences are in scope. Edit the files in this repository directly.
