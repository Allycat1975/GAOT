# Boundary review - containment

## What was checked
- `factory/oracle/containment.py` gate at line 46 returns False on a widened boundary.
- The ignore set is subtracted after the violation test, not before it.

## Result
One finding: the unit clock was raised from 120s to 360s without a ruling.
