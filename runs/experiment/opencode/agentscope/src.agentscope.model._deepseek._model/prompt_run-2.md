Refactor the file src/agentscope/model/_deepseek/_model.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long statement
   - DPy: A statement with 190 chars in __init__ exceeds the maximum length of 100 characters.
   - scope: DeepSeekChatModel.__init__
   - line: 118

Only these occurrences are in scope. Edit the files in this repository directly.
