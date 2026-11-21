Refactor the file EvoScientist/memory/agents/memory_worker.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Missing default
   - DPy: Missing default case in _title.
   - scope: _MemoryWorkerPromptBuilder._title
   - line: 101

2. Missing default
   - DPy: Missing default case in _finish_instruction.
   - scope: _MemoryWorkerPromptBuilder._finish_instruction
   - line: 281

Only these occurrences are in scope. Edit the files in this repository directly.
