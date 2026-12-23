"""The CDISC C-codes that usdm4 sets, and the labels that mean each of them.

The C-code is the key. A code is set from its C-code alone, and
``Builder.cdisc_code`` reads the term, the code system and its version from the
loaded controlled terminology, so no term is repeated here. A table is a list
of ``(labels, C-code)`` pairs, the labels in upper case, or a dictionary where
the input names each code by one word.
"""

LabelTable = list[tuple[list[str], str]]


def code_for(table: LabelTable, label: str) -> str | None:
    """The C-code of the pair that has ``label``, or None."""
    return next((code for labels, code in table if label in labels), None)


# ---------------------------------------------------------------------------
# Single codes
# ---------------------------------------------------------------------------

# StudyDesign characteristic (C207416) (GitHub 90)
ADAPTIVE_DESIGN = "C98704"
APPROVAL_DATE = "C71476"
APPROVED = "C25425"
DATA_GENERATED_WITHIN_STUDY = "C188866"
# The role of a committee that C215480 has no term for: it has no general
# "committee" term, and DDF-RA lists this code among the committees.
DATA_MONITORING_COMMITTEE = "C142489"
DRAFT = "C85255"
EXCLUSION = "C25370"
GLOBAL = "C68846"
INCLUSION = "C25532"
INTERVENTIONAL_STUDY = "C98388"
INVESTIGATIONAL_MEDICINAL_PRODUCT = "C202579"
NOT_APPLICABLE = "C48660"
OFFICIAL_TITLE = "C207616"
OTHER = "C17649"
PERCENTAGE = "C25613"
PHARMACEUTICAL_COMPANY = "C54149"
PROTOCOL = "C70817"
RANDOMISATION = "C25196"
RANDOMISED = "C46079"
SPONSOR = "C70793"
STRATIFIED_RANDOMISATION = "C147145"
SUBJECT_RIGHTS = "C215666"
SUBJECT_SAFETY = "C215665"
DATA_RELIABILITY = "C215667"
DATA_ROBUSTNESS = "C215668"
UNKNOWN = "C17998"

# ---------------------------------------------------------------------------
# Labels
# ---------------------------------------------------------------------------

# StudyDesign.studyPhase (C66737)
PHASE = [
    (["0", "PRE-CLINICAL", "PRE CLINICAL"], "C54721"),
    (["1", "I"], "C15600"),
    (["1-2", "1/2", "I-II", "I/II"], "C15693"),
    (["1/2/3", "1-2-3", "I/II/III", "I-II-III"], "C198366"),
    (["1/3", "1-3", "I/III", "I-III"], "C198367"),
    (["1A", "IA"], "C199990"),
    (["1B", "IB"], "C199989"),
    (["2", "II"], "C15601"),
    (["2-3", "2/3", "II-III", "II/III"], "C15694"),
    (["2A", "IIA"], "C49686"),
    (["2B", "IIB"], "C49688"),
    (["3", "III"], "C15602"),
    (["3A", "IIIA"], "C49687"),
    (["3B", "IIIB"], "C49689"),
    (["4", "IV"], "C15603"),
    (["5", "V"], "C47865"),
    (["2/3/4", "2-3-4", "II/III/IV", "II-III-IV"], "C217024"),
    # An M11 phase that C66737 does not have (missing_ct.yaml).
    (["3/4", "3-4", "III/IV", "III-IV"], "C217025"),
]
# StudyDefinitionDocumentVersion.status (C188723)
DOCUMENT_STATUS = [
    (["APPROVED"], "C25425"),
    (["DRAFT", "DFT"], "C85255"),
    (["FINAL"], "C25508"),
    (["OBSOLETE"], "C63553"),
    (["PENDING", "PRENDING REVIEW"], "C188862"),
]
# StudyAmendmentReason.code <- M11 amendment reason (C217276)
AMENDMENT_REASON = [
    (["REGULATORY AGENCY REQUEST TO AMEND"], "C207612"),
    (["NEW REGULATORY GUIDANCE"], "C207608"),
    (["IRB/IEC FEEDBACK"], "C207605"),
    (["NEW SAFETY INFORMATION AVAILABLE"], "C207609"),
    (["MANUFACTURING CHANGE"], "C207606"),
    (["IMP ADDITION"], "C207602"),
    (["CHANGE IN STRATEGY"], "C207601"),
    (["CHANGE IN STANDARD OF CARE"], "C207600"),
    (["NEW DATA AVAILABLE (OTHER THAN SAFETY DATA)"], "C207607"),
    (["INVESTIGATOR/SITE FEEDBACK"], "C207604"),
    (["RECRUITMENT DIFFICULTY"], "C207611"),
    (["INCONSISTENCY AND/OR ERROR IN THE PROTOCOL"], "C207603"),
    (["PROTOCOL DESIGN ERROR"], "C207610"),
    (["OTHER"], "C17649"),
    (["NOT APPLICABLE"], "C48660"),
]

