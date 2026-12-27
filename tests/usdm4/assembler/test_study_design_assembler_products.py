"""Tests for AdministrableProduct / Substance support (issue 48).

Covers:
- Product construction: dose form + product designation CT resolution and
  warned fallbacks (Unknown / IMP)
- Ingredients: one Active-Ingredient per substance (NCI other-code role)
- Strength parsing: "10 mg", "50 mg/5 mL", "50 mg/mL" (unit-only
  denominator), unparseable dropped with warning
- Administration -> product linkage by name, one not built warned
- Products flow to StudyVersion via the assembler property
- Exception handlers
"""

import pytest
from simple_error_log.errors import Errors

from tests.usdm4.helpers.create_fails import create_fails
from tests.usdm4.helpers.files import PACKAGE_ROOT
from usdm4.api.administrable_product import AdministrableProduct
from usdm4.api.extensions_d4k import DFP_EXT_URL
from usdm4.api.ingredient import Ingredient
from usdm4.api.substance import Substance
from usdm4.assembler.population_assembler import PopulationAssembler
from usdm4.assembler.schema.population_schema import PopulationInput
from usdm4.assembler.schema.study_design_schema import StudyDesignInput
from usdm4.assembler.study_design_assembler import StudyDesignAssembler
from usdm4.assembler.timeline_assembler import TimelineAssembler
from usdm4.builder.builder import Builder
from usdm4.ct import codes


@pytest.fixture(scope="module")
def builder():
    # Module-scoped: first CT lookup on a fresh Builder is expensive.
    return Builder(PACKAGE_ROOT, Errors())


@pytest.fixture
def errors():
    return Errors()


@pytest.fixture
def population_assembler(builder, errors):
    builder.clear()  # Root of the per-test fixture chain — reset cross-refs.
    pa = PopulationAssembler(builder, errors)
    pa.execute(PopulationInput(label="Pop"))
    return pa


@pytest.fixture
def timeline_assembler(builder, errors):
    ta = TimelineAssembler(builder, errors)
    ta.clear()
    return ta


@pytest.fixture
def assembler(builder, errors):
    return StudyDesignAssembler(builder, errors)


def _execute(assembler, population_assembler, timeline_assembler, **overrides):
    data = StudyDesignInput(
        label="Design", rationale="Rationale", trial_phase="1", **overrides
    )
    assembler.execute(data, population_assembler, timeline_assembler)
    return assembler


