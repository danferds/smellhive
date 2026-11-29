Refactor the file EvoScientist/commands/implementation/schedule.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long statement
   - DPy: A line with 104 chars in execute exceeds the maximum length of 100 characters.
   - scope: ScheduleCommand.execute
   - line: 42

Only these occurrences are in scope. Edit the files in this repository directly.
