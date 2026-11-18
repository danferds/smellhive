Refactor the file bot/exts/backend/error_handler.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long statement
   - DPy: A line with 103 chars in on_command_error exceeds the maximum length of 100 characters.
   - scope: ErrorHandler.on_command_error
   - line: 98

2. Long message chain
   - DPy: A long chain of attributes has 5 chains, more than the recommended 4 chains.
   - scope: ErrorHandler.try_silence
   - line: 166

3. Magic number
   - DPy: Magic number 600 used in handle_api_error.
   - scope: ErrorHandler.handle_api_error
   - line: 384

4. Long message chain
   - DPy: A long chain of attributes has 4 chains, more than the recommended 4 chains.
   - scope: ErrorHandler.handle_unexpected_error
   - line: 401

Only these occurrences are in scope. Edit the files in this repository directly.
