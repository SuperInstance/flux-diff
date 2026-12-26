"""Tests for the FLUX bytecode differ.

`diff.py` lives at the repository root and the package is not installed by CI,
so the repository root is put on sys.path explicitly.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from diff import DiffType, FluxDiffer  # noqa: E402


HALT = 0x00
MOVI = 0x18


def test_disassemble_splits_instructions_by_opcode_size():
    instrs = FluxDiffer().disassemble([MOVI, 0, 42, HALT])
    assert [offset for offset, _, _ in instrs] == [0, 3]
    assert [name for _, name, _ in instrs] == ["MOVI", "HALT"]
    assert instrs[0][2] == [MOVI, 0, 42]


def test_disassemble_of_empty_program_is_empty():
    assert FluxDiffer().disassemble([]) == []


def test_unknown_opcode_is_rendered_hex():
    instrs = FluxDiffer().disassemble([0x7F])
    assert instrs[0][1] == "0x7f"


def test_identical_programs_are_fully_similar():
    result = FluxDiffer().diff([MOVI, 0, 42, HALT], [MOVI, 0, 42, HALT])
    assert result.similarity == 1.0
    assert result.added_bytes == 0
    assert result.removed_bytes == 0
    assert result.old_size == 4
    assert result.new_size == 4
    assert all(op.diff_type is DiffType.EQUAL for op in result.ops)


def test_changed_operand_is_a_replace():
    result = FluxDiffer().diff([MOVI, 0, 42, HALT], [MOVI, 0, 99, HALT])
    kinds = [op.diff_type for op in result.ops]
    assert DiffType.REPLACE in kinds
    assert result.added_bytes == 0
    assert result.removed_bytes == 0


def test_replace_note_names_the_opcode():
    result = FluxDiffer().diff([MOVI, 0, 42, HALT], [MOVI, 0, 99, HALT])
    replace = [op for op in result.ops if op.diff_type is DiffType.REPLACE][0]
    assert "MOVI" in replace.note


def test_added_instruction_is_reported():
    result = FluxDiffer().diff([HALT], [MOVI, 0, 42, HALT])
    assert result.added_bytes > 0
    assert DiffType.INSERT in [op.diff_type for op in result.ops]


def test_removed_instruction_is_reported():
    result = FluxDiffer().diff([MOVI, 0, 42, HALT], [HALT])
    assert result.removed_bytes > 0
    assert DiffType.DELETE in [op.diff_type for op in result.ops]


def test_growing_program_reports_a_larger_new_size():
    result = FluxDiffer().diff([MOVI, 0, 10, HALT], [MOVI, 0, 10, MOVI, 1, 20, HALT])
    assert result.new_size > result.old_size


def test_similarity_is_bounded():
    result = FluxDiffer().diff([MOVI, 0, 42, HALT], [MOVI, 0, 99, HALT])
    assert 0.0 <= result.similarity <= 1.0


def test_diff_of_two_empty_programs_is_perfect():
    result = FluxDiffer().diff([], [])
    assert result.similarity == 1.0
    assert result.ops == []


def test_markdown_report_contains_the_headline_and_the_sizes():
    result = FluxDiffer().diff([MOVI, 0, 42, HALT], [MOVI, 0, 99, HALT])
    md = result.to_markdown()
    assert md.startswith("# FLUX Bytecode Diff")
    assert "Similarity" in md
    assert "**Old:** 4 bytes" in md
    assert "**New:** 4 bytes" in md