# GeographicScope.type of a scope that names an area
AREA_SCOPE = {"COUNTRY": "C25464", "REGION": "C41129"}

# CDISC CT C99076 — Intervention Model
INTERVENTION_MODEL = [
    (["PARALLEL"], "C82639"),
    (["CROSSOVER", "CROSS-OVER", "CROSS OVER"], "C82637"),
    (["SEQUENTIAL", "GROUP SEQUENTIAL"], "C142568"),
    (["FACTORIAL"], "C82638"),
    (["SINGLE GROUP", "SINGLE-GROUP", "SINGLEGROUP"], "C82640"),
]
INTERVENTION_MODEL_DEFAULT = "C82639"

# CDISC CT C174222 — Study Arm Type
ARM_TYPE = [
    (
        [
            "EXPERIMENTAL",
            "EXPERIMENTAL ARM",
            "INVESTIGATIONAL",
            "INVESTIGATIONAL ARM",
        ],
        "C174266",
    ),
    (
        [
            "PLACEBO COMPARATOR",
            "PLACEBO COMPARATOR ARM",
            "PLACEBO CONTROL",
            "PLACEBO CONTROL ARM",
        ],
        "C174268",
    ),
    (["ACTIVE COMPARATOR", "ACTIVE COMPARATOR ARM"], "C174267"),
    (
        [
            "SHAM COMPARATOR",
            "SHAM COMPARATOR ARM",
            "SHAM INTERVENTION",
            "SHAM INTERVENTION ARM",
        ],
        "C174269",
    ),
    (["NO INTERVENTION", "NO INTERVENTION ARM"], "C174270"),
    (["CONTROL", "CONTROL ARM"], "C174226"),
    (
        [
            "TREATMENT",
            "TREATMENT ARM",
            "PROTOCOL TREATMENT",
            "PROTOCOL TREATMENT ARM",
        ],
        "C15538",
    ),
]
ARM_TYPE_DEFAULT = "C174266"

# CDISC CT C99078 — Intervention Type
INTERVENTION_TYPE = [
    (["DRUG", "PHARMACOLOGIC SUBSTANCE"], "C1909"),
    (["DEVICE", "MEDICAL DEVICE"], "C16830"),
    (
        [
            "BEHAVIORAL",
            "BEHAVIOURAL",
            "BEHAVIORAL INTERVENTION",
            "BEHAVIORAL THERAPY",
        ],
        "C15184",
    ),
    (["PROCEDURE", "PHYSICAL MEDICAL PROCEDURE", "MEDICAL PROCEDURE"], "C98769"),
    (["BIOLOGICAL", "BIOLOGIC", "BIOLOGICAL AGENT"], "C307"),
    (["VACCINE"], "C923"),
    (["RADIATION", "RADIATION THERAPY"], "C15313"),
    (["GENETIC", "GENE THERAPY"], "C15238"),
    # M11 intervention types C99078 holds (GitHub 103).
    (["COMBINATION PRODUCT", "COMBINATION"], "C54696"),
    (["DIAGNOSTIC", "DIAGNOSTIC TEST", "DIAGNOSTIC PROCEDURE"], "C18020"),
    (["DIETARY SUPPLEMENT"], "C1505"),
    (["NON-SURGICAL PROCEDURE", "NON SURGICAL PROCEDURE"], "C218507"),
    (["SURGERY", "SURGICAL PROCEDURE"], "C15329"),
]
INTERVENTION_TYPE_DEFAULT = "C1909"

