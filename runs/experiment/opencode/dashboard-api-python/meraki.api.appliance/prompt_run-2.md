Refactor the file meraki/api/appliance.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long identifier
   - DPy: Identifier'getNetworkApplianceFirewallL3FirewallRules' exceeds the maximum length of 30 characters.
   - scope: Appliance.getNetworkApplianceFirewallL3FirewallRules
   - line: 730

2. Long statement
   - DPy: A statement with 137 chars in getNetworkApplianceFirewallL3FirewallRules exceeds the maximum length of 100 characters.
   - scope: Appliance.getNetworkApplianceFirewallL3FirewallRules
   - line: 738

3. Long identifier
   - DPy: Identifier'updateNetworkApplianceFirewallL3FirewallRules' exceeds the maximum length of 30 characters.
   - scope: Appliance.updateNetworkApplianceFirewallL3FirewallRules
   - line: 747

Only these occurrences are in scope. Edit the files in this repository directly.
