# Stage A item 5: stored titles against the DailyMed source titles

717 FDA labels compared with the title in DailyMed's own listing (`spls.json`, cached under `data/cache/dailymed`).

| Result | Documents |
|---|---:|
| compared | 717 |
| case_changed_and_labeler_dropped | 582 |
| cut_short_and_labeler_dropped | 135 |
| unclosed_bracket_in_stored | 6 |
| no_source_title_in_cache | 2 |
| source_over_160_chars | 2 |

`_pretty_title` in `src/dailymed_cleaner.py` rewrites the listing title: it title-cases an all-capitals title, drops the `[LABELER]` suffix, keeps only the first two comma parts and cuts at 160 characters. So `OGIVRI (TRASTUZUMAB-DKST) KIT` is stored as `Ogivri (Trastuzumab-Dkst) Kit`, which is not the source's title.

## 25 examples

| Source (DailyMed) | Stored | Differences |
|---|---|---|
| CYCLOPHOSPHAMIDE CAPSULE [AMNEAL PHARMACEUTICALS LLC] | Cyclophosphamide Capsule | case_changed_and_labeler_dropped |
| CYCLOPHOSPHAMIDE (CYCLOPHOSPHAMIDE FOR INJECTION) INJECTION, POWDER, FOR SOLUTION [HISUN PHARMACEUTICALS USA, INC.] | Cyclophosphamide (Cyclophosphamide For Injection) Injection, Powder | cut_short_and_labeler_dropped |
| CYCLOPHOSPHAMIDE CAPSULE [OPKO PHARMACEUTICALS, LLC] | Cyclophosphamide Capsule | case_changed_and_labeler_dropped |
| CYCLOPHOSPHAMIDE CAPSULE [OPKO PHARMACEUTICALS, LLC] | Cyclophosphamide Capsule | case_changed_and_labeler_dropped |
| FRINDOVYX (CYCLOPHOSPHAMIDE) INJECTION [AVYXA PHARMA, LLC] | Frindovyx (Cyclophosphamide) Injection | case_changed_and_labeler_dropped |
| IFOSFAMIDE INJECTION, POWDER, FOR SOLUTION [BAXTER HEALTHCARE COMPANY] | Ifosfamide Injection, Powder | cut_short_and_labeler_dropped |
| IFEX (IFOSFAMIDE) INJECTION, POWDER, FOR SOLUTION [BAXTER HEALTHCARE CORPORATION] | Ifex (Ifosfamide) Injection, Powder | cut_short_and_labeler_dropped |
| IFOSFAMIDE INJECTION, POWDER, FOR SOLUTION [BAXTER HEALTHCARE COMPANY] | Ifosfamide Injection, Powder | cut_short_and_labeler_dropped |
| IFOSFAMIDE INJECTION, SOLUTION [MEITHEAL PHARMACEUTICAL INC.] | Ifosfamide Injection, Solution | case_changed_and_labeler_dropped |
| IFOSFAMIDE INJECTION [HIKMA PHARMACEUTICALS USA INC.] | Ifosfamide Injection | case_changed_and_labeler_dropped |
| GOBARDEN (BENDAMUSTINE HYDROCHLORIDE) INJECTION, SOLUTION [AVYXA PHARMA, LLC] | Gobarden (Bendamustine Hydrochloride) Injection, Solution | case_changed_and_labeler_dropped |
| TREANDA (BENDAMUSTINE HYDROCHLORIDE) INJECTION, SOLUTION, CONCENTRATE TREANDA (BENDAMUSTINE HYDROCHLORIDE) INJECTION, POWDER, LYOPHILIZED, FOR SOLUTION [CEPHALON, LLC] | Treanda (Bendamustine Hydrochloride) Injection, Solution | cut_short_and_labeler_dropped |
| BENDAMUSTINE HYDROCHLORIDE INJECTION, SOLUTION [APOTEX CORP] | Bendamustine Hydrochloride Injection, Solution | case_changed_and_labeler_dropped |
| BENDAMUSTINE HYDROCHLORIDE INJECTION [AVYXA PHARMA, LLC] | Bendamustine Hydrochloride Injection | case_changed_and_labeler_dropped |
| BENDAMUSTINE (BENDAMUSTINE HCL) INJECTION, POWDER, LYOPHILIZED, FOR SOLUTION BENDAMUSTINE (BENDAMUSTINE HCL) INJECTION, POWDER, LYOPHILIZED, FOR SOLUTION [MEITHEAL PHARMACEUTICALS INC.] | Bendamustine (Bendamustine Hcl) Injection, Powder | cut_short_and_labeler_dropped |
| EVOMELA (MELPHALAN) INJECTION, POWDER, LYOPHILIZED, FOR SOLUTION [ACROTECH BIOPHARMA INC] | Evomela (Melphalan) Injection, Powder | cut_short_and_labeler_dropped |
| IVRA (MELPHALAN HCL) INJECTION, SOLUTION [APOTEX CORP] | Ivra (Melphalan Hcl) Injection, Solution | case_changed_and_labeler_dropped |
| MELPHALAN HYDROCHLORIDE (MELPHALAN HYDROCHLORIDE) KIT [HERITAGE PHARMACEUTICALS INC. D/B/A AVET PHARMACEUTICALS INC.] | Melphalan Hydrochloride (Melphalan Hydrochloride) Kit | case_changed_and_labeler_dropped |
| HEPZATO KIT (MELPHALAN HYDROCHLORIDE INJECTION, POWDER, LYOPHILIZED, FOR SOLUTION) KIT [DELCATH SYSTEMS, INC.] | Hepzato Kit (Melphalan Hydrochloride Injection, Powder | cut_short_and_labeler_dropped, unclosed_bracket_in_stored |
| MELPHALAN (MELPHALAN HYDROCHLORIDE) KIT [FRESENIUS KABI USA, LLC] | Melphalan (Melphalan Hydrochloride) Kit | case_changed_and_labeler_dropped |
| BUSULFEX (BUSULFAN) INJECTION [OTSUKA AMERICA PHARMACEUTICAL, INC.] | Busulfex (Busulfan) Injection | case_changed_and_labeler_dropped |
| BUSULFAN INJECTION, SOLUTION, CONCENTRATE [SAGENT PHARMACEUTICALS] | Busulfan Injection, Solution | cut_short_and_labeler_dropped |
| MYLERAN (BUSULFAN) TABLET, FILM COATED [WAYLIS THERAPEUTICS LLC] | Myleran (Busulfan) Tablet, Film Coated | case_changed_and_labeler_dropped |
| BUSULFAN INJECTION, SOLUTION [EUGIA US LLC] | Busulfan Injection, Solution | case_changed_and_labeler_dropped |
| BUSULFAN INJECTION [ACCORD HEALTHCARE, INC] | Busulfan Injection | case_changed_and_labeler_dropped |