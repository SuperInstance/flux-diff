# FLUX Diff — Bytecode Comparison Tool

Compare FLUX bytecode programs and show structural differences.

## Features
- Instruction-level diff (not byte-level)
- Similarity score (0-100%)
- Added/removed/modified instruction tracking
- Markdown report generation

## Usage

```python
from diff import FluxDiffer
differ = FluxDiffer()
result = differ.diff([0x18, 0, 42, 0x00], [0x18, 0, 99, 0x00])
print(result.to_markdown())
# Similarity: 50.0%
# 0: 18 00 2a → 18 00 63  (MOVI operand change)
```

8 tests passing.