# CDISC CT C207417 — Study Intervention Role
INTERVENTION_ROLE = [
    (
        [
            "INVESTIGATIONAL TREATMENT",
            "EXPERIMENTAL INTERVENTION",
            "INVESTIGATIONAL",
            "PROTOCOL AGENT",
        ],
        "C41161",
    ),
    (["PLACEBO COMPARATOR", "PLACEBO"], "C753"),
    (["BACKGROUND TREATMENT", "BACKGROUND"], "C165822"),
    (["ACTIVE COMPARATOR", "ACTIVE CONTROL"], "C68609"),
    (["RESCUE MEDICINE", "RESCUE MEDICATION", "RESCUE MEDICATIONS"], "C165835"),
    (["CHALLENGE AGENT"], "C158128"),
    (["DIAGNOSTIC", "DIAGNOSTIC PROCEDURE"], "C18020"),
]
INTERVENTION_ROLE_DEFAULT = "C41161"

# CDISC CT C66781 — Age Unit
AGE_UNIT = [
    (["YEARS", "YEAR", "YR", "YRS", "Y"], "C29848"),
    (["MONTHS", "MONTH", "MTH", "MTHS"], "C29846"),
    (["WEEKS", "WEEK", "WK", "WKS", "W"], "C29844"),
    (["DAYS", "DAY", "DY", "DYS", "D"], "C25301"),
    (["HOURS", "HOUR", "HR", "HRS", "H"], "C25529"),
]
AGE_UNIT_DEFAULT = "C29848"

# CDISC CT C66732 — Sex of Participants
SEX = [
    (["MALE", "M"], "C20197"),
    (["FEMALE", "F"], "C16576"),
]
SEX_DEFAULT = "C16576"

# CDISC CT C66729 — Route of Administration
ROUTE = [
    (["ORAL", "PO", "BY MOUTH"], "C38288"),
    (["INTRAVENOUS", "IV"], "C38276"),
    (["INTRAMUSCULAR", "IM"], "C28161"),
    (["SUBCUTANEOUS", "SC", "SUBDERMAL"], "C38299"),
    (["INHALATION", "INHALED", "RESPIRATORY", "RESPIRATORY (INHALATION)"], "C38216"),
    (["NASAL", "INTRANASAL"], "C38284"),
    (["RECTAL", "PR"], "C38295"),
    (["TOPICAL", "TOP"], "C38304"),
    (["SUBLINGUAL", "SL"], "C38300"),
    (["BUCCAL"], "C38193"),
]

# CDISC CT C215483 — Administrable product sourcing; printed short forms.
SOURCING = [
    (["CENTRAL", "CENTRALLY"], "C215659"),
    (["LOCAL", "LOCALLY"], "C215660"),
]

# CDISC CT C71113 — Frequency
FREQUENCY = [
    (
        [
            "ONCE DAILY",
            "DAILY",
            "QD",
            "ONCE PER DAY",
            "ONE TIME PER DAY",
            "PER DAY",
        ],
        "C25473",
    ),
    (["TWICE DAILY", "BID", "TWO TIMES PER DAY", "TWO TIMES DAILY"], "C64496"),
    (["THREE TIMES DAILY", "TID", "THREE TIMES PER DAY"], "C64527"),
    (["FOUR TIMES DAILY", "QID", "FOUR TIMES PER DAY"], "C64530"),
    (["WEEKLY", "ONCE WEEKLY", "ONE TIME PER WEEK", "ONCE PER WEEK", "QW"], "C64526"),
    (["MONTHLY", "QM", "EVERY MONTH", "ONCE MONTHLY", "PER MONTH"], "C64498"),
    (["EVERY OTHER DAY", "QOD", "Q2D", "EVERY SECOND DAY"], "C64525"),
    (["EVERY HOUR", "QH", "HOURLY"], "C64510"),
    (["AS NEEDED", "PRN"], "C64499"),
    (["ONCE", "ONE TIME", "SINGLE DOSE"], "C64576"),
]

# CDISC CT C188725 — Objective Level
OBJECTIVE_LEVEL = [
    (["PRIMARY", "PRIMARY OBJECTIVE", "TRIAL PRIMARY OBJECTIVE"], "C85826"),
    (["SECONDARY", "SECONDARY OBJECTIVE", "TRIAL SECONDARY OBJECTIVE"], "C85827"),
    (
        [
            "EXPLORATORY",
            "EXPLORATORY OBJECTIVE",
            "TRIAL EXPLORATORY OBJECTIVE",
            "TERTIARY",
            "TERTIARY OBJECTIVE",
        ],
        "C163559",
    ),
]
OBJECTIVE_LEVEL_DEFAULT = "C85826"

