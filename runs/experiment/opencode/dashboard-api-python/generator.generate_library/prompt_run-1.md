Refactor the file generator/generate_library.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex conditional
   - DPy: A conditional in generate_standard_and_async_functions has 3 conditions, more than the recommended 2 conditions.
   - scope: generate_standard_and_async_functions
   - line: 420

2. Long identifier
   - DPy: Identifier'generate_action_batch_functions' exceeds the maximum length of 30 characters.
   - scope: generate_action_batch_functions
   - line: 530

3. Missing default
   - DPy: Missing default case in generate_action_batch_functions.
   - scope: generate_action_batch_functions
   - line: 530

4. Complex conditional
   - DPy: A conditional in generate_action_batch_functions has 3 conditions, more than the recommended 2 conditions.
   - scope: generate_action_batch_functions
   - line: 660

Only these occurrences are in scope. Edit the files in this repository directly.