class TestProducts:
    def test_product_with_ct_resolution(
        self, assembler, population_assembler, timeline_assembler
    ):
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[
                {
                    "name": "Drug A Tablet",
                    "label": "Drug A 10 mg Tablet",
                    "dose_form": "Tablet",
                    "product_designation": "IMP",
                }
            ],
        )
        products = a.administrable_products
        assert len(products) == 1
        product = products[0]
        assert product.name == "DRUG-A-TABLET"
        assert product.label == "Drug A 10 mg Tablet"
        assert product.administrableDoseForm.standardCode.code == "C42998"
        assert product.productDesignation.code == "C202579"

    def test_no_label_stays_without_one(
        self, assembler, population_assembler, timeline_assembler
    ):  # GitHub 126: the label is the proprietary name
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[{"name": "Placebo", "substances": [{"name": "Lactose"}]}],
        )
        product = a.administrable_products[0]
        assert (product.name, product.label) == ("PLACEBO", None)
        assert product.ingredients[0].substance.label == "Lactose"

    def test_dose_form_preferred_term_without_suffix(
        self, assembler, population_assembler, timeline_assembler
    ):  # GitHub 96
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[{"name": "Lyo", "dose_form": "Lyophilized Powder"}],
        )
        product = a.administrable_products[0]
        assert (
            product.administrableDoseForm.standardCode.decode
            == "Lyophilized Powder Dosage Form"
        )

    def test_edqm_term_with_cdisc_concept(
        self, assembler, population_assembler, timeline_assembler
    ):  # GitHub 104
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[{"name": "Acemab", "dose_form": "Solution for injection"}],
        )
        form = a.administrable_products[0].administrableDoseForm
        assert form.standardCode.code == "C42945"
        alias = form.standardCodeAliases[0]
        assert alias.code == "11201000"
        assert alias.codeSystem == "http://standardterms.edqm.eu"
        assert alias.decode == "Solution for injection"

    def test_edqm_term_without_cdisc_concept_is_unknown_with_alias(
        self, assembler, population_assembler, timeline_assembler, errors
    ):  # GitHub 104
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[{"name": "Ace Inhaler", "dose_form": "Inhalation powder"}],
        )
        product = a.administrable_products[0]
        form = product.administrableDoseForm
        assert product.get_extension(DFP_EXT_URL) is None  # GitHub 126
        assert form.standardCode.code == "C17998"
        assert [c.code for c in form.standardCodeAliases] == ["11109000"]
        assert "which has no C66726 term" in str(errors.to_dict(Errors.WARNING))

    def test_cdisc_term_has_no_alias(
        self, assembler, population_assembler, timeline_assembler
    ):  # GitHub 104
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[{"name": "Drug", "dose_form": "Tablet"}],
        )
        product = a.administrable_products[0]
        assert product.administrableDoseForm.standardCodeAliases == []
        assert product.extensionAttributes == []

    def test_neither_cdisc_nor_edqm_is_unknown(
        self, assembler, population_assembler, timeline_assembler, errors
    ):  # GitHub 104
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[{"name": "Placebo", "dose_form": "Sterile Solution"}],
        )
        product = a.administrable_products[0]
        form = product.administrableDoseForm
        assert form.standardCode.code == "C17998"
        assert form.standardCodeAliases == []
        assert (  # GitHub 126
            product.get_extension(DFP_EXT_URL).valueString
            == "defaulted: dose form not decoded: Sterile Solution"
        )
        assert "not decoded; defaulting to 'Unknown'" in str(
            errors.to_dict(Errors.WARNING)
        )

    def test_sourcing_decoded(
        self, assembler, population_assembler, timeline_assembler
    ):  # GitHub 96
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[{"name": "Drug", "sourcing": "Centrally Sourced"}],
        )
        assert a.administrable_products[0].sourcing.code == "C215659"

    def test_sourcing_printed_short_form_decoded(
        self, assembler, population_assembler, timeline_assembler
    ):  # GitHub 96
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[
                {"name": "A", "sourcing": "Central"},
                {"name": "B", "sourcing": "Local"},
            ],
        )
        assert [p.sourcing.code for p in a.administrable_products] == [
            "C215659",
            "C215660",
        ]

    def test_sourcing_not_decoded_left_unset_with_warning(
        self, assembler, population_assembler, timeline_assembler, errors
    ):  # GitHub 96
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[{"name": "Drug", "sourcing": "Pharmacy"}],
        )
        assert a.administrable_products[0].sourcing is None
        assert "Sourcing 'Pharmacy'" in str(errors.to_dict(Errors.WARNING))

    def test_no_sourcing_left_unset(
        self, assembler, population_assembler, timeline_assembler
    ):  # GitHub 96
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[{"name": "Drug"}],
        )
        assert a.administrable_products[0].sourcing is None

    def test_unresolvable_ct_falls_back_with_warning(
        self, assembler, population_assembler, timeline_assembler, errors
    ):
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[
                {
                    "name": "Odd",
                    "dose_form": "Hologram",
                    "product_designation": "Mystery",
                }
            ],
        )
        product = a.administrable_products[0]
        assert product.administrableDoseForm.standardCode.decode == "Unknown"
        assert product.productDesignation.decode == "Investigational Medicinal Product"
        messages = str(errors.to_dict(Errors.WARNING))
        assert "Dose form 'Hologram'" in messages
        assert "Product designation 'Mystery'" in messages

    def test_empty_dose_form_and_designation_default(
        self, assembler, population_assembler, timeline_assembler
    ):
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[{"name": "Bare"}],
        )
        product = a.administrable_products[0]
        assert product.administrableDoseForm.standardCode.decode == "Unknown"
        assert (  # GitHub 126
            product.get_extension(DFP_EXT_URL).valueString
            == "defaulted: no dose form supplied"
        )
        assert product.productDesignation.code == "C202579"

    def test_no_products_key_yields_empty_list(
        self, assembler, population_assembler, timeline_assembler
    ):
        a = _execute(assembler, population_assembler, timeline_assembler)
        assert a.administrable_products == []


