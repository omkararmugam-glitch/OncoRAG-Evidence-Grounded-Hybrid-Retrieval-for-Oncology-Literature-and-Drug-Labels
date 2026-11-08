"""
The antineoplastic and cancer-supportive-care agents whose FDA labels this
corpus indexes.

WHY A LIST AND NOT A SEARCH
---------------------------
DailyMed has no "oncology" filter. It can be searched by drug name, by labeler,
by NDC or by pharmacologic class, and the pharmacologic-class route looks
appealing until you try it: "ANTINEOPLASTIC AGENT" as an Established
Pharmacologic Class covers cytotoxics but misses most targeted agents and
immunotherapies (which are classed by mechanism - "Kinase Inhibitor", "PD-1
Blocking Antibody"), while picking up non-oncology uses of the same molecules
(methotrexate for rheumatoid arthritis, hydroxyurea for sickle cell).

So the drug list is explicit. That has a cost and a benefit, both worth being
clear about:

  COST - it is a snapshot. An agent approved after this list was written is not
  in the corpus, and the corpus cannot tell you that. It is a fixed list, not a
  live view of the FDA's approvals.

  BENEFIT - every label in the tier is there because a named oncology agent put
  it there, which is checkable. Nothing arrives because a classifier guessed.

SUPPORTIVE-CARE AGENTS ARE INCLUDED, AND MARKED. Antiemetics, G-CSFs, bone
agents and the rest are a real part of oncology practice and a real part of
what a cancer patient is prescribed. They are listed separately below so a
report can say how much of the tier is cytotoxic/targeted therapy and how much
is supportive care, rather than calling all of it "cancer drugs".
"""

from __future__ import annotations

# ---------------------------------------------------------------- cytotoxics
CYTOTOXIC: tuple[str, ...] = (
    "cyclophosphamide", "ifosfamide", "bendamustine", "melphalan", "busulfan",
    "chlorambucil", "carmustine", "lomustine", "temozolomide", "dacarbazine",
    "procarbazine", "thiotepa", "trabectedin", "altretamine",
    "cisplatin", "carboplatin", "oxaliplatin",
    "doxorubicin", "daunorubicin", "epirubicin", "idarubicin", "mitoxantrone",
    "bleomycin", "dactinomycin", "mitomycin", "valrubicin",
    "methotrexate", "pemetrexed", "pralatrexate", "fluorouracil",
    "capecitabine", "cytarabine", "gemcitabine", "fludarabine", "cladribine",
    "clofarabine", "nelarabine", "azacitidine", "decitabine", "mercaptopurine",
    "thioguanine", "hydroxyurea", "floxuridine", "trifluridine",
    "paclitaxel", "docetaxel", "cabazitaxel", "vinblastine", "vincristine",
    "vinorelbine", "eribulin", "ixabepilone", "estramustine",
    "etoposide", "teniposide", "topotecan", "irinotecan", "omacetaxine",
    "asparaginase", "pegaspargase", "calaspargase", "arsenic trioxide",
    "mechlorethamine", "streptozocin", "pentostatin", "belotecan",
)

# ------------------------------------------------------- targeted / small mol
TARGETED: tuple[str, ...] = (
    "imatinib", "dasatinib", "nilotinib", "bosutinib", "ponatinib", "asciminib",
    "erlotinib", "gefitinib", "afatinib", "osimertinib", "dacomitinib",
    "mobocertinib", "lapatinib", "neratinib", "tucatinib", "pyrotinib",
    "crizotinib", "ceritinib", "alectinib", "brigatinib", "lorlatinib",
    "entrectinib", "larotrectinib", "repotrectinib", "selpercatinib",
    "pralsetinib", "capmatinib", "tepotinib", "sotorasib", "adagrasib",
    "vemurafenib", "dabrafenib", "encorafenib", "trametinib", "cobimetinib",
    "binimetinib", "selumetinib", "sorafenib", "sunitinib", "pazopanib",
    "axitinib", "cabozantinib", "lenvatinib", "regorafenib", "vandetanib",
    "tivozanib", "fruquintinib", "ripretinib", "avapritinib", "pexidartinib",
    "palbociclib", "ribociclib", "abemaciclib", "everolimus", "temsirolimus",
    "alpelisib", "capivasertib", "idelalisib", "duvelisib", "copanlisib",
    "ibrutinib", "acalabrutinib", "zanubrutinib", "pirtobrutinib",
    "venetoclax", "navitoclax", "olaparib", "niraparib", "rucaparib",
    "talazoparib", "bortezomib", "carfilzomib", "ixazomib",
    "vorinostat", "romidepsin", "belinostat", "panobinostat",
    "ruxolitinib", "fedratinib", "pacritinib", "momelotinib",
    "midostaurin", "gilteritinib", "quizartinib", "ivosidenib", "enasidenib",
    "olutasidenib", "glasdegib", "vismodegib", "sonidegib",
    "lenalidomide", "pomalidomide", "thalidomide", "selinexor",
    "tazemetostat", "tucidinostat", "erdafitinib", "pemigatinib",
    "infigratinib", "futibatinib", "niraparib and abiraterone",
    "abiraterone", "enzalutamide", "apalutamide", "darolutamide",
    "bicalutamide", "flutamide", "nilutamide", "tamoxifen", "toremifene",
    "raloxifene", "anastrozole", "letrozole", "exemestane", "fulvestrant",
    "elacestrant", "megestrol", "leuprolide", "goserelin", "triptorelin",
    "degarelix", "relugolix", "mitotane", "lonafarnib", "tagraxofusp",
    "maribavir", "tretinoin", "bexarotene", "lenvatinib and everolimus",
)

