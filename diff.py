"""
FLUX Diff — compare FLUX bytecode programs.

Shows structural differences between two bytecode sequences:
- Added/removed/modified instructions
- Register allocation changes
- Control flow differences
"""
from dataclasses import dataclass, field
from typing import List, Tuple, Optional
from enum import Enum, auto


class DiffType(Enum):
    EQUAL = auto()
    INSERT = auto()
    DELETE = auto()
    REPLACE = auto()


@dataclass
class DiffOp:
    """A single diff operation."""
    diff_type: DiffType
    old_offset: int
    new_offset: int
    old_bytes: List[int]
    new_bytes: List[int]
    note: str = ""


@dataclass
class DiffResult:
    """Result of comparing two bytecodes."""
    ops: List[DiffOp]
    similarity: float  # 0.0 to 1.0
    old_size: int
    new_size: int
    added_bytes: int
    removed_bytes: int
    
    def to_markdown(self) -> str:
        lines = ["# FLUX Bytecode Diff\n"]
        lines.append(f"**Similarity:** {self.similarity:.1%}")
        lines.append(f"**Old:** {self.old_size} bytes → **New:** {self.new_size} bytes")
        lines.append(f"**Added:** {self.added_bytes} bytes | **Removed:** {self.removed_bytes} bytes\n")
        
        for op in self.ops:
            if op.diff_type == DiffType.EQUAL:
                lines.append(f"  {op.old_offset:3d}: {' '.join(f'{b:02x}' for b in op.old_bytes)}")
            elif op.diff_type == DiffType.INSERT:
                lines.append(f"  +++: {' '.join(f'{b:02x}' for b in op.new_bytes)}  ({op.note})")
            elif op.diff_type == DiffType.DELETE:
                lines.append(f"  ---: {' '.join(f'{b:02x}' for b in op.old_bytes)}  ({op.note})")
            elif op.diff_type == DiffType.REPLACE:
                old_hex = ' '.join(f'{b:02x}' for b in op.old_bytes)
                new_hex = ' '.join(f'{b:02x}' for b in op.new_bytes)
                lines.append(f"  {op.old_offset:3d}: {old_hex} → {new_hex}  ({op.note})")
        
        return "\n".join(lines)