class TestIngredientsAndStrengths:
    def _product(self, assembler, population_assembler, timeline_assembler, substances):
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[{"name": "P", "substances": substances}],
        )
        return a.administrable_products[0]

    def test_active_ingredient_per_substance(
        self, assembler, population_assembler, timeline_assembler
    ):
        product = self._product(
            assembler,
            population_assembler,
            timeline_assembler,
            [{"name": "Substance One"}, {"name": "Substance Two"}],
        )
        assert len(product.ingredients) == 2
        role = product.ingredients[0].role
        assert role.code == "C82533"
        assert role.decode == "Active Ingredient"
        assert role.codeSystem == codes.NCIT_SYSTEM
        assert role.codeSystemVersion == codes.NCIT_VERSION
        assert product.ingredients[0].substance.name == "SUBSTANCE-ONE"

    def test_numerator_only_strength(
        self, assembler, population_assembler, timeline_assembler
    ):
        product = self._product(
            assembler,
            population_assembler,
            timeline_assembler,
            [{"name": "S", "strength": "10 mg"}],
        )
        strength = product.ingredients[0].substance.strengths[0]
        assert strength.numerator.value == 10.0
        assert strength.numerator.unit.standardCode.decode == "Milligram"
        assert strength.denominator is None
        assert strength.label == "10 mg"

    def test_numerator_denominator_strength(
        self, assembler, population_assembler, timeline_assembler
    ):
        product = self._product(
            assembler,
            population_assembler,
            timeline_assembler,
            [{"name": "S", "strength": "50 mg/5 mL"}],
        )
        strength = product.ingredients[0].substance.strengths[0]
        assert strength.numerator.value == 50.0
        assert strength.denominator.value == 5.0
        assert strength.denominator.unit.standardCode.decode == "Milliliter"

    def test_unit_only_denominator(
        self, assembler, population_assembler, timeline_assembler
    ):
        product = self._product(
            assembler,
            population_assembler,
            timeline_assembler,
            [{"name": "S", "strength": "50 mg/mL"}],
        )
        strength = product.ingredients[0].substance.strengths[0]
        assert strength.numerator.value == 50.0
        assert strength.denominator.value == 1.0
        assert strength.denominator.unit.standardCode.decode == "Milliliter"

    def test_unparseable_strength_dropped_with_warning(
        self, assembler, population_assembler, timeline_assembler, errors
    ):
        product = self._product(
            assembler,
            population_assembler,
            timeline_assembler,
            [{"name": "S", "strength": "as required"}],
        )
        assert product.ingredients[0].substance.strengths == []
        assert "Could not parse strength" in str(errors.to_dict(Errors.WARNING))

    @pytest.mark.parametrize("text", ["50 mg/zorb", "50 mg/5 zorb", "50 zorb/mL"])
    def test_strength_with_one_side_unread_dropped_with_warning(
        self, assembler, population_assembler, timeline_assembler, errors, text
    ):  # GitHub 124: "50 mg/zorb" is not 50 mg
        product = self._product(
            assembler,
            population_assembler,
            timeline_assembler,
            [{"name": "S", "strength": text}],
        )
        assert product.ingredients[0].substance.strengths == []
        assert f"Could not parse strength '{text}' for substance 'S'" in str(
            errors.to_dict(Errors.WARNING)
        )

    def test_several_strengths(
        self, assembler, population_assembler, timeline_assembler, errors
    ):  # GitHub 124
        product = self._product(
            assembler,
            population_assembler,
            timeline_assembler,
            [{"name": "S", "strength": ["10 mg", "", "as required", "20 mg", "10 mg"]}],
        )
        strengths = product.ingredients[0].substance.strengths
        assert [s.label for s in strengths] == ["10 mg", "20 mg"]
        assert [s.name for s in strengths] == ["STR-S", "STR-S-20-MG"]
        assert [s.numerator.value for s in strengths] == [10.0, 20.0]
        assert "Could not parse strength 'as required'" in str(
            errors.to_dict(Errors.WARNING)
        )

    def test_no_strength_yields_no_strengths(
        self, assembler, population_assembler, timeline_assembler
    ):
        product = self._product(
            assembler, population_assembler, timeline_assembler, [{"name": "S"}]
        )
        assert product.ingredients[0].substance.strengths == []

    def test_substance_shared_by_two_products(
        self, assembler, population_assembler, timeline_assembler
    ):  # GitHub 124
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[
                {
                    "name": f"Drug A {strength}",
                    "substances": [{"name": "Drug A", "strength": strength}],
                }
                for strength in ("10 mg", "20 mg")
            ],
        )
        substances = [p.ingredients[0].substance for p in a.administrable_products]
        assert [s.name for s in substances] == ["DRUG-A", "DRUG-A-20-MG-DRUG-A"]
        assert [s.label for s in substances] == ["Drug A", "Drug A"]
        strengths = [s.strengths[0] for s in substances]
        assert [s.name for s in strengths] == [
            "STR-DRUG-A",
            "STR-DRUG-A-20-MG-DRUG-A",
        ]
        assert [s.numerator.value for s in strengths] == [10.0, 20.0]


