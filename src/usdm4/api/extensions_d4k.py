# d4k Extension Identifiers

CS_EXT_URL = "www.d4k.dk/usdm/extensions/001"  # Confidentiality statement
OV_EXT_URL = "www.d4k.dk/usdm/extensions/002"  # Original protocol (original version)
SI_EXT_URL = (
    "www.d4k.dk/usdm/extensions/003"  # Site identifier scope. An array of extensions.
)
CC_EXT_URL = "www.d4k.dk/usdm/extensions/004"  # Compund codes
CN_EXT_URL = "www.d4k.dk/usdm/extensions/005"  # Compund names
MECDL_EXT_URL = (
    "www.d4k.dk/usdm/extensions/006"  # Medical expert contact details location
)
# 007, Sponsor signatory text, retired (GitHub 113): the signatory is an
# AssignedPerson under the signatory role. Never reuse 007.
SAL_EXT_URL = "www.d4k.dk/usdm/extensions/008"  # Sponsor approval info location
SIT_EXT_URL = "www.d4k.dk/usdm/extensions/009"  # Study identifier type
APCD_EXT_URL = "www.d4k.dk/usdm/extensions/010"  # Assigned person contact details

# Timeline classification, set when the SoA input carries one. A sampling or
# dosing profile is a standalone timeline timed relative to a dose or a meal
# rather than to the study calendar, and what kind of table it was read from is
# worth keeping: a consumer sophisticated enough to connect a profile into the
# main timeline needs to know which timelines are profiles, which way round the
# source table ran, and in what unit.
#
# One concept per URL, matching every extension above. These four are emitted
# together or not at all, so the presence of TLF is what marks a timeline as a
# profile — its values name profile families.
TLF_EXT_URL = "www.d4k.dk/usdm/extensions/011"  # Timeline source family
TLO_EXT_URL = "www.d4k.dk/usdm/extensions/012"  # Timeline source orientation
TLU_EXT_URL = "www.d4k.dk/usdm/extensions/013"  # Timeline timing-axis unit
TLP_EXT_URL = "www.d4k.dk/usdm/extensions/014"  # Timeline source placement

# Intervention model provenance, set when the assembler had to DEFAULT the study
# design's ``model`` rather than encode a value the caller supplied. ``model`` is
# required on InterventionalStudyDesign and validated against C99076, so a design
# whose model was never stated still carries a real term from that codelist.
# Without this attribute nothing on the output distinguishes that term from one
# the caller asserted. Absent on every design whose model was decoded, which is
# what every design carried before.
IMP_EXT_URL = "www.d4k.dk/usdm/extensions/015"  # Intervention model provenance

# Timeline type: the input's ``ScheduleTimelineInput.type`` (``main``,
# ``follow_up``, ``profile``, ...), written on every built ScheduleTimeline.
# For debugging and for assessing how well callers type their timelines.
# Nothing in the build reads it; TLF still marks profiles.
TLT_EXT_URL = "www.d4k.dk/usdm/extensions/016"  # Timeline type

# Epoch provenance, set on the one epoch the study design assembler SYNTHESISES
# when arms name interventions and no epoch exists. USDM links an arm to its
# interventions only through a study cell, and a cell needs an epoch, so without
# it the link is lost. The epoch is typed Treatment Epoch like every epoch the
# timeline build makes, so this attribute is the only thing that separates it
# from a stated one. Anything that exports epochs must skip an epoch carrying it.
EPP_EXT_URL = "www.d4k.dk/usdm/extensions/017"  # Epoch provenance

# M11 1.1.2 Control Type (codelist C217279), at most one attribute (M11
# cardinality One to one), valueCode. USDM has no home for it: StudyDesign.characteristics is
# bound to C207416, which holds none of these terms, and arm types cannot
# express Dose Response, Different Dose or Regimen or External (GitHub 86).
CT_EXT_URL = "www.d4k.dk/usdm/extensions/018"  # Control type