class FluxDiffer:
    """Compare FLUX bytecode programs."""
    
    OP_NAMES = {
        0x00:"HALT",0x01:"NOP",0x08:"INC",0x09:"DEC",0x0C:"PUSH",0x0D:"POP",
        0x18:"MOVI",0x19:"ADDI",0x20:"ADD",0x21:"SUB",0x22:"MUL",0x23:"DIV",
        0x2C:"CMP_EQ",0x2D:"CMP_LT",0x2E:"CMP_GT",0x3A:"MOV",0x3C:"JZ",0x3D:"JNZ",
    }
    
    @staticmethod
    def _format_size(op: int) -> int:
        if op <= 0x07: return 1
        if op <= 0x17: return 2
        if op <= 0x1F: return 3
        if op <= 0x4F: return 4
        return 1
    
    def disassemble(self, bc: List[int]) -> List[Tuple[int, str, List[int]]]:
        """Disassemble bytecode into (offset, mnemonic, bytes) tuples."""
        instructions = []
        i = 0
        while i < len(bc):
            op = bc[i]
            size = self._format_size(op)
            name = self.OP_NAMES.get(op, f"0x{op:02x}")
            raw = bc[i:i+size]
            instructions.append((i, name, raw))
            i += size
        return instructions
    
    def diff(self, old: List[int], new: List[int]) -> DiffResult:
        """Compare two bytecodes using instruction-level diff."""
        old_instrs = self.disassemble(old)
        new_instrs = self.disassemble(new)
        
        ops: List[DiffOp] = []
        matches = 0
        total = max(len(old_instrs), len(new_instrs))
        added = 0
        removed = 0
        
        # Simple LCS-based diff
        oi, ni = 0, 0
        while oi < len(old_instrs) and ni < len(new_instrs):
            old_off, old_name, old_raw = old_instrs[oi]
            new_off, new_name, new_raw = new_instrs[ni]
            
            if old_raw == new_raw:
                ops.append(DiffOp(DiffType.EQUAL, old_off, new_off, old_raw, new_raw))
                matches += 1
                oi += 1
                ni += 1
            elif old_name == new_name:
                # Same opcode, different operands
                ops.append(DiffOp(DiffType.REPLACE, old_off, new_off, old_raw, new_raw,
                                  f"{old_name} operand change"))
                matches += 0.5
                oi += 1
                ni += 1
            else:
                # Look ahead for match
                found_old = False
                for k in range(1, min(4, len(new_instrs) - ni)):
                    if old_raw == new_instrs[ni+k][2]:
                        for j in range(k):
                            _, n_name, n_raw = new_instrs[ni+j]
                            ops.append(DiffOp(DiffType.INSERT, -1, new_instrs[ni+j][0], [], n_raw, f"new {n_name}"))
                            added += len(n_raw)
                        ni += k
                        found_old = True
                        break
                
                if not found_old:
                    ops.append(DiffOp(DiffType.DELETE, old_off, -1, old_raw, [], f"removed {old_name}"))
                    removed += len(old_raw)
                    oi += 1
        
        # Remaining
        while oi < len(old_instrs):
            _, o_name, o_raw = old_instrs[oi]
            ops.append(DiffOp(DiffType.DELETE, old_instrs[oi][0], -1, o_raw, [], f"removed {o_name}"))
            removed += len(o_raw)
            oi += 1
        
        while ni < len(new_instrs):
            _, n_name, n_raw = new_instrs[ni]
            ops.append(DiffOp(DiffType.INSERT, -1, new_instrs[ni][0], [], n_raw, f"new {n_name}"))
            added += len(n_raw)
            ni += 1
        
        similarity = matches / total if total > 0 else 1.0
        
        return DiffResult(
            ops=ops, similarity=similarity,
            old_size=len(old), new_size=len(new),
            added_bytes=added, removed_bytes=removed,
        )


# ── Tests ──────────────────────────────────────────────

import unittest


class TestDiff(unittest.TestCase):
    def setUp(self):
        self.differ = FluxDiffer()
    
    def test_identical(self):
        result = self.differ.diff([0x18, 0, 42, 0x00], [0x18, 0, 42, 0x00])
        self.assertEqual(result.similarity, 1.0)
        self.assertEqual(result.added_bytes, 0)
        self.assertEqual(result.removed_bytes, 0)
    
    def test_different_value(self):
        result = self.differ.diff([0x18, 0, 42, 0x00], [0x18, 0, 99, 0x00])
        self.assertGreater(result.similarity, 0)
        self.assertIn(DiffType.REPLACE, [op.diff_type for op in result.ops])
    
    def test_added_instruction(self):
        result = self.differ.diff([0x00], [0x18, 0, 42, 0x00])
        self.assertGreater(result.added_bytes, 0)
    
    def test_removed_instruction(self):
        result = self.differ.diff([0x18, 0, 42, 0x00], [0x00])
        self.assertGreater(result.removed_bytes, 0)
    
    def test_different_length(self):
        result = self.differ.diff([0x18, 0, 10, 0x00], [0x18, 0, 10, 0x18, 1, 20, 0x00])
        self.assertGreater(result.new_size, result.old_size)
    
    def test_markdown_output(self):
        result = self.differ.diff([0x18, 0, 42, 0x00], [0x18, 0, 99, 0x00])
        md = result.to_markdown()
        self.assertIn("Similarity", md)
    
    def test_disassemble(self):
        instrs = self.differ.disassemble([0x18, 0, 42, 0x00])
        self.assertEqual(len(instrs), 2)
        self.assertEqual(instrs[0][1], "MOVI")
        self.assertEqual(instrs[1][1], "HALT")
    
    def test_disassemble_format_sizes(self):
        instrs = self.differ.disassemble([0x08, 0, 0x20, 0, 0, 1, 0x00])
        self.assertEqual(len(instrs), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
