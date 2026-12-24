"""The oracle package: verdict contract, panel runner, escalation rules.

Spec: wayfinder/genesis-factory/specs/ORACLE_SPEC.md

Modules are imported lazily by callers (`from factory.oracle import contract`)
so concurrent work on sibling oracles never breaks package import.
"""
