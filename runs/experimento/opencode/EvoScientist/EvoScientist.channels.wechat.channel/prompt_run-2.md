Refactor the file EvoScientist/channels/wechat/channel.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method '_validate_config' has a cyclomatic complexity of 8, exceeding the max of 6.
   - scope: WeChatChannel._validate_config
   - lines: 206-221

Only these occurrences are in scope. Edit the files in this repository directly.
