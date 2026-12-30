"""Audit public counts, rendered records, metadata and application navigation."""
import json,re
from html.parser import HTMLParser
from evidence_catalogue_model import *

class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.records = []
        self.ids = []
        self.template_depth = 0
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        # Template contents are outside the document until the feed replaces its cards.
        if self.template_depth == 0:
            attributes = dict(attrs)
            if attributes.get('id'):
                self.ids.append(attributes['id'])
            if tag == 'article' and attributes.get('class') == 'publication':
                self.records.append(attributes)
        if tag == 'template':
            self.template_depth += 1

    def handle_endtag(self, tag):
        if tag == 'template':
            self.template_depth -= 1

audit()
collection_stats=collection_totals()
counter=publication_counter()
library_entries=f'{counter["displayedTotal"]:,}'
assert counter['displayedTotal']==1077
assert counter['displayedTotal']-counter['entryBaseline']==len(RECORDS)-counter['uniqueAtBaseline']==3
link_audit=json.loads((BASE/'catalogues/data/source-link-audit.json').read_text())
assert set(link_audit['records'])=={r['id'] for r in RECORDS},'Source audit coverage mismatch'
assert link_audit['publicRecords']==len(RECORDS),'Source audit total mismatch'
for r in RECORDS:
    checked=link_audit['records'][r['id']]
    assert {c['url'] for c in checked['checks']}==set(r['urls']),r['id']+' source audit is stale'
    assert set(checked['publicLinks'])=={c['url'] for c in checked['checks'] if c['state'].startswith('matched')},r['id']+' source was not verified'
