Refactor the file bot/exts/filtering/_settings_types/actions/infraction_and_notification.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long parameter list
   - DPy: invoke has 6 parameters, exceeding the max of 5.
   - scope: Infraction.invoke
   - lines: 83-124

Only these occurrences are in scope. Edit the files in this repository directly.
