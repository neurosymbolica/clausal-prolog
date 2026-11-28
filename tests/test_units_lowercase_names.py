"""SI unit names are lowercase identifiers: ``metre``, ``second``, ``newton``.

The TitleCase spellings (``Metre``, ``Second``, ``Newton``, ``SpeedOfLight``),
the American length family (``kilometer``) and the ``SI_*`` dimension vectors
were deprecated aliases through 1.x (they resolved, with a
``ClausalDeprecatedSpellingWarning``) and are REFUSED since 2.0 (operator
ruling 2026-11-28): a load-time SyntaxError from an ``-import_from(py.units,
[...])`` list, an AttributeError from Python attribute access -- each naming
the current spelling.  See
``todo/done/remove-deprecated-TitleCase-unit-names-after-migration-2026-09-09.md``.
"""

from __future__ import annotations

import subprocess
import sys
import warnings

import pytest


from clausal.import_hook import _load_module
from clausal.logic.solve import call
from clausal.logic.variables import Var, deref
from clausal.modules import units
from clausal.terms import Quantity, UnitsMismatch
from clausal.lint_warnings import ClausalDeprecatedSpellingWarning
from tests._suffix import SEAM


def _load(name, src_text, tmp_path):
    path = tmp_path / f"{name}{SEAM}"
    path.write_text(src_text)
    return _load_module(name, str(path)).__dict__["$module"]


def _load_recording(name, src_text, tmp_path):
    """Load and return ``(module, spelling warnings raised by the load)``."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        mod = _load(name, src_text, tmp_path)
    return mod, [w for w in caught
                 if issubclass(w.category, ClausalDeprecatedSpellingWarning)]


def _one(mod, pred, *args):
    out = Var()
    got = [deref(out) for _ in call(pred, *args, out, module=mod)]
    assert len(got) == 1, got
    return got[0]


def _refused(name, src_text, tmp_path):
    """Load and return the SyntaxError's text; the load must be refused."""
    with pytest.raises(SyntaxError) as ei:
        _load(name, src_text, tmp_path)
    return str(ei.value)


# ── The canonical spelling ───────────────────────────────────────────────────


class TestLowercaseNames:
    def test_python_constructor(self):
        """# nv"""
        assert units.metre(5) == Quantity(5, {units.metre: 1})
        assert units.newton(9.8) == Quantity(
            9.8, {units.kilogram: 1, units.metre: 1, units.second: -2})

    def test_no_titlecase_exports(self):
        """No TitleCase unit predicate, unit vector or physical constant."""
        # nv
        titlecase = {
            n for n, v in vars(units).items()
            if isinstance(v, (units._UnitsPredicate, Quantity))
            and n[:1].isupper()
        }
        assert titlecase == set()

    def test_no_american_metre_exports(self):
        """The length family is spelled like ``metre``: ``kilometre``."""
        # nv
        american = {n for n in vars(units) if n.endswith("meter")}
        assert american == set()

    def test_sugar_builds_the_same_quantity(self, tmp_path):
        """5(metre) is the Quantity Metre(5) used to build."""
        # nv
        mod = _load("lc_sugar", (
            "-import_from(py.units, [metre])\n"
            "q(D) <- eval_(5(metre), D)\n"), tmp_path)
        assert _one(mod, "q") == Quantity(5, {units.metre: 1})

    def test_compound_sugar_and_has_units(self, tmp_path):
        """# nv"""
        mod = _load("lc_compound", (
            "-import_from(py.units, [metre, second, kilogram, newton])\n"
            "q(F) <- (F is 9.8(kilogram*metre/second**2), has_units(F, newton))\n"
        ), tmp_path)
        assert _one(mod, "q") == units.newton(9.8)

    def test_does_not_warn(self, tmp_path):
        """# nv"""
        _, warned = _load_recording("lc_quiet", (
            "-import_from(py.units, [metre, second, byte, kilometre])\n"
            "q(D) <- eval_(5(metre), D)\n"), tmp_path)
        assert warned == []

    def test_dimension_arithmetic(self):
        """# nv"""
        derived = units.kilogram * units.metre / units.second ** 2
        assert derived._dims == units.newton._dims
        assert (units.joule / units.second)._dims == units.watt._dims

    def test_symbol_aliases_are_the_lowercase_objects(self):
        """# nv"""
        assert units.m is units.metre
        assert units.kg is units.kilogram
        assert units.s is units.second
        assert units.km is units.kilometre
        assert units.min is units.minute
        assert units.hr is units.hour

    def test_star_import_module_exports_lowercase(self):
        """# nv"""
        from clausal.modules.py import units as py_units
        assert py_units.metre is units.metre
        assert py_units.newton is units.newton


