Refactor the file src/agentscope/tts/_dashscope/_model.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method '_parse_into_async_generator' has a cyclomatic complexity of 11, exceeding the max of 6.
   - scope: DashScopeTTSModel._parse_into_async_generator
   - lines: 179-251

Only these occurrences are in scope. Edit the files in this repository directly.