for kind,rows in VIEWS.items():
    source=(BASE/PATHS[kind]/'index.html' if PATHS[kind].endswith('/') else BASE/PATHS[kind]).read_text();page=Page(source);st=STATS[kind]
    assert {a['id'] for a in page.records}=={r['id'] for r in rows},kind+' record mismatch'
    assert len(page.records)==st['records'],kind+' total mismatch'
    assert len(page.ids)==len(set(page.ids)),kind+' duplicate HTML IDs'
    for metric in ['records','groups','institutions','journals']:
        if kind=='all' and metric=='records':
            assert f'data-metric="publicationCounter" data-publication-counter>{library_entries}</strong>' in source, 'Combined catalogue Library Entries count mismatch'
        else:
            assert f'data-metric="{metric}">{st[metric]}</strong>' in source,kind+' metric mismatch '+metric
    assert 'incomplete imported fragments' not in source and 'data-status="fragment"' not in source,kind+' internal import text exposed'
    canonical=re.findall(r'<link rel="canonical" href="([^"]+)"',source)
    assert canonical==['https://bhoctherapeutics.com/evidence/library/'+PATHS[kind]],kind+' canonical mismatch'
    schemas=[json.loads(s) for s in re.findall(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>',source)]
    listing=schemas[0]['@graph'][0]['mainEntity']
    assert listing['numberOfItems']==len(page.records)==len(listing['itemListElement']),kind+' schema count mismatch'
    group='species' if st['groupField']=='speciesGroups' else st['groupField']
    computed={k:len({v.casefold() for a in page.records for v in a.get('data-'+f,'').split('|') if v}) for k,f in [('groups',group),('institutions','institution'),('journals','journal')]}
    assert all(computed[k]==st[k] for k in computed),kind+' rendered facet counts mismatch'
    assert not re.search(r'href="https?://(?:10\.|doi:|bateman)',source,re.I),kind+' malformed source link'
    assert ('aria-label="Search by application"' in source)==(kind in ['product','veterinary','human','transplant','all']),kind+' application navigation mismatch'
    assert 'href="/evidence/library/catalogues/"' in source,kind+' combined-search entry missing'
    for block in re.findall(r'<div class="source-links">([\s\S]*?)</div>',source):
        assert '?term=' not in block and 'Publication link' not in block,'Misleading source action'
    print(kind+': '+str(st['records'])+' records; statistics, facets, source links and structured data agree')

legacy_search=(BASE/'veterinary/publication-catalogue.html').read_text()
search_url='https://bhoctherapeutics.com/evidence/library/'+PATHS['veterinary']
assert re.findall(r'<link rel="canonical" href="([^"]+)"',legacy_search)==[search_url]
assert re.findall(r'<meta property="og:url" content="([^"]+)"',legacy_search)==[search_url]
legacy_schema=json.loads(re.search(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>',legacy_search)[1])['@graph']
assert legacy_schema[0]['url']==search_url and legacy_schema[0]['@id']==search_url+'#page'
assert legacy_schema[1]['itemListElement'][-1]['item']==search_url
assert {a['id'] for a in Page(legacy_search).records}=={r['id'] for r in VIEWS['veterinary']},'Legacy search preserves its publication anchors'

platform=json.loads((BASE/'platform-overview.json').read_text())
assert platform['uniquePublications']==len({r['id'] for k in ['product','oxygen','related'] for r in VIEWS[k]})
assert platform['hubs']=={k:STATS[k]['records'] for k in APP_LABELS}
for p in [BASE/'index.html',BASE/'science/index.html',ROOT/'evidence/index.html']:
    s=p.read_text();assert '48 incomplete imported fragments' not in s
    assert s.count('id="scientific-catalogues"')==1
assert len(VIEWS['human'])==212
oncology=[r for r in VIEWS['human'] if 'Oncology & Tumor Oxygenation' in r['direction']]
assert len(oncology)==2, 'Requested oncology filter must show two records'
assert any(r['pmid']=='19816963' and 'Mechanistic / in silico research context' in r['evidenceGroups'] for r in oncology), 'Bioreactor model must remain labelled as mechanistic context'
assert sum(any(p['source']=='Human Use' for p in r['provenance']) for r in VIEWS['human'])==180
assert sum('Historical oxygen-carrier research' in r['collection'] for r in VIEWS['transplant'])==55
assert sum('Related transplantation studies' in r['collection'] for r in VIEWS['transplant'])==10
science=(BASE/'science/index.html').read_text();embedded=Page(science)
assert {a['id'] for a in embedded.records}=={r['id'] for r in VIEWS['related']},'Science / Related collection mismatch'
assert len(embedded.records)==len(VIEWS['related']) and len(embedded.ids)==len(set(embedded.ids))
assert science.index('class="nobel-feature"')<science.index('class="paper-card"')<science.index('id="scientific-catalogues"')
home=(BASE/'index.html').read_text()
combined=(BASE/'catalogues/index.html').read_text()
assert {a['id'] for a in Page(combined).records}=={r['id'] for r in RECORDS},'Combined search must contain every public record exactly once'
assert STATS['all']==TOTAL and len(VIEWS['all'])==len(RECORDS)
assert 'id="combined-applications" hidden' in combined,'Application shortcuts must start hidden in the combined search'
for kind in ['product','oxygen','related']:
    assert f'data-catalogue-filter="{kind}"' in combined,'Combined catalogue switch missing'
assert home.count('id="all-publications-entry"')==1
assert re.search(r'id="all-publications-entry"[^>]*>\s*<a href="/evidence/library/catalogues/#q">Search all publications\b',home), 'Library search entry missing'
reconciliation=count_reconciliation()
assert json.loads((BASE/'catalogues/data/count-reconciliation.json').read_text())==reconciliation
assert reconciliation['originalSourceRows']==475 and reconciliation['originalDistinctRecords']==334
assert reconciliation['netAddedRecords']==370
home_metrics=re.search(r'<section aria-label="Evidence Library statistics">([\s\S]*?)</section>',home)[1]
assert [int(v.replace(',','')) for v in re.findall(r'<strong\b[^>]*>([\d,]+)</strong>',home_metrics)]==[counter['displayedTotal'],TOTAL['groups'],TOTAL['institutions'],TOTAL['journals']], 'Homepage statistics are stale'
for merged in DATA['mergedRecords']:
    old=merged['record'];target=next(r for r in RECORDS if r['id']==merged['retainedId'])
    assert old['id'] not in {r['id'] for r in RECORDS}
    assert old['id'] in target['aliases']
    assert all(p in target['provenance'] for p in old['provenance']), 'Merged source provenance lost'
    original_page=(BASE/PATHS[old['catalogue']]).read_text()
    assert 'id="'+old['id']+'"' in original_page, 'Old publication anchor lost'
    if target['catalogue']!=old['catalogue']:
        assert PATHS[target['catalogue']]+'#'+target['id'] in original_page,'Cross-catalogue alias lost'
assert home.index('class="regulatory-strip"')<home.index('id="evidence-hubs"')<home.index('id="scientific-catalogues"')
assert json.loads((ROOT/'site-release.json').read_text())==json.loads((BASE/'version.json').read_text()),'Release counter mismatch'
print('PASS: Science and Related expose the same collection; application hubs stay together; release counters agree.')
print('PASS: all 475 legacy source rows map to 334 distinct records; 370 net additions; all original source occurrences retained.')
print('PASS: one public catalogue source; no duplicate IDs, DOI or PMID; all 243 Oxygen Master source rows retained in the source archive.')

coverage=json.loads((BASE/'catalogues/data/source-coverage.json').read_text())
assert coverage['publicRecords']==len(RECORDS) and coverage['missingSourceRows']==0
assert coverage['sourceOccurrences']==sum(len(r['provenance']) for r in ALL_RECORDS)
assert coverage['retainedRecordsIncludingFragments']==len(ALL_RECORDS)
assert coverage['catalogues']=={k:len(VIEWS[k]) for k in ['product','oxygen','related']}

assert collection_stats['entries']==1080
assert platform['collectionTotals']==collection_stats
assert platform['publicationCounter']==counter
assert platform['publicationCounter']['historicalTotal']==publication_counter()['historicalTotal']
assert collection_stats['collections']=={'transplant':65,'human':212,'veterinary':306,'oxygen':248,'related':249}
assert collection_stats['distinctRecordsInFiveCollections']==695
assert len(collection_stats['additionalProductRecordIds'])==9
assert collection_stats['distinctRecordsInFullLibrary']==len(RECORDS)
for source in [home,combined]:
    assert f'data-publication-counter>{library_entries}</strong><span>Library Entries</span>' in source, 'Published Library Entries counter mismatch'
    assert '<span>Searchable publications</span>' not in source, 'Duplicate publication metric is visible'
    assert 'Distinct publications' not in source
    for kind in COLLECTIONS:
        assert 'data-collection-link="'+kind+'"' in source
assert "{name: 'Evidence', href: '/evidence/library/catalogues/', path: '/evidence/'}" in (ROOT/'unified-shell.js').read_text()
assert publication_counter()['baseline']==962 and publication_counter()['newPublications']==61
oxy_release=read('catalogues/data/oxyglobin-literature-review-20261030.json')
oxy_ids={r['id'] for r in oxy_release['records']}
assert len(oxy_ids)==23 and oxy_release['newByCatalogue']=={'product':12,'related':11}
malaria_release=read('catalogues/data/malaria-babesiosis-literature-20261107.json')
malaria_ids={r['id'] for r in malaria_release['records']}
assert len(malaria_ids)==malaria_release['newPublications']==4
precision_ids=['pub-pmid-22238040', 'pub-pmid-23263574', 'pub-pmid-31613432', 'pub-pmid-33175276', 'pub-pmid-36278971', 'pub-pmid-38501205', 'pub-pmid-38619625', 'pub-pmid-38668955', 'pub-pmid-39875948', 'pub-pmid-40501321', 'pub-pmid-41661051', 'pub-pmid-41893026']
precision_ids=set(precision_ids)
assert precision_ids <= {r['id'] for r in VIEWS['human']}
assert len(precision_ids)==12 and precision_ids <= {r['id'] for r in VIEWS['related']}
assert all(r['pmid'] and r['doi'] and len(link_audit['records'][r['id']]['publicLinks'])==2 for r in RECORDS if r['id'] in precision_ids)
assert set(publication_counter()['newRecordIds'])=={'pub-pmid-12683610','pub-pmid-1111380','pub-pmid-3740627','pub-pmid-19430240','pub-pmid-24612155','pub-muir-oc99-2014','pub-pmid-19816963','pub-pmid-33872358','pub-pmid-39407836','pub-pmid-42376265'}|oxy_ids|{'pub-doi-10-1136-inpract-27-8-399'}|set(['pub-feline-maldonado-moreno-2023-pima', 'pub-feline-barfield-adamantos-2011-transfusions', 'pub-feline-rebel-2002-cerebral-ischaemia', 'pub-feline-rebel-2003-cerebrovascular-response', 'pub-feline-taylor-2021-isfm-guidelines', 'pub-feline-crystal-1999-no-matching-donor', 'pub-feline-nolte-1999-acetaminophen'])|malaria_ids|{'pub-pmid-28800876'}|precision_ids|{'pub-yq23-han-2026','pub-circulation-1987-iv50','pub-pmid-2624806'}
assert oxy_ids <= {r['id'] for r in RECORDS}
assert len(ALL_RECORDS)==752 and len(RECORDS)==704
assert all(r['provenance'][0]['source']=='Approved scientific additions' for r in RECORDS if r['id'] in oxy_ids)
assert all(not r['evidence'].startswith('Human clinical') for r in VIEWS['human'] if r['id'] in oxy_ids)
oxy_page=(BASE/'veterinary/Vet-03-publication-BHOC-Oxyglobin.html').read_text()
assert 'id="literature-update-20261030"' in oxy_page
update_log=(ROOT/'news/knowledge-updates/index.html').read_text()
assert 'id="oxyglobin-literature-20261030-details"' in update_log
assert all('#'+id+'"' in update_log for id in oxy_ids)
assert '/news/knowledge-updates/#oxyglobin-literature-20261030-details' in oxy_page
assert '<strong>208</strong><span>Publication records</span>' in oxy_page
assert len([r for r in RECORDS if r['doi']=='10.1111/j.1939-1676.2003.tb02423.x'])==1
assert any(r['pmid']=='12683610' for r in VIEWS['veterinary']) and any(r['pmid']=='12683610' for r in VIEWS['oxygen'])
print(f'PASS: {library_entries} library entries and {len(RECORDS)} distinct publications. All previous record identities retained.')

selection=read('catalogues/data/oxygen-transport-review-20261014.json')
assert selection['requestedPublications']==30 and selection['newPublications']==27 and selection['alreadyPublished']==3
assert selection['newByCatalogue']=={'oxygen':22,'related':5}
for selected in selection['records']:
    matched=[r for r in RECORDS if r['pmid']==selected['pmid']]
    assert len(matched)==1 and matched[0]['id']==selected['recordId'], 'Requested publication missing or duplicated'
    assert matched[0]['doi'].casefold()==selected['doi'].casefold()
    assert matched[0]['topics']==selected['topics']
assert len(selection['researchDirections'])==6
assert all('data-topic=' in (BASE/PATHS[k]/'index.html' if PATHS[k].endswith('/') else BASE/PATHS[k]).read_text() for k in ['all','oxygen','related','veterinary'])
print('PASS: all 30 requested publications are indexed once; 27 additions, 3 existing; six research directions are searchable.')

# User-approved Fujii diabetic-foot study: one record, shared human/related views.
fujii=[r for r in RECORDS if r["pmid"]=="33872358" or r["doi"]=="10.7547/18-185"]
assert len(fujii)==1 and fujii[0]["catalogue"]=="related"
assert fujii[0] in VIEWS["human"] and fujii[0] in VIEWS["related"]
assert fujii[0] not in VIEWS["product"] and fujii[0] not in VIEWS["oxygen"]
assert "Retrospective" in fujii[0]["catalogueSummary"] and "not direct BHOC/HBOC evidence" in fujii[0]["sourceReview"]
assert "transcutaneous tissue oxygen pressure was not used" in fujii[0]["sourceReview"]

# The user requested this paper only as general clinical context.
liver_context=next(r for r in RECORDS if r['pmid']=='39407836')
assert liver_context['catalogue']=='related' and liver_context['products']==[]
assert all(liver_context['id'] not in {r['id'] for r in VIEWS[k]} for k in ['product','oxygen','human','transplant','veterinary'])
assert 'No BHOC, HBOC-201 or other oxygen therapeutic was tested.' in liver_context['sourceReview']

# User-approved Adamantos clinical-practice review; retain the evidence boundary.
adamantos = [r for r in RECORDS if r['doi'] == '10.1136/inpract.27.8.399']
assert len(adamantos) == 1 and adamantos[0]['id'] == 'pub-doi-10-1136-inpract-27-8-399'
assert adamantos[0]['catalogue'] == 'product' and adamantos[0]['directions'] == ['Veterinary']
assert adamantos[0]['evidence'] == 'Clinical practice review'
assert 'full text not reviewed' in adamantos[0]['catalogueSummary'].lower()

# User-approved feline release: each requested source once, without species leakage.
feline_release=read('catalogues/data/feline-literature-review-20261103.json')
assert len(feline_release['records'])==7
feline_rows=[r for r in VIEWS['veterinary'] if 'Feline (Cat)' in r['speciesGroups']]
assert len(feline_rows)==feline_release['after']['feline']
assert all(any(r['id']==item['recordId'] for r in feline_rows) for item in feline_release['records'])
assert all('ferrets' not in r['title'].lower() for r in feline_rows)
assert any(r['pmid']=='26116621' and r['year']=='2016' for r in feline_rows)
assert any(r['pmid']=='14664199' for r in feline_rows)
for item in feline_release['records']:
    record=next(r for r in RECORDS if r['id']==item['recordId'])
    if item['archive']:
        assert record['recordType']=='Archival bibliographic citation'
        assert record['verification']=='Bibliographic verification required'
        assert record['urls']==[] and 'original' in record['sourceReview'].lower()
print('PASS: feline tags, requested records, archival qualifications and counters agree.')

# The malaria papers concern another formulation; veterinary companion documents
# remain distinct publications without being presented as independent trials.
malaria_rows=[r for r in RECORDS if r['id'] in malaria_ids]
assert len(malaria_rows)==4
assert malaria_release['displayedCounter']==1007
assert malaria_release['publicRecords']==688
for r in malaria_rows:
    if r['pmid'] in ['10072160','11132394']:
        assert r['catalogue']=='related' and r['products']==[]
        assert r['directions']==['Human Use'] and 'Human' not in r['speciesGroups']
        assert not r['evidence'].startswith('Human clinical')
    else:
        assert r['catalogue']=='product' and r['products']==['Oxyglobin']
        assert r['directions']==['Veterinary'] and r['speciesGroups']==['Canine (Dog)']
        assert 'pub-187a2e2c1bcb' in r['relatedRecordIds']
        assert 'independent trial' in r['sourceReview']
assert 'programme' in next(r for r in malaria_rows if r['year']=='2006')['evidence'].lower()
assert 'malaria-babesiosis-literature-20261107' in update_log
assert all('#'+rid+'"' in update_log for rid in malaria_ids)
print('PASS: four malaria/babesiosis documents retain formulation, species and study-design boundaries at the original release.')

# A single systematic review belongs to both scientific catalogues.
nielsen=[r for r in RECORDS if r['pmid']=='28800876' or r['doi']=='10.1016/j.tmrv.2017.07.003']
assert len(nielsen)==1 and nielsen[0]['products']==[]
assert {k for k,v in VIEWS.items() if nielsen[0] in v}=={'all','human','oxygen','related'}
assert 'data-catalogue="related|oxygen"' in combined
assert (ROOT/nielsen[0]['evidenceBrief'].strip('/')/'index.html').is_file()
assert publication_counter()['historicalTotal']==malaria_release['displayedCounter']+1+len(precision_ids)+1+2  # YQ23 chapter and two sheep records
assert len(RECORDS)==malaria_release['publicRecords']+1+len(precision_ids)+1+2  # YQ23 chapter and two sheep records
second=Page((BASE/'science/page/2/index.html').read_text())
assert [a['id'] for a in second.records]==[a['id'] for a in embedded.records]

yq23, = [r for r in VIEWS['human'] if r['doi']=='10.1007/978-3-032-22656-3_30']
assert yq23 in VIEWS['related'] and 'Diabetic Foot & Wound Healing' in yq23['direction']
assert 'Bing-Lou Wong' in yq23['authors'] and 'Ulcer healing was not assessed' in yq23['catalogueSummary']

assert {r['year'] for r in VIEWS['veterinary'] if 'Vlahakes' in r['authors'] and 'Ovine (Sheep)' in r['speciesGroups']} >= {'1987','1989','1990','1995'}
