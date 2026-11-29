Refactor the file src/agentscope/formatter/_deepseek_formatter.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Missing default
   - DPy: Missing default case in format.
   - scope: DeepSeekMultiAgentFormatter.format
   - line: 224

Only these occurrences are in scope. Edit the files in this repository directly.