# ── Printing: the label follows the identifier ───────────────────────────────


class TestPrintedLabel:
    def test_str_base(self):
        """# nv"""
        assert str(units.metre(5)) == "5 (metre)"

    def test_str_derived_lists_base_units(self):
        """# nv"""
        assert str(units.newton(9.8)) == "9.8 (kilogram * metre / second ** 2)"

    def test_repr_uses_lowercase_key(self):
        """# nv"""
        assert repr(units.metre) == "units.metre/[]"

    def test_write_in_clausal(self, tmp_path):
        """# nv"""
        mod = _load("lc_write", (
            "-import_from(py.units, [metre, second])\n"
            "q(S) <- (V is 10(metre/second), S is ++(str(V)))\n"), tmp_path)
        got = _one(mod, "q")
        assert got == "10 (metre / second)"   # a ++ escape's str result is the ATOM (stage 2)

    def test_mismatch_message_names_lowercase_units(self):
        """# nv"""
        with pytest.raises(UnitsMismatch) as exc:
            units.metre(1) + units.second(1)
        msg = str(exc.value)
        assert "metre" in msg and "second" in msg
        assert "Metre" not in msg and "Second" not in msg


# ── The retired TitleCase spelling ───────────────────────────────────────────


class TestRetiredSpellingsAreRefused:
    def test_bare_titlecase_unit_name_is_a_variable_and_only_fails_at_query(
            self):
        """A TitleCase unit name used BARE (not in an ``-import_from`` list)
        sits in a unit-annotation ARGUMENT.  That is a TERM position, so it
        reads as a logic variable (2026-09-10): the file LOADS, and the
        retired spelling surfaces only when the clause runs, as a plain
        ``NameError`` out of the Python the unit sugar embeds -- naming
        neither the rename nor the retirement.  Pinned so the diagnostic
        loss cannot change unnoticed; restoring the old located load-time
        error would mean teaching the lint to read unit-annotation
        arguments specifically, which nothing rules today.

        Fixture: tests/fixtures/titlecase_unit_spelling_witness.seam."""
        import pathlib
        from clausal.import_hook import _load_module
        from clausal.logic.solve import call
        from clausal.logic.variables import Var
        p = (pathlib.Path(__file__).parent / "fixtures"
             / "titlecase_unit_spelling_witness.seam")
        mod = _load_module("_titlecase_unit_witness", str(p))  # loads now
        with pytest.raises(NameError) as ei:
            list(call("speed", Var(), module=mod.__dict__["$module"]))
        assert "Metre" in str(ei.value)

    def test_the_import_list_spelling_is_refused_at_load_naming_the_rename(
            self, tmp_path):
        """Through 1.x this bound ``Metre`` to ``metre`` with a warning; in
        2.0 the file does not load, and the error names the rename."""
        msg = _refused("tc_unit_refused", (
            "-import_from(py.units, [Metre])\n"
            "-module(tc_unit_refused, [speed(X)])\n"
            "speed(X) <- (X is 5.0(Metre))\n"), tmp_path)
        assert "`Metre` -> `metre`" in msg and "removed in 2.0" in msg
        assert "import the current spelling: metre" in msg

    def test_retired_table_is_complete(self):
        """Every entry names a real lowercase unit; every unit with a
        TitleCase ancestor has an entry (so the refusal can name it)."""
        # nv
        table = units._RETIRED_UNIT_NAMES
        for old, new in table.items():
            assert old != new and new == new.lower(), (old, new)
            assert old not in vars(units), old      # never bound
            assert getattr(units, new) is not None
            assert units.retired_spelling_of(old) == new
        assert units.retired_spelling_of("metre") is None
        lower_units = {
            n for n, v in vars(units).items()
            if isinstance(v, (units._UnitsPredicate, Quantity))
            and n == n.lower() and len(n) > 3
            and not v is units.dimension_of
        }
        # Predicates exported from `units`, not units themselves — they have
        # no TitleCase spelling to list. `compatible_units` is the raising
        # sibling of `has_units` (2026-09-11).
        # `quantity_number` is the transfer-term <-> object relation
        # (2026-09-16), a predicate like the others here.
        expected = {"dimension_of", "strip_units", "make_quantity",
                    "has_units", "compatible_units", "quantity_number"}
        # Units that POSTDATE the TitleCase retirement have no TitleCase
        # ancestor.  Derived from `RATIO_UNITS` rather than listed by name,
        # so a ratio unit added later needs no second edit.
        no_titlecase_ancestor = set(units.RATIO_UNITS)
        assert lower_units - set(table.values()) - expected \
            - no_titlecase_ancestor == set()

    def test_python_attribute_is_refused_naming_the_rename(self):
        """# nv"""
        with pytest.raises(AttributeError) as ei:
            units.Metre  # noqa: B018
        msg = str(ei.value)
        assert "`Metre`" in msg and "`metre`" in msg and "removed in 2.0" in msg
        assert not hasattr(units, "Metre")

    def test_python_from_import_via_py_units_is_refused(self):
        """# nv"""
        with pytest.raises(ImportError):
            from clausal.modules.py.units import Newton  # noqa: PLC0415, F401
        from clausal.modules.py import units as py_units  # noqa: PLC0415
        with pytest.raises(AttributeError, match="`Newton`.*`newton`"):
            py_units.Newton  # noqa: B018

    def test_unknown_attribute_still_raises(self):
        """# nv"""
        with pytest.raises(AttributeError) as ei:
            units.NoSuchUnit  # noqa: B018
        assert "retired" not in str(ei.value)

    def test_every_retired_name_is_refused_from_python(self):
        """# nv"""
        for old, new in units._RETIRED_UNIT_NAMES.items():
            with pytest.raises(AttributeError, match=f"`{old}`.*`{new}`"):
                getattr(units, old)

    def test_the_refusal_names_every_retired_name_in_the_list(self, tmp_path):
        """# nv"""
        msg = _refused("tc_refuse_all", (
            "-import_from(py.units, [Metre, Second, strip_units])\n"
            "a(D) <- eval_(5(Metre), D)\n"), tmp_path)
        assert "`Metre` -> `metre`" in msg
        assert "`Second` -> `second`" in msg
        assert "strip_units" not in msg.split("retired unit")[1].split(".")[0]

    @pytest.mark.parametrize("module_path", [
        "units", "py.units", "clausal.modules.units", "clausal.modules.py.units",
        "clausal.library.units",
    ])
    def test_refused_under_every_module_path(self, tmp_path, module_path):
        """Each spelling of the units module path is checked the same way."""
        # nv
        name = "tc_path_" + module_path.replace(".", "_")
        msg = _refused(name, (
            f"-import_from({module_path}, [Metre])\n"
            "q(D) <- eval_(5(Metre), D)\n"), tmp_path)
        assert "`Metre` -> `metre`" in msg, module_path

    def test_alias_form_is_refused(self, tmp_path):
        """# nv"""
        msg = _refused("tc_alias", (
            "-import_from(py.units, [alias(Metre, metres)])\n"
            "q(D) <- eval_(5(metres), D)\n"), tmp_path)
        assert "`Metre` -> `metre`" in msg

    def test_the_current_spelling_can_be_aliased(self, tmp_path):
        """The remedy: import ``metre`` (under a lowercase local name if the
        file wants one)."""
        # nv
        mod, warned = _load_recording("tc_remedy", (
            "-import_from(py.units, [alias(metre, metres)])\n"
            "q(D) <- eval_(5(metres), D)\n"), tmp_path)
        assert warned == []
        assert _one(mod, "q") == Quantity(5, {units.metre: 1})

    def test_only_the_units_module_is_checked(self, tmp_path, monkeypatch):
        """A same-named import from another module is not a unit rename."""
        # nv
        monkeypatch.syspath_prepend(str(tmp_path))
        (tmp_path / "otherunits.py").write_text("Metre = 1\n")
        _, warned = _load_recording("tc_other", (
            "-import_from(otherunits, [Metre])\n"
            "q(1),\n"), tmp_path)
        assert warned == []