# ------------------------------------------------------- biologics / antibody
BIOLOGIC: tuple[str, ...] = (
    "trastuzumab", "pertuzumab", "margetuximab", "ado-trastuzumab emtansine",
    "fam-trastuzumab deruxtecan", "bevacizumab", "ramucirumab", "ziv-aflibercept",
    "cetuximab", "panitumumab", "necitumumab", "amivantamab",
    "rituximab", "obinutuzumab", "ofatumumab", "ibritumomab",
    "alemtuzumab", "daratumumab", "isatuximab", "elotuzumab",
    "brentuximab vedotin", "polatuzumab vedotin", "enfortumab vedotin",
    "sacituzumab govitecan", "gemtuzumab ozogamicin", "inotuzumab ozogamicin",
    "moxetumomab pasudotox", "belantamab mafodotin", "tisotumab vedotin",
    "loncastuximab tesirine", "mirvetuximab soravtansine",
    "pembrolizumab", "nivolumab", "cemiplimab", "dostarlimab", "retifanlimab",
    "toripalimab", "tislelizumab", "atezolizumab", "durvalumab", "avelumab",
    "ipilimumab", "tremelimumab", "relatlimab",
    "blinatumomab", "teclistamab", "talquetamab", "elranatamab",
    "mosunetuzumab", "glofitamab", "epcoritamab", "tarlatamab",
    "tebentafusp", "catumaxomab", "dinutuximab", "naxitamab",
    "olaratumab", "mogamulizumab", "tafasitamab", "denileukin diftitox",
    "aldesleukin", "interferon alfa-2b", "peginterferon",
    "sipuleucel-t", "talimogene laherparepvec",
    "tisagenlecleucel", "axicabtagene ciloleucel", "brexucabtagene autoleucel",
    "lisocabtagene maraleucel", "idecabtagene vicleucel",
    "ciltacabtagene autoleucel", "nadofaragene firadenovec",
)

# ---------------------------------------------------------- supportive care
SUPPORTIVE: tuple[str, ...] = (
    "ondansetron", "granisetron", "palonosetron", "dolasetron",
    "aprepitant", "fosaprepitant", "rolapitant", "netupitant",
    "dexamethasone", "dronabinol", "olanzapine",
    "filgrastim", "pegfilgrastim", "tbo-filgrastim", "sargramostim",
    "eflapegrastim", "efbemalenograstim", "plerixafor",
    "epoetin alfa", "darbepoetin alfa", "romiplostim", "eltrombopag",
    "avatrombopag", "oprelvekin",
    "zoledronic acid", "pamidronate", "denosumab", "radium ra 223 dichloride",
    "mesna", "amifostine", "dexrazoxane", "leucovorin", "levoleucovorin",
    "glucarpidase", "rasburicase", "allopurinol",
    "palifermin", "uridine triacetate", "elotuzumab and lenalidomide",
    "fosnetupitant", "lurbinectedin", "trilaciclib",
    "scopolamine", "megestrol acetate", "medroxyprogesterone",
)

DRUG_GROUPS: dict[str, tuple[str, ...]] = {
    "cytotoxic": CYTOTOXIC,
    "targeted": TARGETED,
    "biologic": BIOLOGIC,
    "supportive_care": SUPPORTIVE,
}

# One flat, de-duplicated, ordered list. Order is group order then list order,
# so a run that stops early has covered whole groups rather than a random slice.
ALL_DRUGS: tuple[str, ...] = tuple(
    dict.fromkeys(name for group in DRUG_GROUPS.values() for name in group)
)

DRUG_GROUP_OF: dict[str, str] = {
    name: group for group, names in DRUG_GROUPS.items() for name in names
}
