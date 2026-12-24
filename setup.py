import setuptools

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

package_info = {}
with open("src/usdm4/__info__.py", encoding="utf-8") as fp:
    exec(fp.read(), package_info)

setuptools.setup(
    name="usdm4",
    version=package_info["__package_version__"],
    author="D Iberson-Hurst",
    author_email="",
    description="A python package for using the CDISC TransCelerate USDM, version 4",
    long_description=long_description,
    long_description_content_type="text/markdown",
    # The CORE engine needs 3.12.
    python_requires=">=3.12",
    install_requires=[
        "simple_error_log>=0.8.0",
        "python-dateutil>=2.9.0",
        "cdisc-rules-engine>=1.0.0",
        # The CORE engine sets no upper limit but uses options pandas 4 removes.
        "pandas>=3.0.0,<4",
        "platformdirs>=3.0",
        "jsonschema>=4.18",
        "lxml>=4.9",
        "beautifulsoup4>=4.13.1",
        "pyyaml>=6.0",
        "requests>=2.31",
        "pydantic>=2.0",
        "typing_extensions>=4.5",
    ],
    packages=setuptools.find_packages(where="src"),
    package_dir={"": "src"},
    package_data={
        "usdm4": [
            # House-style short names for activities and epochs — curated
            # head of the vocabulary, read by TimelineAssembler.
            "assembler/data/house_names.yaml",
            "ct/cdisc/library_cache/library_cache_all.yaml",
            "ct/cdisc/library_cache/library_cache_usdm.yaml",
            "ct/cdisc/config/ct_config.yaml",
            "ct/cdisc/missing/missing_ct.yaml",
            "ct/cdisc/missing/m11_codelists.yaml",
            "ct/edqm/dose_forms.yaml",
            "ct/iso/iso3166/iso3166.json",
            "ct/iso/iso639/iso639.json",
            "bc/cdisc/library_cache/library_cache.yaml",
            # CORE USDM JSON Schemas (bundled from cdisc-rules-engine
            # v1.0.0 resources/cache/usdm-*-schema.pkl, stored as JSON) —
            # required by CoreValidator for schema-conformance rules
            # (CORE-000938 / DDF00126) and by the matching d4k rules. See issue #54.
            "core/data/usdm-3-0-schema.json",
            "core/data/usdm-4-0-schema.json",
            # JSONata functions of the CORE rules, also from v1.0.0
            "core/data/jsonata/*.jsonata",
            # USDM-XHTML 1.0 schema (bundled from
            # cdisc-rules-engine v1.0.0) — required by rules/xhtml_validation.py
            # for DDF00187 / DDF00247 and by the CORE engine.
            "rules/library/schema/xml/cdisc-usdm-xhtml-1.0/*.xsd",
            "rules/library/schema/xml/xhtml-1.1/*.xsd",
        ]
    },
    classifiers=[
        "Intended Audience :: Developers",
        "Programming Language :: Python",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.12",
        "Operating System :: OS Independent",
    ],
)