# ── Physical constants: snake_case ───────────────────────────────────────────


class TestPhysicalConstants:
    def test_snake_case_names(self):
        """# nv"""
        assert units.speed_of_light.value == 299_792_458
        assert units.speed_of_light.dims == units.si_velocity.dims
        assert units.planck_constant.dims == (units.si_energy * units.second(1)).dims
        for name in ("reduced_planck", "boltzmann_constant", "avogadro_constant",
                     "elementary_charge", "standard_gravity",
                     "gravitational_constant", "atomic_mass_unit",
                     "electron_mass", "proton_mass", "vacuum_permeability",
                     "vacuum_permittivity", "stefan_boltzmann"):
            assert isinstance(getattr(units, name), Quantity), name

    def test_python_old_spelling_is_refused(self):
        """# nv"""
        with pytest.raises(AttributeError, match="`SpeedOfLight`.*`speed_of_light`"):
            units.SpeedOfLight  # noqa: B018

    def test_clausal_import_new_name(self, tmp_path):
        """# nv"""
        mod, warned = _load_recording("pc_new", (
            "-import_from(py.units, [speed_of_light, standard_gravity])\n"
            "q(V) <- (V is ++(speed_of_light))\n"
            "g(A) <- (A is ++(2 * standard_gravity))\n"), tmp_path)
        assert warned == []
        assert _one(mod, "q") == units.speed_of_light
        assert _one(mod, "g") == 2 * units.standard_gravity

    def test_clausal_import_old_name_is_refused(self, tmp_path):
        """# nv"""
        msg = _refused("pc_old", (
            "-import_from(py.units, [SpeedOfLight, StandardGravity])\n"
            "q(V) <- (V is ++(SpeedOfLight))\n"), tmp_path)
        assert "`SpeedOfLight` -> `speed_of_light`" in msg
        assert "`StandardGravity` -> `standard_gravity`" in msg


