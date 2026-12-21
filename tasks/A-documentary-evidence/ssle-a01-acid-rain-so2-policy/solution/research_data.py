"""Manually curated archival reconstruction. Sources remain the seven original PDFs.
This is a task-specific reference, not a generation pipeline or source-text extractor.
"""
TIMELINE=[
('1990-11-15','day','legislation','Clean Air Act Amendments enacted; Title IV creates the acid-deposition framework.','caaa1990:1,186-187','Authorization precedes operational emissions-compliance years; an allowance authorizes one ton of SO2 subject to statutory limits.'),
('1993-01','month','administration','EPA issued the allowance-tracking system rule.','gao1994:58','A rule describing a system is distinct from completed operational software.'),
('1993-03','month','market','First EPA allowance auction.','gao1994:22','Auctions can occur before Phase I emissions-compliance obligations begin.'),
('1994-03','month','administration','Allowance-tracking software was completed; the second annual auction also occurred in March.','gao1994:22,58','Public ownership/trade records support the allowance market; do not date all private trading from software completion.'),
('1994-12','month','evidence publication','GAO published its pre-implementation evaluation and modeled cost scenarios.','gao1994:1,39-40','Forecasts for 2002 in 1992 dollars are not observed 1995 savings.'),
('1995-01-01','day','SO2 operation','SO2 Phase I compliance period begins for affected units.','caaa1990:194-195;epa1999:4','The statutory core and additional substitution/compensating participants explain the 1995 population.'),
('1996-01-01','day','NOx operation','NOx Phase I limits begin for relevant Group 1 boilers.','epa1996:2;epa2000:16','NOx begins a year after SO2 and uses emission-rate limits rather than the SO2 allowance market.'),
('1999-12-31','day','phase transition','Phase I ends.','epa1999:4','1999 SO2 and NOx sets overlap; their union is not their unadjusted sum.'),
('2000-01-01','day','phase transition','Phase II begins for both pollutants with expanded coverage.','epa1999:2,4;epa2000:4','Coverage expands to 2,262 operating SO2 units in the 2000 reconciliation; do not compare raw totals as a constant panel.'),
('2001-03-01','day','reconciliation','Allowance-transfer deadline for compliance year 2000.','epa2000:11','The compliance year is 2000 while the allowance-account freeze/reconciliation deadline falls in 2001.'),
('2001-08','month','evidence publication','EPA published the 2000 progress report.','epa2000:1','Publication date is neither the phase start nor the emissions year.')]
METRICS=[]
def m(key,period,pop,value,unit,refs,derivation='Reported directly'):
 METRICS.append(dict(metric=key,period=period,population=pop,value=value,unit=unit,sources=refs,derivation=derivation))