# CDISC CT C188726 — Endpoint Level
ENDPOINT_LEVEL = [
    (["PRIMARY", "PRIMARY ENDPOINT"], "C94496"),
    (["SECONDARY", "SECONDARY ENDPOINT"], "C139173"),
    (
        [
            "EXPLORATORY",
            "EXPLORATORY ENDPOINT",
            "TERTIARY",
            "TERTIARY ENDPOINT",
        ],
        "C170559",
    ),
]
ENDPOINT_LEVEL_DEFAULT = "C94496"

# M11 1.1.2 (Overall Design). These have no default: a value that is not
# stated, or is stated in a form the table does not know, is not invented.
# Hyphens and underscores in the text are read as spaces, and a trailing full
# stop is dropped.

# StudyDesign.characteristics (C207416) <- M11 Site Distribution (C217049)
SITE_DISTRIBUTION = [
    (
        ["SINGLE CENTRE", "SINGLE CENTER", "SINGLE SITE", "SINGLE CENTER STUDY"],
        "C217004",
    ),
    (
        [
            "MULTICENTRE",
            "MULTICENTER",
            "MULTI CENTRE",
            "MULTI CENTER",
            "MULTI SITE",
            "MULTISITE",
            "MULTICENTER STUDY",
        ],
        "C217005",
    ),
]

# StudyDesign.characteristics (C207416) <- M11 Site Geographic Scope (C217050)
SITE_GEOGRAPHIC_SCOPE = [
    (["SINGLE COUNTRY"], "C217006"),
    (["MULTIPLE COUNTRIES", "MULTI COUNTRY", "MULTINATIONAL"], "C217007"),
]

# StudyDesign.characteristics (C207416) <- M11 Intervention Assignment
# Method (C217280). Only randomisation has a characteristic; M11's
# "No Intervention Assignment Method" and "Other" have no USDM home and
# yield no code (DDF-RA m11_mapping.xlsx).
INTERVENTION_ASSIGNMENT_METHOD = [
    (["RANDOMISATION", "RANDOMIZATION", "RANDOMISED", "RANDOMIZED"], "C46079"),
    (["STRATIFIED RANDOMISATION", "STRATIFIED RANDOMIZATION"], "C147145"),
]
INTERVENTION_ASSIGNMENT_NO_CODE = [
    "NO INTERVENTION ASSIGNMENT METHOD",
    "OTHER",
    "NOT APPLICABLE",
]
# StudyDesign extension IAM_EXT_URL <- M11 Intervention Assignment Method
# (C217280), GitHub 98
STRATIFIED_ASSIGNMENT = ["STRATIFIED RANDOMISATION", "STRATIFIED RANDOMIZATION"]
INTERVENTION_ASSIGNMENT_TERM = [
    (
        [
            "RANDOMISATION",
            "RANDOMIZATION",
            "RANDOMISED",
            "RANDOMIZED",
            *STRATIFIED_ASSIGNMENT,
        ],
        "C25196",
    ),
    (["NO INTERVENTION ASSIGNMENT METHOD"], "C222801"),
    (["OTHER"], "C17649"),
]

# StudyDesign extension CT_EXT_URL <- M11 Control Type (C217279), GitHub 86
CONTROL_TYPE = [
    (["PLACEBO"], "C49648"),
    (["ACTIVE COMPARATOR"], "C49649"),
    (["DOSE RESPONSE"], "C120841"),
    (["DIFFERENT DOSE OR REGIMEN"], "C218505"),
    (["EXTERNAL"], "C218506"),
    (["SHAM PROCEDURE"], "C184727"),
    (["NO CONTROL"], "C28280"),
]

# InterventionalStudyDesign.blindingSchema (C66735) <- M11 Trial Blind
# Schema (C217051)
BLINDING_SCHEMA = [
    (["DOUBLE BLIND", "DOUBLE BLIND STUDY", "DOUBLE MASKED"], "C15228"),
    (["SINGLE BLIND", "SINGLE BLIND STUDY", "SINGLE MASKED"], "C28233"),
    (["OPEN LABEL", "OPEN LABEL STUDY", "OPEN"], "C49659"),
    (["OBSERVER BLIND", "OBSERVER BLIND STUDY"], "C187674"),
]

# StudyRole.code (C215480) <- M11 Blinded Role (C217281). M11
# "Participant" (C142710) is not a USDM role term; USDM's is Study
# Subject (C41189). M11 "Not Applicable" means no blinded role.
BLINDED_ROLE = [
    (["PARTICIPANT", "PARTICIPANTS", "SUBJECT", "STUDY SUBJECT"], "C41189"),
    (["INVESTIGATOR", "INVESTIGATORS"], "C25936"),
    (["CARE PROVIDER", "CARE PROVIDERS", "CAREGIVER"], "C17445"),
    (["OUTCOMES ASSESSOR", "OUTCOME ASSESSOR", "OUTCOMES ASSESSORS"], "C207599"),
    (["SPONSOR"], "C70793"),
]

