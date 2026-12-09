# Targeted search for new treated-vs-untreated shoreline data (V8.1 W81-4)

9 December 2026. Agent search: about 11 web searches (two in extended mode) and 10 page openings, plus the 29 candidates
already screened in V6.2 (`results/v6_2_treatment/acquisition_candidates.csv`), which were not searched again. Nothing was
downloaded and nobody was contacted. Closed tracks (Texas post-2018, EVTHD, Refugio, CWV-1.0) were not touched. Register:
`results/v8_1_treatment_search/candidates.csv`.

## Result

**No new evidence changes any frozen-gate outcome.** M3 = 0 and M4 = 0 stand (`docs/V6_5_TREATMENT_RESPONSE_REPORT.md`).
The search found three new independent programmes. None has a verified dataset, and none was read in full.

| Id | Study | Programme (independence unit) | Endpoint | Comparator | Status |
| --- | --- | --- | --- | --- | --- |
| N1 | Tate et al. 2012, Water Air Soil Pollut, experimental crude spill, Louisiana | LSU (Pardue), experimental spill | Sediment alkanes (hopane-normalised) | Unfertilised oiled control implied, **unverified** | Landing page only; 10 blocks at one site, 180 days |
| N2 | Lin et al. 1999, Environmental Technology, marsh sods | LSU (Mendelssohn), **greenhouse** | Contaminant; *S. alterniflora* biomass | Oiled, no agent | Not a field study; tracked separately |
| N3 (+N4) | Lee et al. 2003 and Lee & Cobanli 2005 (Biodegradation); earlier trial Lee & Levy 1991; summarised in the Zhu, Venosa, Suidan & Lee EPA salt-marsh bioremediation guidelines | Fisheries and Oceans Canada (Lee), experimental medium crude spill, Nova Scotia, 2000 | Vegetation recovery; contaminant decline | No-treatment oiled plots (per summaries, **unverified** in the primary paper) | Abstracts and summaries only. Reported: fertiliser helped at 0.3% oil but not at 3%; **cutting suppressed plant recovery** compared with no treatment |
| N5 | Brazil, cut vs uncut *S. alterniflora* oiled with medium fuel oil | Unknown | Vegetation recovery | Uncut oiled | Secondary summary only; primary citation not found |
| L1 | McCain et al. 1993, Gulf War 1991 marsh remediation | Gulf War 1991 (programme unclear) | Not seen | Not seen | Abstract only |

Leads that yielded nothing new: Mendelssohn/Lin in-situ burning (mesocosm), Nigeria/Ogoniland mangrove planting (no oiled
control seen), Guanabara Bay 2000 (greenhouse/microbiology), Liaohe and Yellow River delta (pot studies only; CNKI not
searched), Texas/Galveston cleaned-vs-uncleaned marsh studies, UK Milford Haven/Fawley trials, and generic data
repositories (Dryad, Zenodo, Figshare, EDI, PANGAEA).

## Effect on the frozen criteria (counting per spill × research programme, V63-5 tightening)

| Cell (salt marsh) | Independent field programmes before | New (unverified) | Best case | M3 needs 5 | M4 needs 3 sites × 3 units × repeat surveys |
| --- | --- | --- | --- | --- | --- |
| Vegetation × manual/mechanical removal | 1 (DWH / Zengel–NOAA) | 0 | 1 | no | no |
| Vegetation × cutting | 1 (DeLaune 1984, via Hoff 1995, AI-extracted) | N3, N5 | 3 | no | no (each programme is one site) |
| Contaminant × fertiliser / bioremediation | 0 field in salt marsh (Venosa 1996, Delaware Bay, is a sand beach); mesocosm/greenhouse only | N1, N3 | 2 field | no | no |
| Edge retreat × any technique | 1 (DWH, Zengel 2022) | 0 | 1 | no | no |

Even if every unverified lead qualifies, **no cell reaches M3 or M4**. M5 (BACI) is not met by any source seen. None
reports pre-treatment surveys on both arms.

## Exact missing-data requirements

For a cell to reach **M3**, five independent programmes (different spill or experiment × research team) are needed,
each giving for one positive ratio endpoint (percentage cover, stem density, biomass, or a contaminant concentration on
one basis):
1. the mean, a dispersion (SD, SE or CI) and n for an **untreated oiled** arm and a treated arm, at the same site and
   on shared dates;
2. initial oiling recorded for both arms;
3. the time since treatment;
4. the habitat, the oil type and the treatment protocol.

For **M4**, three independent sites, each with at least 3 units per arm and repeated surveys, with plot-level data and
a licence that allows analysis.

For **M5**, a pre-treatment survey and a post-treatment survey on both arms, on shared dates.

**Most efficient next steps** (owner or human reviewer; drafts in `docs/V8_1_COLLABORATION_DRAFTS.md`):
1. Obtain the full texts of N3 (Lee et al. 2003; Lee & Cobanli 2005) and N1 (Tate et al. 2012). Check the untreated
   oiled arms and their per-arm statistics.
2. Ask the Nova Scotia programme (Fisheries and Oceans Canada, Bedford Institute of Oceanography) whether plot-level
   data exist.
3. Ask NOAA OR&R and the DWH trustees whether further cleanup-unit monitoring beyond Bay Jimmy exists. More sites in the
   same programme would help M4 only if they are independent sites with their own controls, and would not help M3.
4. Track greenhouse and mesocosm studies in a separate tier. The frozen protocol counts field studies; no change is
   proposed.

Until then, the platform continues to show **no treatment-effect estimate**. Natural recovery remains the reference.
