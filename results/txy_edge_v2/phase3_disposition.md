# TXY-2.0 post-freeze gate disposition

**Date:** 2026-12-07  
**Status:** STOPPED BEFORE OUTCOME ACCESS; no TXY score.

After TXY-2.0 was frozen, a metadata-only Planetary Computer STAC query searched the `naip` collection over the fixed cohort/mosaic footprint for calendar year 2015. It returned zero items. A date-bounded 2012 metadata check returned 54 items, consistent with the pre-freeze inventory. No 2015 image asset was opened or downloaded, and no TXY outcome value or metric was accessed or calculated.

TXY-2.0 requires a verified 2015 NAIP endpoint and explicitly stops if that vintage cannot be verified. No alternate endpoint, year, or source was selected after this gate failed. The 279-cell prefeature cohort remains archived as a pre-outcome candidate only; it is not a scored cohort. This disposition does not amend the frozen protocol or the V1 record.