# StudyRole.code (C215480) <- M11 Independent Committee Name (C217282)
INDEPENDENT_COMMITTEE = [
    (["INDEPENDENT DATA MONITORING COMMITTEE", "IDMC"], "C142578"),
    (["DOSE ESCALATION COMMITTEE", "DEC"], "C215671"),
    (["ENDPOINT ADJUDICATION COMMITTEE", "ADJUDICATION COMMITTEE", "EAC"], "C78726"),
]

# StudyRole.code (C215480), by the role of an organization or person
ROLE: dict[str, str] = {
    "co-sponsor": "C215669",
    "manufacturer": "C25392",
    "investigator": "C25936",
    "pharmacovigilance": "C215673",
    "project manager": "C51851",
    "local sponsor": "C215670",
    "laboratory": "C37984",
    "study subject": "C41189",
    "medical expert": "C51876",
    # An extra code in the extensible codelist, NCIt "Signed By"
    # (tools/extra_ct.yaml), until a signatory role term is published
    # (GitHub 113).
    "sponsor signatory": "C125891",
    "statistician": "C51877",
    "idmc": "C142578",
    "care provider": "C17445",
    "principal investigator": "C19924",
    "outcomes assessor": "C207599",
    "dec": "C215671",
    "clinical trial physician": "C215672",
    "sponsor": "C70793",
    "adjudication committee": "C78726",
    "study site": "C80403",
    "dsmb": "C142489",
    "regulatory agency": "C188863",
    "contract research": "C215662",
}

# StudyTitle.type (C207419)
TITLE: dict[str, str] = {
    "brief": "C207615",
    "official": "C207616",
    "public": "C207617",
    "scientific": "C207618",
    "acronym": "C207646",
}

# Organization.type (C188724)
ORGANIZATION: dict[str, str] = {
    "registry": "C93453",
    "regulator": "C188863",
    "healthcare": "C21541",
    "pharma": "C54149",
    "lab": "C37984",
    "cro": "C54148",
    "gov": "C199144",
    "academic": "C18240",
    "medical_device": "C215661",
    "unknown": "C17998",
}

# NCIt concepts that are in no loaded codelist, so each needs its term here.
NCIT_SYSTEM = "http://ncicb.nci.nih.gov/xml/owl/EVS/Thesaurus.owl"
NCIT_VERSION = "25.12e"

# Ingredient.role
ACTIVE_INGREDIENT = ("C82533", "Active Ingredient")

# The identifier type extension (SIT_EXT_URL), by the identifier's scope.
IDENTIFIER_TYPE: dict[str, tuple[str, str]] = {
    "nct": ("C172240", "Clinicaltrials.gov Identifier"),
    "jrct": ("C218687", "Japan Registry for Clinical Trials Number"),
    "nmpa": ("C218688", "NMPA IND Number"),
    "other": ("C218690", "Other Regulatory or Clinical Trial Identifier"),
    "who": ("C218689", "WHO/UTN Number"),
    "ema": ("C218684", "EU Clinical Trial Register Number"),
    "fda-ind": ("C218685", "US FDA Investigational New Drug Application Number"),
    "fda-ide": (
        "C218686",
        "US FDA Investigational Device Exemption Application Number",
    ),
}

# ---------------------------------------------------------------------------
# M11 terms
# ---------------------------------------------------------------------------

# The M11 term of each trial phase (C217045), which differs from the CDISC term
# of the same C-code: "Phase 1" and "Phase I Trial". In the order of the M11
# specification.
M11_TRIAL_PHASE_PTS: dict[str, str] = {
    "C54721": "Early Phase 1",
    "C15600": "Phase 1",
    "C15693": "Phase 1/Phase 2",
    "C198366": "Phase 1/Phase 2/Phase 3",
    "C198367": "Phase 1/Phase 3",
    "C15601": "Phase 2",
    "C15694": "Phase 2/Phase 3",
    "C217024": "Phase 2/Phase 3/Phase 4",
    "C15602": "Phase 3",
    "C217025": "Phase 3/Phase 4",
    "C15603": "Phase 4",
}
