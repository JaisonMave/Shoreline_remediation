# X-PM4 local parameter table (V8.3, decision D18)

`parameters.csv` has 83 rows (columns: name, value, low, high, units, process, marsh_type_or_class, variable_definition, citation,
doi_or_url, page_table_figure, verified, note). Built 2026-12-11 from literature and agency documents only. No benchmark outcome data
or result file was opened and no value was chosen by looking at any simulator score. `verified = yes` means the number (or
bibliographic fact) was read in retrieved text, table or abstract in this session; `no` means a labelled assumption or an
unreadable source. DERIVED rows (arithmetic on verified numbers) say so in `note`. The three older tables
(`v8_3_pm_params/`, `v8_3_pm2_params/`) were not edited.

Retrieval route: full texts via direct PDF download (CPRA reports, Valentine 2021, Sapkota & White 2019, Everett 2019, Stagg 2016,
Tobias & Nyman 2017, Silliman 2016, Michel 2013, Wang 1993, Jankowski 2017, Zengel 2015, NOAA 2000), Europe PMC full-text XML
(Zengel 2022), PubMed abstracts via NCBI E-utilities (Atlas 2015, Turner 2014, Natter 2012, Mahmoudi 2013, Kirman 2016) and the
USGS record abstract (Couvillion & Beck 2013). Blocked or paywalled (not read): Atlas 2015 full text, Snedden 2015 full text,
Couvillion & Beck 2013 full text, Evans et al. 2017, Trosclair 2013 thesis, Wilson & Allison 2008, Marani 2011 (earlier session).

## Verified Louisiana numbers, by process

1. Vegetation vs inundation
   - CPRA ICM report (June 2020, App. A s.5, Eq. A1-A3, p. 100): depth limit DL(S) = mu + Z sigma, mu = 0.0058 - 0.00207 S,
     sigma = 0.0809 + 0.0892 exp(-0.19 S) (m; S = annual mean salinity ppt; depth = annual mean water level minus marsh surface,
     positive flooded; CRMS 2010-2017, n = 1944). Z = 1.96 (97.5th quantile) or 2.576 (99.5th, recommended in the appendix).
     Derived DL: S 0.25 -> 0.34/0.44 m; 2.75 -> 0.26/0.35; 8.5 -> 0.18/0.24; 16 -> 0.14/0.19 (97.5th/99.5th).
   - 2017 Master Plan collapse depths (annual mean depth, two consecutive years): intermediate 0.36, brackish 0.26, saline 0.24 m
     (report Table 2, p. 19), derived from Couvillion & Beck 2013 (30.7-35.8, 20.0-25.6, 16.9-23.5 cm below MWL; abstract).
   - Stagg 2016 aboveground NAPP (Table 4, g m-2 yr-1): fresh 1047, intermediate 1056, brackish 1487, saline 1034;
     flooding PC3 effect not significant (p = 0.53). Salinity classes in the same table: 0-0.5, 0.5-5, 5-12, 12-20 ppt.
   - Tobias & Nyman 2017 (S. patens marsh organ): AGB (g/pot) = 25.54 + 0.59 x elevation (cm relative to the local marsh surface).
   - The frozen North Inlet MEM (Alizad 2016) remains the only verified numeric parabola. NO Louisiana MEM (a, b, c or Dmin/Dmax/Dopt)
     by marsh type was found. Snedden 2015 (exponential decline, S. patens more sensitive) is qualitative (abstract only).
2. Edge erosion
   - CPRA 2017 coast-wide regressions, R (m/yr) = a + b P, P = annual mean un-gated Young-Verhagen wave power (W/m) (Appendix 1, p. 42):
     saline 2.32 + 0.05 P (R2 0.09, n 579); brackish 2.37 + 0.02 P (0.02, 344); intermediate 1.49 + 0.05 P (0.23, 76);
     fresh 2.19 + 0.02 P (0.02, 64). By bulk density (Table 6, p. 33): 2.03/0.05, 2.49/0.03, 2.18/0.05.
   - Valentine et al. 2021 calibrated erodibility alpha0 (m/yr per W/m): saline 0.364 (Barataria), 0.539 (Terrebonne); brackish
     1.01, 1.23; asymmetry 60-80% (Table 2); P = (1/16) rho g Hs^2 cg at constant 0.8 m depth, un-gated.
   - Everett et al. 2019 (Terrebonne Bay): tide-gated effective wave power, P = rho g Hs^2 Cg / 8 counted only when the water level is
     within MLW - 1.0 Hs ... MHW + 1.0 Hs; R* = 0.64 P* + 0.36; means 36.7 W/m and 4.4 m/yr, giving the derived R = 1.58 + 0.0767 P.
   - Sapkota & White 2019 (Barataria): measured retreat 0.49-3.25 m/yr, mean 1.42; protected 0.91, unprotected 1.70 m/yr; eroding
     profile depth h = 1.07 m (protected) and 1.5 m (unprotected); depth at the edge 0.36 m (0.22-0.60).
   - No numeric Louisiana scarp height was retrieved (Valentine 2021 reports scarped edges only graphically).
