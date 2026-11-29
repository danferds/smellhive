Refactor the file EvoScientist/cli/rich_command_ui.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Magic number
   - DPy: Magic number 40 used in wait_for_thread_pick.
   - scope: RichCLICommandUI.wait_for_thread_pick
   - line: 150

Only these occurrences are in scope. Edit the files in this repository directly.
