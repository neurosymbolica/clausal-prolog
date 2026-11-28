"""The forms 1.x deprecated are REMOVED in 2.0 (operator ruling 2026-11-28).

``docs/public-api.md`` section 2 listed four: the boundary class
``clausal.logic.atoms.atom``, the ``-double_quotes`` directive, the TitleCase
unit spellings and ``query()``.  Each test here pins that the old form is
refused -- with a message that names the replacement -- rather than silently
accepted or silently ignored.  The replacements themselves are pinned where
they always were (``test_atoms_as_str_stage2.py``, ``test_solve.py``,
``test_units_lowercase_names.py``).
"""
import pytest


class TestTheAtomBoundaryClassIsGone:
    """``clausal.logic.atoms.atom`` (deprecated 2026-09-27, dumb seam step
    (f)).  An atom IS the plain ``str``."""

    def test_the_name_is_not_importable(self):
        with pytest.raises(ImportError):
            from clausal.logic.atoms import atom  # noqa: F401

    def test_reading_the_attribute_names_the_replacement(self):
        import clausal.logic.atoms as atoms
        with pytest.raises(AttributeError) as ei:
            atoms.atom  # noqa: B018
        msg = str(ei.value)
        assert "removed in 2.0" in msg
        assert "plain str" in msg and "is_atom" in msg and "to_python" in msg
        assert "from clausal import atom" in msg, "the builtin atom/1 is pointed at"
        assert "atom" not in atoms.__all__

    def test_other_missing_names_get_the_ordinary_error(self):
        import clausal.logic.atoms as atoms
        with pytest.raises(AttributeError, match="has no attribute 'no_such_name'"):
            atoms.no_such_name  # noqa: B018
        assert not hasattr(atoms, "atom")

    def test_the_warning_class_is_gone_too(self):
        import clausal.lint_warnings as lw
        assert not hasattr(lw, "ClausalAtomClassDeprecationWarning")

    def test_the_leak_strips_are_gone(self):
        """Nothing is left for them to strip: ``wrap_text`` is the identity
        on a str, and the deep strip/scan pair is no longer exported."""
        import clausal.logic.to_python as tp
        assert tp.wrap_text("x") == "x" and type(tp.wrap_text("x")) is str
        assert not hasattr(tp, "strip_atom_tags") and not hasattr(tp, "has_atom_tag")
        import clausal.logic.solve as solve_mod
        assert not hasattr(solve_mod, "_python_entry")

    def test_the_builtin_atom_1_is_untouched(self):
        import clausal
        from clausal.logic.atoms import is_atom
        m = clausal.Module("_rm_atom")
        assert sum(1 for _ in clausal.solve(("atom", "x"), module=m)) == 1
        assert sum(1 for _ in clausal.solve(("atom", 1), module=m)) == 0
        assert is_atom("x") and clausal.atom is not None

