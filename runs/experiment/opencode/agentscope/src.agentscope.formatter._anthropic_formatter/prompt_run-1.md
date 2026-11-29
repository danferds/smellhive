Refactor the file src/agentscope/formatter/_anthropic_formatter.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method '_format_messages' has a cyclomatic complexity of 35, exceeding the max of 6.
   - scope: _AnthropicFormatterBase._format_messages
   - lines: 32-275

2. Missing default
   - DPy: Missing default case in format.
   - scope: AnthropicMultiAgentFormatter.format
   - line: 420

Only these occurrences are in scope. Edit the files in this repository directly.
