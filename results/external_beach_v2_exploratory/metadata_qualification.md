# Track C — 2015 EVOS survey inventory qualification

**Scope:** metadata and CSV headers only; 2026-12-07. **Candidate is non-blinded** because result-bearing material was exposed during Phase 1, as disclosed in `results\external_beach_mangrove_v1\phase1_qualification.md`. This note does not undo that exposure, reopen the V1 decision, admit this cohort for analysis, or authorize outcome access.

## Inventory inspected

Under `data\external\evos_lingering_oil\2015_survey\`:

- `2015_LingeringOil_ChainOfCustody_samples.csv`
- `2015_LingeringOil_Gravimetric_Data_final.csv`
- `2015_LingeringOil_OilComposition-MDLfiltered.csv`
- `2015_LingeringOil_Site-Info.csv`
- `2015_LingeringOil_Survey_Data_final.csv`
- `Analysis_of_Petroleum_Hydrocarbons_SOP_May_2016.pdf`
- `Lingering_oil_survey_SOP_January_2017.pdf`
- `metadata_ISO19115_rw1k1h.xml`

Reviewed safe local provenance/Phase 1 notes and read only the first line (header) of each listed CSV. Neither SOP nor the ISO XML was opened; the Phase 1 disclosure flags result-bearing material in the ISO metadata abstract. No CSV data rows, outcome values, or statistics were accessed during this check.

Header lines:

```text
2015_LingeringOil_ChainOfCustody_samples.csv
SIN,depth,Project,FundingSource,projectCode,invest,CollectMethod,matrix,SubMatrix,species,DateCollected,year,location,sampler,agency,LAT,LONG,SUBID,DATEVER,SampleType,QCERROR,comment

2015_LingeringOil_Gravimetric_Data_final.csv
SIN,Bay,location,LAT,LONG,Pit#,site,Pit_mass,Samp_mass,Flask_mass,gross_mass,Oil_mass,oil/(o+sed),oil/sed,Pit_Oil,type,TPAH

2015_LingeringOil_OilComposition-MDLfiltered.csv
SIN,Project,invest,sampler,DateCollected,Year,location,LAT,LONG,matrix,SIN,type,Rep,LAB,QCbatch,strMAT,LabSam,Vol,Proportion,DryWt,WetWt,AnalysisType,Catno,N0,N1,N2,N3,N4,BPH,ACN,ACE,F0,F1,F2,F3,F4,D0,D1,D2,D3,D4,P0,P1,P2,P3,P4,ANT,FLU,PYR,FP1,FP2,FP3,FP4,BAA,C0,C1,C2,C3,C4,BBF,BKF,BEP,BAP,PER ,ICP,DBA,BZP,TPAH,tCHRYS,TPAH/CHRYS

2015_LingeringOil_Site-Info.csv
Priority,Location Name,Shore Segment,2015 Latitude,2015 Longitude,Initial Oiling,Oil Surveys        Excavation History,Most Recent Oil Class,Shore type prone to persistent oil,2015 Length  (m),2015 Estimated area (m2),2015 Total # of pits sampled,2015 # of pits LOR,2015 # of pits MOR,2015 # of pits HOR

2015_LingeringOil_Survey_Data_final.csv
Site,Date,Column,Column Length (m),MVD #,MVDdist Within Block (m),Random Pit #,Horizontal dist (m),Vertical dist (m),Type,MVDdist CumulativeTop-BottomGrid (m),Notes
```

## Outcome feasibility from metadata

- **Pit subsurface vs surface occurrence — not qualified.** Potentially relevant fields exist (`depth`, `matrix`, `SubMatrix`, `SampleType`, `Pit#`, `Pit_Oil`, `Column`, `Vertical dist (m)`, `Type`), and `SIN` appears in the sample, gravimetric, and composition headers. Headers alone do not define surface/subsurface classes, oil-presence criteria, detection/absence semantics, or a verified join from samples/pits to survey columns.
- **Gravimetric oil / total-PAH distribution by shore type — schema lead only.** Gravimetric headers include `Oil_mass`, `oil/(o+sed)`, `oil/sed`, and `TPAH`; site information includes `Shore type prone to persistent oil`. The headers do not specify mass or TPAH units, reporting basis, qualifiers/detection limits, field coding, or a verified site/pit join. Geometry headers explicitly show metre and square-metre units; those do not establish units for chemistry fields.
- **By armoring — unsupported by this inventory schema.** No explicit armoring field appears in the inspected headers; the shore-type field is not evidence of an armoring classification.
- **Qualitative check against platform-retention warnings — unsupported.** No explicit platform-retention warning, warning category, or operational definition is exposed by the inspected headers or safe local metadata notes.

## Missing prerequisites and stop

`SOURCE.md` and `PHASE1_metadata.md` identify the 2015 source as DataONE DOI `10.24431/rw1k1h`; the local provenance record says no licence is stated. No 2015-specific field dictionary/code list is present in the inspected directory inventory. Before any separately authorized outcome work, resolve reuse rights; obtain safe field definitions, units/basis and qualifier/detection-limit semantics; establish surface/subsurface and oil-occurrence definitions; validate sample–pit–site joins; and identify an armoring field and a source defining the platform-retention warning check. The inventory is therefore **not yet sufficient to admit the planned comparisons**.

The separate draft synthesis inventory contains `data\external\evos_lingering_oil\synthesis_2015_2025\EVOS_2026_Lingering_Oil_Status.csv`; **it was not opened or read**. Its presence does not qualify or substitute for the 2015 survey. Stop here: no protocol was drafted/frozen, no new outcome values or statistics were accessed/generated, and no model status or V1 file/result was changed.