# ── SI dimension vectors: snake_case (ruled 2026-10-04, D16-X2) ──────────────

_SI_RENAMES = {
    "SI_Frequency": "si_frequency", "SI_Force": "si_force",
    "SI_Energy": "si_energy", "SI_Power": "si_power",
    "SI_Pressure": "si_pressure", "SI_Voltage": "si_voltage",
    "SI_Charge": "si_charge", "SI_Capacitance": "si_capacitance",
    "SI_Resistance": "si_resistance", "SI_Conductance": "si_conductance",
    "SI_MagneticFlux": "si_magnetic_flux",
    "SI_MagneticFluxDensity": "si_magnetic_flux_density",
    "SI_Inductance": "si_inductance", "SI_LuminousFlux": "si_luminous_flux",
    "SI_Illuminance": "si_illuminance", "SI_Area": "si_area",
    "SI_Volume": "si_volume", "SI_Velocity": "si_velocity",
    "SI_Acceleration": "si_acceleration",
}


class TestSIDimensionVectors:
    def test_lowercase_names_are_the_vectors(self):
        """# nv"""
        assert len(_SI_RENAMES) == 19
        assert units.si_force == units.newton(1)
        assert units.si_velocity == units.metre(1) / units.second(1)
        assert units.si_area == units.metre(1) ** 2
        assert units.si_magnetic_flux_density == units.tesla(1)
        for new in _SI_RENAMES.values():
            assert isinstance(vars(units)[new], Quantity), new

    def test_old_names_are_refused_not_attributes(self):
        """Listed in the one retired-spelling table, like the TitleCase unit
        names -- so not module attributes (not offered by a star import, not
        counted by the name gate), and refused by ``__getattr__``."""
        # nv
        for old, new in _SI_RENAMES.items():
            assert units._RETIRED_UNIT_NAMES[old] == new
            assert old not in vars(units), old
            with pytest.raises(AttributeError, match=f"`{old}`.*`{new}`"):
                getattr(units, old)
        with pytest.raises(ImportError):
            from clausal.modules.py.units import SI_Velocity  # noqa: PLC0415, F401

    def test_clausal_import_new_name(self, tmp_path):
        """# nv"""
        mod, warned = _load_recording("si_new", (
            "-import_from(py.units, [si_force, si_velocity])\n"
            "q(V) <- (V is ++(si_force))\n"
            "v(V) <- (V is ++(3 * si_velocity))\n"), tmp_path)
        assert warned == []
        assert _one(mod, "q") == units.newton(1)
        assert _one(mod, "v") == 3 * units.si_velocity

    @pytest.mark.parametrize("module_path", [
        "py.units", "clausal.modules.units", "clausal.library.units",
    ])
    def test_clausal_import_old_name_is_refused(self, tmp_path, module_path):
        """# nv"""
        name = "si_old_" + module_path.replace(".", "_")
        msg = _refused(name, (
            f"-import_from({module_path}, [SI_Force, SI_Acceleration])\n"
            "q(V) <- (V is ++(SI_Force))\n"), tmp_path)
        assert "`SI_Force` -> `si_force`" in msg, module_path
        assert "`SI_Acceleration` -> `si_acceleration`" in msg

    def test_library_units_facade_exports_the_vectors(self):
        """``library(units)`` offers the same values, under the new names;
        everything else it exports is unchanged."""
        # nv
        import pathlib  # noqa: PLC0415
        import clausal  # noqa: PLC0415
        facade = (pathlib.Path(clausal.__file__).parent / "library"
                  / "units.seam").read_text()
        for old, new in _SI_RENAMES.items():
            assert f"    {new},\n" in facade, new
            assert old not in facade, old
        from clausal.library import units as lib  # noqa: PLC0415
        for new in _SI_RENAMES.values():
            assert vars(lib)[new] is vars(units)[new], new
        assert vars(lib)["speed_of_light"] is units.speed_of_light