class TestAdministrationProductLink:
    def test_administration_linked_by_name(
        self, assembler, population_assembler, timeline_assembler
    ):
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[{"name": "Drug A Tablet"}],
            interventions=[
                {
                    "name": "Drug A",
                    "administrations": [
                        {"route": "Oral", "product_name": "Drug A Tablet"}
                    ],
                }
            ],
        )
        product = a.administrable_products[0]
        admin = a.study_interventions[0].administrations[0]
        assert admin.administrableProductId == product.id

    def test_name_with_a_trailing_space_linked(
        self, assembler, population_assembler, timeline_assembler
    ):  # GitHub 124
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[{"name": "Drug A "}],
            interventions=[
                {"name": "Drug A", "administrations": [{"product_name": "Drug A "}]}
            ],
        )
        admin = a.study_interventions[0].administrations[0]
        assert admin.administrableProductId == a.administrable_products[0].id

    def test_product_not_built_warned_and_null(
        self, assembler, population_assembler, timeline_assembler, builder, errors
    ):
        with create_fails(builder, AdministrableProduct, raises=False):
            a = _execute(
                assembler,
                population_assembler,
                timeline_assembler,
                products=[{"name": "Tablet"}],
                interventions=[
                    {
                        "name": "Drug A",
                        "administrations": [
                            {"route": "Oral", "product_name": "Tablet"}
                        ],
                    }
                ],
            )
        admin = a.study_interventions[0].administrations[0]
        assert admin.administrableProductId is None
        assert "product 'Tablet', which was not built" in str(
            errors.to_dict(Errors.WARNING)
        )

    def test_no_product_reference_stays_null(
        self, assembler, population_assembler, timeline_assembler
    ):
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            interventions=[{"name": "Drug A", "administrations": [{"route": "Oral"}]}],
        )
        assert (
            a.study_interventions[0].administrations[0].administrableProductId is None
        )


class TestProductExceptions:
    def test_product_creation_exception_logged(
        self, assembler, population_assembler, timeline_assembler, builder
    ):
        with create_fails(builder, AdministrableProduct):
            a = _execute(
                assembler,
                population_assembler,
                timeline_assembler,
                products=[{"name": "P"}],
            )
        assert a.administrable_products == []

    def test_ingredient_exception_logged(
        self, assembler, population_assembler, timeline_assembler, builder
    ):
        with create_fails(builder, Ingredient):
            a = _execute(
                assembler,
                population_assembler,
                timeline_assembler,
                products=[{"name": "P", "substances": [{"name": "S"}]}],
            )
        assert a.administrable_products[0].ingredients == []

    def test_substance_named_three_times_in_one_product(
        self, assembler, population_assembler, timeline_assembler
    ):
        a = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            products=[{"name": "P", "substances": [{"name": "S"}] * 3}],
        )
        (product,) = a.administrable_products
        assert [i.substance.name for i in product.ingredients] == ["S", "P-S", "P-S-2"]

    def test_substance_none_skipped(
        self, assembler, population_assembler, timeline_assembler, builder
    ):
        with create_fails(builder, Substance, raises=False):
            a = _execute(
                assembler,
                population_assembler,
                timeline_assembler,
                products=[{"name": "P", "substances": [{"name": "S"}]}],
            )
        assert a.administrable_products[0].ingredients == []
