# X-PM2 / coupled simulator literature parameter table (V8.3, decisions D16 and D17)

`parameters.csv` holds 45 rows (name, value, low, high, units, process, citation, doi_or_url, verified, note, marsh_type_dependent,
oiling_class_dependent). It was built on 2026-12-11 by web search and fetch before any comparison of a simulator with observations
(no simulator exists yet). `verified = yes` means the value or the bibliographic fact was read from retrieved text (article, PDF
text or its supporting information) in that session; `no` means a labelled assumption, a secondary or repository-cited value, or a
source whose text could not be retrieved. DERIVED values (arithmetic on a verified number) say so in `note`.

## Verified sources (text read)
- Alizad et al. 2016, Ecological Modelling 327:29-43, doi 10.1016/j.ecolmodel.2016.01.013: MEM parabola B = aD + bD^2 + c, a = 1000,
  b = -3718, c = 1021 g m-2 (North Inlet SC, Spartina alterniflora), D = (MHW - E)/(MHW - MLW); maximum 1088 g m-2; accretion
  (q + kB)D with q = 0.0018, k = 2.5e-5. Derived: D_opt 0.1345, zero-biomass depths -0.407 (above MHW) and +0.675 (drowning).
- Morris et al. 2002, Ecology 83(10):2869-2877, doi 10.1890/0012-9658(2002)083[2869:ROCWTR]2.0.CO;2 (bibliographic facts only).
- Morris, Sundberg, Hopkinson 2013, Oceanography 26(3):78-84, doi 10.5670/oceanog.2013.48 (read: single curve is a slice through an
  n-dimensional niche; it differs with salinity and permeability).
- Nyman et al. 2006, ECSS 69:370-380, doi 10.1016/j.ecss.2006.05.041 (Table 1 organic accumulation, organic mass per cm).
- Silliman et al. 2012, PNAS 109(28):11234-11239, doi 10.1073/pnas.1204922109 (erosion 1.38 vs 3.0 m/yr; ~95% vs 36% dead
  rhizomes; ~65% oil cover mortality threshold; recovery by clonal regrowth in ~1.5 yr).
- Zengel et al. 2022, Ecological Applications 32(1):e02489, doi 10.1002/eap.2489 (peak reductions, recovery timescales).
- Mahmoudi et al. 2013, Environ Sci Technol 47(23):13303-13312, doi 10.1021/es4036072 (Table S2 PAH mg/kg at 5, 11, 18 months).
- Turner et al. 2019, Environmental Pollution 252:1367-1376, doi 10.1016/j.envpol.2019.05.134 (abstract-level: marsh sediment oil
  1000x to 10x May-2010 values over 8 years).
- Lin & Mendelssohn 1996, Marine Pollution Bulletin 32(2):202-209 (abstract-level by search; DOI not retrieved).
- Zengel et al. 2015, PLoS ONE 10(7):e0132324, doi 10.1371/journal.pone.0132324 (context; no rate extracted).

## Not found or not verified (labelled assumptions with ranges)
- Louisiana/Gulf MEM parameterisation by marsh type (Dmin, Dmax, Dopt or a, b, c): not found. Only the North Inlet SC values above.
- Salinity class limits (0.5, 5, 18 ppt) and salinity-stress S50/exponent by marsh type: publisher and agency pages returned 403;
  no numeric salinity-response curve was retrieved.
- PAH-concentration dose-response of marsh plants (C50): none found; only the Silliman 65% oil-cover threshold and the Lin &
  Mendelssohn crude-oil volume dose (8 L m-2) are verified, and neither converts to mg/kg without an assumption.
- Sediment mixing depth for burial dilution: none found; 2 cm is the repository's DIVER/penetration convention (assumption).
- Jankowski et al. 2017 accretion median 9.5 mm/yr is repository-cited (f5_process_v3.py), not re-verified here.
- The 53-day Barataria PAH half-life appears only in a secondary table that could not be fetched; it is not used.

## Caveats
- PAH loss: the Mahmoudi rates (2.8-4.6 yr-1) combine biodegradation with flushing/export in surface sediment at two sites over 18
  months; the Turner-derived 0.66 yr-1 is the long-term decline of total aromatics. They bracket the plausible range; neither is
  a calibrated biodegradation constant for persistent oil.
- Regrowth rates are derived from reported recovery timescales under an assumed logistic shape; the sources report no rate.
- The frozen DIVER decline (results/pah_decline) is validation data and is deliberately not used as a parameter source.