# ── The length family is spelled like metre ──────────────────────────────────


class TestBritishSpelling:
    def test_metre_family(self):
        """# nv"""
        assert units.kilometre == Quantity(1_000, {units.metre: 1})
        # exact Decimal factors since 2026-09-18 (Q6, option C)
        from decimal import Decimal
        assert units.centimetre == Quantity(Decimal("1e-2"), {units.metre: 1})
        assert units.millimetre == Quantity(Decimal("1e-3"), {units.metre: 1})
        assert units.micrometre == Quantity(Decimal("1e-6"), {units.metre: 1})
        assert units.nanometre == Quantity(Decimal("1e-9"), {units.metre: 1})
        assert units.km is units.kilometre
        assert units.cm is units.centimetre
        assert units.mm is units.millimetre
        assert units.um is units.micrometre
        assert units.nm is units.nanometre

    def test_printed_label_is_the_base_unit(self):
        """A scaled length carries no label of its own: it prints in metre."""
        # nv
        assert str(5 * units.kilometre) == "5000 (metre)"

    def test_american_python_spelling_is_refused(self):
        """# nv"""
        with pytest.raises(AttributeError, match="`kilometer`.*`kilometre`"):
            units.kilometer  # noqa: B018
        with pytest.raises(AttributeError, match="`Kilometer`.*`kilometre`"):
            units.Kilometer  # noqa: B018
        with pytest.raises(AttributeError, match="`Nanometer`.*`nanometre`"):
            units.Nanometer  # noqa: B018

    def test_clausal_import_british(self, tmp_path):
        """# nv"""
        mod, warned = _load_recording("br_new", (
            "-import_from(py.units, [kilometre, centimetre])\n"
            "q(D) <- eval_(5(kilometre), D)\n"
            "c(D) <- eval_(200(centimetre), D)\n"), tmp_path)
        assert warned == []
        assert _one(mod, "q") == Quantity(5000, {units.metre: 1})
        assert _one(mod, "c") == 200 * units.centimetre

    def test_clausal_import_american_is_refused(self, tmp_path):
        """# nv"""
        msg = _refused("br_old", (
            "-import_from(py.units, [kilometer, Centimeter])\n"
            "q(D) <- eval_(5(kilometer), D)\n"), tmp_path)
        assert "`kilometer` -> `kilometre`" in msg
        assert "`Centimeter` -> `centimetre`" in msg


# ── The Python-side refusal is cheap ─────────────────────────────────────────


class TestPythonRefusalCost:
    def test_warning_class_is_shared_with_the_seam(self):
        """# nv"""
        from clausal.templating import term_rewriting  # noqa: PLC0415
        assert (term_rewriting.ClausalDeprecatedSpellingWarning
                is ClausalDeprecatedSpellingWarning)

    def test_refusal_does_not_import_the_seam(self):
        """`units.Metre` from plain Python must not pull the rewriter in."""
        # nv
        code = (
            "import sys\n"
            "import clausal.modules.units as u\n"
            "try:\n"
            "    u.Metre\n"
            "except AttributeError as e:\n"
            "    assert '`metre`' in str(e), e\n"
            "else:\n"
            "    raise SystemExit('resolved')\n"
            "print('clausal.templating.term_rewriting' in sys.modules)\n"
        )
        out = subprocess.run([sys.executable, "-c", code], capture_output=True,
                             text=True, check=True)
        assert out.stdout.strip() == "False", out.stdout
