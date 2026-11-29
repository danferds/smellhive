Refactor the file src/agentscope/tts/_dashscope/_cosyvoice_model.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Empty catch block
   - DPy: Empty catch block found in push.
   - scope: DashScopeCosyVoiceTTSModel.push
   - line: 258

Only these occurrences are in scope. Edit the files in this repository directly.
