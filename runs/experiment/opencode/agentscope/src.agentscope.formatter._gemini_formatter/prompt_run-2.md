Refactor the file src/agentscope/formatter/_gemini_formatter.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method 'format' has a cyclomatic complexity of 27, exceeding the max of 6.
   - scope: GeminiChatFormatter.format
   - lines: 131-284

2. Missing default
   - DPy: Missing default case in format.
   - scope: GeminiMultiAgentFormatter.format
   - line: 329

Only these occurrences are in scope. Edit the files in this repository directly.