# M11 1.1.2 Intervention Assignment Method (C217280), Randomisation Type, Other
# Intervention Assignment Method and Stratification Indicator (GitHub 98). USDM
# 4.0 has no home for them; USDM 4.1 adds InterventionalStudyDesign.
# interventionAssignment for this. Until 4.1 is published the values are held
# in the same shape: one IA_EXT_URL attribute on the study design, written when
# any value is stated, holding one child attribute per stated value. Nothing is
# defaulted. The children become assignmentMethod, isStratified, otherMethod
# and randomizationType.
IA_EXT_URL = "www.d4k.dk/usdm/extensions/019"  # Intervention assignment
IAM_EXT_URL = "www.d4k.dk/usdm/extensions/020"  # Assignment method, valueCode
IAS_EXT_URL = "www.d4k.dk/usdm/extensions/021"  # Is stratified, valueBoolean
IAO_EXT_URL = "www.d4k.dk/usdm/extensions/022"  # Other method, valueString
IAR_EXT_URL = "www.d4k.dk/usdm/extensions/023"  # Randomisation type, valueString

# M11 9.2 trial-related safety event reporting table (GitHub 109). USDM 4.0 has
# no home for it. CDISC has proposed a USDM 4.1 class with one row per event
# type. One SER_EXT_URL attribute on the StudyVersion per row, in input order,
# whose value (valueExtensionClass) is a SERC_EXT_URL extension class holding
# one attribute per stated column. Nothing is defaulted.
SER_EXT_URL = "www.d4k.dk/usdm/extensions/024"  # Safety event reporting row
SERC_EXT_URL = "www.d4k.dk/usdm/extensions/025"  # Safety event reporting class
SERT_EXT_URL = "www.d4k.dk/usdm/extensions/026"  # Event type (C217287), valueCode
SERO_EXT_URL = "www.d4k.dk/usdm/extensions/027"  # Other event type, valueString
SERU_EXT_URL = "www.d4k.dk/usdm/extensions/028"  # Situational scope, valueString
SERS_EXT_URL = "www.d4k.dk/usdm/extensions/029"  # Reporting period start, valueString
SERE_EXT_URL = "www.d4k.dk/usdm/extensions/030"  # Reporting period end, valueString
SERG_EXT_URL = "www.d4k.dk/usdm/extensions/031"  # Reporting timing, valueString
SERM_EXT_URL = "www.d4k.dk/usdm/extensions/032"  # Reporting method, valueString
SERB_EXT_URL = "www.d4k.dk/usdm/extensions/033"  # Backup reporting method, valueString

# The text columns of a row: assembler input name -> extension URL.
SER_TEXT_URLS = {
    "other_event_type": SERO_EXT_URL,
    "situational_scope": SERU_EXT_URL,
    "reporting_period_start": SERS_EXT_URL,
    "reporting_period_end": SERE_EXT_URL,
    "reporting_timing": SERG_EXT_URL,
    "reporting_method": SERM_EXT_URL,
    "backup_reporting_method": SERB_EXT_URL,
}

# M11 Title Page Sponsor Signatory Location (GitHub 113): where the signatory
# information can be found, held when the entry names no signatory. Never
# held with a signatory person. Mirrors MECDL_EXT_URL and SAL_EXT_URL.
SSL_EXT_URL = "www.d4k.dk/usdm/extensions/034"  # Sponsor signatory location

# M11 12.3 "specify alternative location" (GitHub 114): where the Overview of
# Changes from each prior amendment can be found, when the protocol does not
# give it in 12.3. One per section, so held once on the study version.
PADL_EXT_URL = "www.d4k.dk/usdm/extensions/035"  # Prior amendments details location

# Timeline provenance (GitHub 126), set on the blank main timeline the assembler
# SYNTHESISES when a planned duration of trial participation is stated and the
# study has no timeline. USDM holds that duration on the main timeline only. The
# blank timeline has no activity, so it says nothing of the protocol's schedule.
# Anything that exports timelines must skip a timeline carrying it.
BTL_EXT_URL = "www.d4k.dk/usdm/extensions/036"  # Timeline provenance

# Dose form provenance (GitHub 126), set on a product whose required
# ``administrableDoseForm`` the assembler had to DEFAULT to Unknown: none
# supplied, or a text in neither code list, which the value then holds. A dose
# form that was coded, or is held as an EDQM alias code, carries no attribute.
DFP_EXT_URL = "www.d4k.dk/usdm/extensions/037"  # Dose form provenance