3. PAH biodegradation: NO hopane-normalised rate could be verified (Atlas 2015 full text blocked). Turner 2014 shows an
   un-normalised total-PAH pool that did not change over 2.5 yr (alkanes -0.42 %/day); Arekhi 2021 supports hopane as a
   conservative marker in surface residues (Alabama beaches). `pah_k_biodeg_hopane_normalised` (1.0, 0.3-3.0 yr-1) is a labelled
   assumption.
4. Oil to vegetation: Heavy SCAT = 95-100% surface oil cover (Zengel 2015); heavy-edge peak reductions: total cover 0.88,
   biomass 0.69, Juncus 1.00 (Zengel 2022); stem-oiling threshold 90-100% (Silliman 2016; Louisiana erosion 4.0 vs 1.4-2.1 m/yr;
   belowground biomass -30%). Moderate, Light, Very Light and Trace reductions are assumptions (0.30, 0.10, 0.03, 0.0 with ranges).
5. Mineral accretion: SSC in Bayou Chitique 10-65 mg/L; flood-tide inorganic SSC over the marsh 5.6-42.4 mg/L, mean 17.2 (Wang 1993,
   Terrebonne Bay, one site, May 1991); CRMS dry bulk density by habitat 0.186/0.209/0.247/0.336 g cm-3 (fresh to saline),
   self-packing densities k1 0.076, k2 2.106 g cm-3 (ICM report pp. 45-47); Jankowski 2017 medians (mm/yr): VA 9.5, SEC 4.1, shallow
   subsidence 6.0, RSLR 10.7 (n = 274; Delta 11.3/5.8/6.0/12.0). Settling velocity remains an assumption.
6. Tide gating: Everett 2019 gate (above); datum identities (NOAA 2000, p. 39). No published empirical MHW-range relationship was needed
   because CO-OPS publishes MHW, MLW and Mn directly per station.

## Caveats the user of this table must respect

- Wave-power definitions differ and each coefficient is valid only with its own: CPRA (annual un-gated, Young-Verhagen, regression),
  Valentine (1/16 rho g Hs^2 cg, 0.8 m depth, un-gated, calibrated to an overlap metric in a probabilistic-cell scheme), Everett
  (1/8 rho g Hs^2 Cg, tide-gated), Marani (frozen row; its exact P definition was not re-read here). The decision D18 plan to use
  tide-gated P with the Marani alpha has no Louisiana-calibrated alpha for the gated definition except the derived Everett slope
  (Terrebonne only, with a 1.58 m/yr intercept). The Valentine alpha0 is 5-25 times the CPRA slopes: they are not interchangeable.
- The ICM depth limit is an upper envelope of where vegetation was observed (survivorship bias acknowledged in the report) and is not a
  growth curve. It supports a drowning boundary, not a biomass optimum. At landscape scale CRMS shows no inundation effect on
  aboveground production (Stagg 2016) while mesocosm studies do; a shared MEM for erosion and vegetation therefore has no verified
  Louisiana coefficients and must be built from the frozen North Inlet parabola (non-Louisiana) or from the assumption rows.
- Sign and datum: the ICM depth is mean water level minus marsh elevation; Couvillion & Beck use MWL; the MEM D is referenced to MHW and
  tidal range. Convert with CO-OPS datums (MHW - MWL is about Mn/2 for a diurnal tide).
- Salinity class limits differ: Stagg 2016 table caption 0-0.5/0.5-5/5-12/12-20 ppt versus the frozen assumption 0.5/5/18 ppt.
- Zengel 2022 reports only "all oiled" and "heavily oiled" categories; class-specific reductions for Moderate/Light/Very Light/Trace
  are not in the retrieved text (Appendix S1/S2 not read).
- Single-site observations (SSC, heavy-oiling plot) are not regional distributions.
- Values are not validated model parameters; the table is an input record, not evidence of model skill.

## Freeze

`parameters.csv` sha256 (computed after the last edit; any change to the file invalidates it):
`ff883cb465a2eb96da0f415ee9a65070ef0a67460bf9c58dcb27ff93d36a44cc`
