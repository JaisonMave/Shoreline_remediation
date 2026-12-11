# v8_3_pm_params: parameters of the X-PM1 / X-PM3 mechanistic marsh simulator

Written and frozen 2026-12-11 BEFORE any simulator output was compared with any observation (the sha256 of `parameters.csv`
and `gauge_rslr_trends.csv` is stored in `results/v8_3_experiments/x_pm1/summary.json` and checked by the code).
No Texas (TXY) data are used. Raw downloads: `data/raw/v8_3_pm_params/` (git-ignored).

## Citations verified (Crossref lookup, authors/year/journal/DOI as published)
| Source | DOI | What was verified |
|---|---|---|
| Morris, Sundareshwar, Nietch, Kjerfve & Cahoon 2002, Ecology 83(10):2869-2877, "Responses of coastal wetlands to rising sea level" | 10.1890/0012-9658(2002)083[2869:ROCWTR]2.0.CO;2 | citation only; the MEM numbers used are from secondary snippets and are labelled unverified |
| Marani, D'Alpaos, Lanzoni & Santalucia 2011, Geophys. Res. Lett. 38, L21401, "Understanding and predicting wave erosion of marsh edges" | 10.1029/2011GL048995 | citation and the coefficient V = R h = 0.0364 P_i (m2/yr per W/m) read from the open PDF (Fig. 3b); Venice lagoon |
| Leonardi, Ganju & Fagherazzi 2016, PNAS 113(1):64-68, "A linear relationship between wave power and erosion determines salt-marsh resilience to violent storms and hurricanes" | 10.1073/pnas.1510095112 | citation; a* = 0.67 is dimensionless (normalised by site means); no dimensional slope is published in the text, so it cannot set alpha |
| Leonardi, Defne, Ganju & Fagherazzi 2016, J. Geophys. Res. Earth Surf. 121:1861-1875 | 10.1002/2016JF003975 | citation only |
| Jankowski, Tornqvist & Fernandes 2017, Nat. Commun. 8:14792 | 10.1038/ncomms14792 | citation; abstract: present-day RSLR at the land surface 12+-8 mm/yr |
| Nyman, DeLaune, Roberts & Patrick 1993, Mar. Ecol. Prog. Ser. 96:269-279; Nyman, Walters, DeLaune & Patrick 2006, ECSS 69:370-380 | 10.3354/meps096269; 10.1016/j.ecss.2006.05.041 | citations only (organic accretion value not extracted) |
| Feagin et al. 2009, PNAS 106:10109-10113 | 10.1073/pnas.0901297106 | citation only |
| Allison & Meselhe 2010, J. Hydrol. 387:346-360; Gosselink, Hatton & Hopkinson 1984, Soil Sci. 137:177-180 | 10.1016/j.jhydrol.2010.04.001; 10.1097/00010694-198403000-00007 | citations only |
| Mudd, Howell & Morris 2009 ECSS 82:377; D'Alpaos et al. 2007 JGR 112; Kirwan et al. 2010 GRL 37; Mariotti & Fagherazzi 2010 JGR 115 | 10.1016/j.ecss.2009.01.028; 10.1029/2006JF000537; 10.1029/2010GL045489; 10.1029/2009JF001326 | context citations, not used for numbers |
| Krone 1962 (UC Berkeley Hydraulic Eng. Lab. report) | none | NOT verifiable (no DOI, not found in Crossref); the Krone-type deposition form is textbook, the settling velocity is an assumption |

## Data
* RSLR: NOAA CO-OPS Sea Level Trends API (`gauge_rslr_trends.csv`), nearest of Grand Isle 8761724, New Canal 8761927, Bay Waveland
  8747437, Sabine Pass 8770570. Eugene Island, Amerada Pass, Calcasieu Pass, Pilots Station and others are NOT in the trends product
  (record too short), so they are not used. Trends include vertical land motion at the gauge, not at the marsh surface.
  Sabine Pass is the Texas-Louisiana border water body; only its tide-gauge trend is used (Mermentau cells).

## What is verified and what is not
Only alpha (Marani 0.0364), the RSLR gauge trends and the Jankowski range are numerically verified. Everything else in
`parameters.csv` carries `verified = no` and is a labelled assumption with a range (the MEM window coefficients come from a
secondary source and were calibrated at a macrotidal site). Results are therefore a test of a mostly-assumed parameter set, not of
literature-fixed parameters.
