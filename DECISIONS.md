# Decisions

Why the site is the way it is, newest first.

## 2026-11-28: First version

- **Semi-official counts.** Published before certification (Dec 3) with each county's count date shown. Totals are rechecked against each county's own summary on every rebuild.
- **Santa Clara shapes are rebuilt, and labeled as such.** No consolidation list could be found, and the county site refuses scripted requests. Leaving the county off the map, or showing 3,011 base precincts with no results, would be worse than approximate shapes with exact totals. Every place a Santa Clara precinct appears (map tooltip, county section, methodology) says the shape is approximate.
- **Yes share leaves out blank ballots.** Yes ÷ (Yes + No), the way the counties report a measure's result.
- **Colors.** Blue for Yes and orange for No, in 5-point steps from 45% to 70%. Gray means no votes were cast, so open space and industrial precincts don't read as close results. The static PNGs and the interactive map use the same bins.
- **Cities come from Census places, not county city lists**, so all five counties use one definition. Each precinct goes to the city covering most of its land. San Mateo's city totals match the earlier San Mateo-only page, which used the county's own boundaries.
- **URL.** `/rtm-results/`, next to `/rtm-tracker/`.
