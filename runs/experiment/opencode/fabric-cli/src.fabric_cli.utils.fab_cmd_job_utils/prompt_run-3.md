Refactor the file src/fabric_cli/utils/fab_cmd_job_utils.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex conditional
   - DPy: A conditional in _process_schedule_args has 4 conditions, more than the recommended 2 conditions.
   - scope: _process_schedule_args
   - line: 195

2. Complex conditional
   - DPy: A conditional in _process_schedule_args has 3 conditions, more than the recommended 2 conditions.
   - scope: _process_schedule_args
   - line: 196

Only these occurrences are in scope. Edit the files in this repository directly.
