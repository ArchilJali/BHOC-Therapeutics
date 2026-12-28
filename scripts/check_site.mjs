import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const siteOrigin='https://bhoctherapeutics.com';
const sitemap=fs.readFileSync(path.join(root,'sitemap.xml'),'utf8');
const locations=[...sitemap.matchAll(/<loc>(.*?)<\/loc>/g)].map(match=>match[1].replaceAll('&amp;','&'));
const canonicalFiles=new Map();

function read(relative){return fs.readFileSync(path.join(root,relative),'utf8')}
function count(source,pattern){return [...source.matchAll(pattern)].length}
function textLength(value){return value.replace(/&(?:amp|quot|apos|#39);/g,'&').replace(/<[^>]+>/g,'').trim().length}
function pathForUrl(value){
  const url=new URL(value,siteOrigin);
  assert.equal(url.origin,siteOrigin,`${value}: sitemap must use the canonical origin`);
  const pathname=decodeURIComponent(url.pathname).replace(/^\//,'');
  return pathname===''?'index.html':pathname.endsWith('/')?`${pathname}index.html`:pathname;
}
function targetForLocalUrl(value,currentFile){
  const url=new URL(value,`${siteOrigin}/${currentFile}`);
  if(url.origin!==siteOrigin)return null;
  let relative=decodeURIComponent(url.pathname).replace(/^\//,'');
  if(relative==='')relative='index.html';
  else if(relative.endsWith('/'))relative+='index.html';
  return {relative,hash:url.hash};
}

assert.equal(new Set(locations).size,locations.length,'sitemap contains duplicate URLs');
for(const location of locations){
  const relative=pathForUrl(location);
  const absolute=path.join(root,relative);
  assert.ok(fs.existsSync(absolute),`${location}: sitemap target missing at ${relative}`);
  const source=read(relative);
  assert.equal(count(source,/<title>/gi),1,`${relative}: title count`);
  assert.equal(count(source,/<meta\b(?=[^>]*name="description")[^>]*>/gi),1,`${relative}: description count`);
  assert.equal(count(source,/<link\b(?=[^>]*rel="canonical")[^>]*>/gi),1,`${relative}: canonical count`);
  assert.equal(count(source,/<h1\b/gi),1,`${relative}: H1 count`);
  const title=source.match(/<title>([\s\S]*?)<\/title>/i)?.[1]||'';
  const description=source.match(/<meta\b(?=[^>]*name="description")[^>]*content="([^"]*)"[^>]*>/i)?.[1]||'';
  const canonical=source.match(/<link\b(?=[^>]*rel="canonical")[^>]*href="([^"]*)"[^>]*>/i)?.[1]||'';
  assert.ok(textLength(title)>=35&&textLength(title)<=65,`${relative}: title length ${textLength(title)}`);
  assert.ok(textLength(description)>=110&&textLength(description)<=190,`${relative}: description length ${textLength(description)}`);
  assert.equal(canonical,location,`${relative}: canonical does not match sitemap URL`);
  assertInternationalIndexing(source,relative);
  for(const required of ['og:title','og:description','og:url','og:image']){
    assert.ok(source.includes(`property="${required}"`),`${relative}: ${required} missing`);
  }
  assert.ok(source.includes('name="twitter:card" content="summary_large_image"'),`${relative}: large social card missing`);
  for(const block of source.matchAll(/<script type="application\/ld\+json"[^>]*>([\s\S]*?)<\/script>/gi)){
    assert.doesNotThrow(()=>JSON.parse(block[1]),`${relative}: invalid JSON-LD`);
  }
  for(const image of source.matchAll(/<img\b[^>]*>/gi)){
    assert.match(image[0],/\bwidth="\d+"/i,`${relative}: image width missing`);
    assert.match(image[0],/\bheight="\d+"/i,`${relative}: image height missing`);
  }
  canonicalFiles.set(relative,{title,description,canonical});
}

const titles=new Set();
const descriptions=new Set();
for(const [relative,data] of canonicalFiles){
  assert.ok(!titles.has(data.title),`${relative}: duplicate title`);
  assert.ok(!descriptions.has(data.description),`${relative}: duplicate description`);
  titles.add(data.title);
  descriptions.add(data.description);
}

const redirects={
  'news/tissue-oxygen-delivery-human-globins/index.html':'https://bhoctherapeutics.com/science/tissue-oxygen-delivery-human-globins/',
  'archil-jaliashvili/index.html':'https://orcid.org/0009-0006-4712-4942',
  'historical-evolution/index.html':'https://bhoctherapeutics.com/bhoc/historical-evolution/',
  'bhoc/history/index.html':'https://bhoctherapeutics.com/bhoc/historical-evolution/',
  'news/prehospital-blood-transfusion-need-2026.html':'https://bhoctherapeutics.com/evidence/library/science/prehospital-blood-transfusion-oxygen-delivery.html',
  'news/aabb-patient-blood-management-standards-2026.html':'https://bhoctherapeutics.com/evidence/library/science/aabb-rbc-transfusion-thresholds-oxygen-delivery.html',
  'news/hope-nmp-liver-transplantation-2026.html':'https://bhoctherapeutics.com/evidence/library/transplant/HOPE-NMP-Liver-Transplantation-2026.html'
};
for(const [relative,target] of Object.entries(redirects)){
  const source=read(relative);
  assert.match(source,/<meta name="robots" content="noindex,follow">/i,`${relative}: migration page must be noindex`);
  assert.ok(source.includes(`<link rel="canonical" href="${target}">`),`${relative}: migration canonical`);
  assert.ok(source.includes('http-equiv="refresh"'),`${relative}: migration refresh`);
  assert.ok(source.includes(target.replace(siteOrigin,''))||source.includes(target),`${relative}: migration target`);
}

const htmlFiles=[];
const sitemapFiles=[];
function walk(directory){
  for(const entry of fs.readdirSync(directory,{withFileTypes:true})){
    if(entry.name.startsWith('.')||entry.name.startsWith('_')||entry.name==='node_modules')continue;
    const absolute=path.join(directory,entry.name);
    if(entry.isDirectory())walk(absolute);
    else if(entry.isFile()&&/\.html?$/i.test(entry.name))htmlFiles.push(path.relative(root,absolute));
    else if(entry.isFile()&&entry.name==='sitemap.xml')sitemapFiles.push(path.relative(root,absolute));
  }
}
walk(root);

// Validate every public sitemap, including the separate Evidence Library map.
for(const sitemapFile of sitemapFiles){
  const urls=[...read(sitemapFile).matchAll(/<loc>\s*([^<]+?)\s*<\/loc>/g)].map(match=>match[1].replaceAll('&amp;','&'));
  assert.equal(new Set(urls).size,urls.length,`${sitemapFile}: duplicate page URLs`);
  for(const location of urls){
    const relative=pathForUrl(location);
    assert.ok(fs.existsSync(path.join(root,relative)),`${sitemapFile}: missing target ${location}`);
    const source=read(relative);
    const canonicals=[...source.matchAll(/<link\b(?=[^>]*\brel=["']canonical["'])[^>]*>/gi)].map(([tag])=>tag.match(/\bhref=["']([^"']+)["']/i)?.[1]);
    assert.deepEqual(canonicals,[location],`${sitemapFile}: noncanonical page ${location}`);
    assert.ok(!['robots','googlebot'].some(agent=>indexingDirectives(source,agent).some(value=>['noindex','none'].includes(value))),`${sitemapFile}: noindex page ${location}`);
  }
}

const sharedHead=read('_includes/head-custom.html');
for(const relative of htmlFiles){
  const source=read(relative);
  const sourceWithSharedHead=source.replaceAll('{% include head-custom.html %}', sharedHead);
  const yandexNoindex=[...sourceWithSharedHead.matchAll(/<meta\b(?=[^>]*\bname=["']yandex["'])(?=[^>]*\bcontent=["']noindex["'])[^>]*>/gi)];
  assert.equal(yandexNoindex.length,1,`${relative}: exactly one Yandex-only noindex directive required`);
  // Evidence pages outside the main sitemap also need an HTTPS canonical.
  const excluded=['robots','googlebot'].some(agent=>indexingDirectives(source,agent).some(value=>['noindex','none'].includes(value)));
  if(!excluded){
    const head=(source.match(/<head\b[^>]*>([\s\S]*?)<\/head>/i)?.[1]||'').replace(/<!--[\s\S]*?-->/g,'');
    const canonicalTags=[...head.matchAll(/<link\b(?=[^>]*\brel=["']canonical["'])[^>]*>/gi)];
    assert.equal(canonicalTags.length,1,`${relative}: indexable page must have exactly one canonical`);
    const canonical=canonicalTags[0][0].match(/\bhref=["']([^"']+)["']/i)?.[1];
    assert.ok(canonical,`${relative}: canonical href missing`);
    const target=pathForUrl(canonical);
    assert.ok(fs.existsSync(path.join(root,target)),`${relative}: canonical target missing at ${target}`);
    for(const property of ['og:title','og:type','og:image','og:url']){
      const tags=[...head.matchAll(/<meta\b[^>]*>/gi)].map(([tag])=>tag).filter(tag=>tag.match(/\bproperty=["']([^"']+)["']/i)?.[1]===property);
      assert.equal(tags.length,1,`${relative}: exactly one required ${property} property`);
      assert.ok(tags[0].match(/\bcontent=["']([^"']+)["']/i)?.[1]?.trim(),`${relative}: empty ${property} property`);
    }
  }
}

let checkedLinks=0;
for(const relative of htmlFiles){
  const source=read(relative);
  for(const match of source.matchAll(/\b(?:href|src)="([^"]+)"/gi)){
    const value=match[1];
    if(/^(?:mailto:|tel:|data:|javascript:)/i.test(value))continue;
    const target=targetForLocalUrl(value,relative);
    if(!target)continue;
    checkedLinks++;
    const absolute=path.join(root,target.relative);
    assert.ok(fs.existsSync(absolute),`${relative}: missing local target ${value}`);
    if(target.hash&&/\.html?$/i.test(target.relative)){
      const id=decodeURIComponent(target.hash.slice(1));
      const targetSource=read(target.relative);
      const escaped=id.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
      assert.ok(new RegExp(`\\bid=["']${escaped}["']`).test(targetSource),`${relative}: missing anchor ${value}`);
    }
  }
}

const repositoryText=htmlFiles.map(read).join('\n');
const overview=JSON.parse(read('evidence/library/platform-overview.json'));
const evidenceLanding=read('evidence/index.html');
assert.equal(overview.collectionTotals.entries,Object.values(overview.collectionTotals.collections).reduce((sum,count)=>sum+count,0),'collection total must equal its five published counts');
const libraryPage=read('evidence/library/index.html');
const rows=[...read('evidence/library/catalogues/index.html').matchAll(/<article class="publication" [^>]+>/g)].map(m=>m[0]);
const groups={veterinary:'Veterinary',transplant:'Transplant',human:'Human Use',related:'related',oxygen:'oxygen'};
for(const [key,tag] of Object.entries(groups)){
  const field=['related','oxygen'].includes(key)?'catalogue':'application';
  const n=rows.filter(row=>row.split('data-'+field+'="')[1].split('"')[0].split('|').includes(tag)).length;
  assert.equal(n,overview.collectionTotals.collections[key],key+' collection count differs from search');
  assert.ok(libraryPage.split('class="panel hub-card '+(key==='veterinary'?'vet':key)+'"')[1]?.split('</article>')[0].includes('<strong>'+n+'</strong><span>PUBLICATION RECORDS</span>'),key+' card count differs from search');
}
const {entryBaseline, uniqueAtBaseline, displayedTotal}=overview.publicationCounter;
assert.equal(displayedTotal,entryBaseline + rows.length - uniqueAtBaseline,"new publications must count once across collections");
const entries=displayedTotal.toLocaleString("en-US");
assert.ok(libraryPage.includes('<strong data-publication-counter>'+entries+'</strong><span>Library Entries</span>'));
assert.ok(!libraryPage.includes('Collection placements'),'remove duplicated hub subtotal');
assert.equal(new Set(overview.publicationCounter.newRecordIds).size,overview.publicationCounter.newPublications,'new publication counter must not include repeated IDs');
assert.ok(evidenceLanding.includes(`<strong>${entries}</strong><span>Library Entries</span>`),'library counter must match platform-overview.json');
assert.ok(read('evidence/library/catalogues/index.html').includes(`data-metric="publicationCounter" data-publication-counter>${entries}</strong><span>Library Entries</span>`),'displayed library counter must match platform-overview.json');
assert.ok(evidenceLanding.includes(`<strong>${overview.indexedAuthorInstitutions}</strong><span>author institutions</span>`),'institution count must match platform-overview.json');
assert.ok(!read('bhoc/index.html').includes('Archil Jaliashvili Oxyglobin'),'unapproved product association in meta keywords');
assert.ok(!read('bhoc/index.html').includes('Archil Jaliashvili Hemopure'),'unapproved product association in meta keywords');
assert.ok(!sitemap.includes('<loc>https://bhoctherapeutics.com/archil-jaliashvili/</loc>'),'retired author profile must not be indexed');
for(const relative of canonicalFiles.keys()){
  assert.ok(!read(relative).includes('https://bhoctherapeutics.com/archil-jaliashvili/'),`${relative}: retired author profile remains in indexed metadata or links`);
}
assert.ok(!/hbo2therapeutics\.com/i.test(repositoryText),'forbidden corporate domain found');
assert.ok(!/\$XX|\$X\b|\bX% CAGR\b/.test(repositoryText),'public placeholder market values found');
assert.ok(!sitemap.includes('https://bhoctherapeutics.com/historical-evolution/'),'retired historical URL remains in sitemap');
assert.ok(sitemap.includes('https://bhoctherapeutics.com/bhoc/historical-evolution/'),'canonical historical URL missing from sitemap');
assert.ok(sitemap.includes('https://bhoctherapeutics.com/assets/news/zipline-rwanda-drone-delivery.jpg'),'local drone image missing from sitemap');

console.log(`Passed: ${locations.length} primary canonical pages, ${sitemapFiles.length} sitemaps, required Open Graph properties, ${Object.keys(redirects).length} migration redirects, ${htmlFiles.length} HTML files and ${checkedLinks} local references.`);

// Parse whole directive tokens: "noindex" must never satisfy an "index" check.
function indexingDirectives(source,agent){
  const head=(source.match(/<head\b[^>]*>([\s\S]*?)<\/head>/i)?.[1]||'').replace(/<!--[\s\S]*?-->/g,'');
  return [...head.matchAll(/<meta\b[^>]*>/gi)].flatMap(([tag])=>{
    const name=tag.match(/\bname\s*=\s*(["'])(.*?)\1/i)?.[2]?.toLowerCase();
    if(name!==agent)return [];
    return (tag.match(/\bcontent\s*=\s*(["'])(.*?)\1/i)?.[2]||'').toLowerCase().split(/[\s,]+/).filter(Boolean);
  });
}
function assertInternationalIndexing(source,label){
  assert.ok(indexingDirectives(source,'robots').includes('index'),`${label}: explicit global index directive required`);
  for(const agent of ['robots','googlebot','bingbot','msnbot']){
    const directives=indexingDirectives(source,agent);
    assert.ok(!directives.some(value=>['noindex','none','nofollow'].includes(value)),`${label}: ${agent} must not block international search`);
  }
}
assert.throws(()=>assertInternationalIndexing('<head><meta name="robots" content="noindex,follow"></head>','negative fixture'));
assert.throws(()=>assertInternationalIndexing('<head><meta name="robots" content="index,follow"><meta name="googlebot" content="noindex"></head>','Googlebot fixture'));
assertInternationalIndexing('<head><meta name="robots" content="index,follow"><meta name="yandex" content="noindex"></head>','Yandex-only fixture');