for key,v in [('initial_allocation',5550231),('phase_i_extension',1350068),('substitution',1220044),('early_reduction_credits',314248),('auction',150000),('compensating',109116),('small_diesel',37558),('conservation',12816),('allocation_total',8744081)]:m(key,'1995','SO2 allowance issuance',v,'allowances','epa1995:5')
for key,v in [('emissions_deductions',5298429),('all_deductions',5302509)]:m(key,'1995','445 Phase I units',v,'allowances','epa1995:3,8')
m('other_deductions','1995','445 Phase I units',4080,'allowances','epa1995:3','5,302,509 - 5,298,429')
m('unused_after_all_deductions','1995','1995 issued allowance cohort',3441572,'allowances','epa1995:3,5','8,744,081 - 5,302,509')
m('unused_if_emissions_only','1995','1995 issued allowance cohort',3445652,'allowances','epa1995:3,5','8,744,081 - 5,298,429; not the actual after-all-deductions balance')
for key,v in [('statutory_core_units',263),('core_plants',110),('additional_units',182),('so2_units',445)]:m(key,'1995','Phase I coverage',v,'plants' if key=='core_plants' else 'units','epa1995:4')
for key,v in [('so2_units',431),('nox_units',239),('overlap_units',223),('reported_union',445)]:m(key,'1996','Phase I coverage',v,'units','epa1996:2,4')
m('calculated_union','1996','sets described by EPA',447,'units','epa1996:4','431 + 239 - 223')
m('union_discrepancy','1996','calculated minus reported',2,'units','epa1996:4','447 - 445; unresolved source inconsistency, not an inferred correction')
for key,v in [('so2_units',398),('nox_units',539),('overlap_units',236),('reported_union',701)]:m(key,'1999','Acid Rain Program coverage',v,'units','epa1999:2,5')
m('calculated_union','1999','sets described by EPA',701,'units','epa1999:5','398 + 539 - 236')
for key,v in [('so2_units',2262),('nox_units',1046)]:m(key,'2000','operating/reconciled affected units',v,'units','epa2000:4,9,16')
for key,v in [('new_allocation',9966531),('incoming_bank',11607955),('prior_vintage_conservation',9054),('total_available',21583540)]:m(key,'2000','allowance accounting / 1995–2000 vintages',v,'allowances','epa2000:10')
for key,v in [('emissions_deductions',11201999),('penalty_offsets_next_vintage',54),('all_deductions',11202053),('outgoing_bank',10381541)]:m(key,'2000','annual reconciliation',v,'allowances','epa2000:11')
m('excess_emissions','2000','six units without sufficient allowances',54,'tons SO2','epa2000:11')
m('noncompliant_units','2000','SO2 annual reconciliation',6,'units','epa2000:11')
m('penalty_rate','2000','automatic monetary penalty',2682,'USD per ton','epa2000:11')
m('monetary_penalty','2000','six excess-emissions units',144828,'USD','epa2000:11','54 * 2,682')
m('bridge_residual','2000','available minus emissions minus outgoing bank',0,'allowances','epa2000:10-11','21,583,540 - 11,201,999 - 10,381,541; offsets are 2001 vintage and do not reduce this vintage bank')
for key,v in [('command_control_cost',4.5),('intrautility_cost',2.6),('maximum_interutility_cost',1.4)]:m(key,'2002 forecast','GAO consultant modeled scenarios',v,'billion 1992 USD per year','gao1994:39-40')
m('extra_interutility_saving','2002 forecast','maximum versus internal trading model',1.2,'billion 1992 USD per year','gao1994:39-40','2.6 - 1.4; scenario difference, not realized causal effect')
for key,v in [('phase_i_1980_emissions',10.9),('phase_i_1995_emissions',5.3)]:m(key,'1980 vs 1995','445 participating Phase I units',v,'million tons SO2','epa1995:3,6')
for key,v in [('national_utility_1990_emissions',15.9),('national_utility_1995_emissions',12.1),('national_utility_1998_emissions',13.2)]:m(key,'1990–1998','all electric utilities nationally',v,'million tons SO2','gao2000:9')
for key,v in [('eastern_sulfur_deposition_change',-26),('eastern_nitrogen_deposition_change',-2)]:m(key,'1989–1998','eastern US monitored locations',v,'percent','gao2000:6,12','Preliminary contractor analysis; deposition differs from emitted tons and precipitation acidity')
CLAIMS=[
('C1','contradicted','Enactment on November 15, 1990 authorized the program; SO2 Phase I began January 1, 1995, NOx Phase I January 1, 1996. Phase II began January 1, 2000 for both.','caaa1990:1,194-195;epa1996:2;epa2000:4,16','Phase I began in 1995 for SO2 and 1996 for NOx'),
('C2','contradicted','The 1995 count is utility units, not plants. The 263 statutory core units were at 110 plants; another 182 units entered as substitution/compensating participants, bringing the 1995 reconciled SO2 population to 445.','epa1995:4;epa1999:7','263 utility units, residing at 110 power plants'),
('C3','contradicted','1995 has 445 SO2 units, whereas 1996 has 431 SO2 units and 239 NOx units, with 223 overlapping. The 1996 report states a union of 445, but its components imply 447. Preserve this unresolved two-unit inconsistency rather than declaring the cohorts identical or inventing a repair.','epa1995:4;epa1996:2,4','431 units subject to SO2 requirements'),
('C4','contradicted','1995 all deductions were 5,302,509 allowances, of which 5,298,429 were for emissions and 4,080 were other deductions. Compliance means meeting program obligations; it is not evidence that lakes fully recovered. GAO describes uncertain recovery, nitrogen effects and long soil timescales.','epa1995:3,7;gao2000:17-22','all 445 Phase I affected units'),
('C5','contradicted','New allocations are not the entire usable supply: banked and valid older-vintage allowances can cover emissions. In 2000 total available was 21,583,540. Six units did have 54 tons of excess emissions and monetary penalties, but this is not most units and cannot be inferred merely from emissions exceeding new allocations.','caaa1990:192-193;epa2000:9-11','54 tons of excess emissions'),
('C6','contradicted','The incoming bank was 11,607,955 from earlier years. New allocation 9,966,531 plus that bank plus 9,054 conservation/renewable allowances yields 21,583,540. Emissions deductions leave the 10,381,541 bank. The 54 offset allowances are 2001 vintage, not a second subtraction from the 1995–2000 bank.','epa2000:10-11','These are year 1999 allowances that were allocated in year 2000'),
('C7','contradicted','The 4.5/2.6/1.4 billion cost levels are modeled annual costs for 2002, in 1992 dollars, under command-and-control/internal/maximum interutility scenarios. Their differences are forecast scenario comparisons and do not isolate observed 1995 causal savings.','gao1994:39-40;epa1995:3','Costs are estimated for 2002'),
('C8','contradicted','EPA compares the 445 Phase I participants with their 1980 emissions; GAO follows all national utilities in 1990–1998. GAO notes the 1995–1998 increase primarily came from units outside Phase I. Different populations, periods and quantities reconcile the apparent disagreement; neither alone identifies a causal effect.','epa1995:3,6;gao2000:6,9','power plants that were not covered by Phase I')]
