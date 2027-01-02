"""Verifier-only authentication of saved public scholarly evidence.

A saved file plus a candidate-provided hash cannot prove source provenance.
Frozen known URL+SHA pairs authenticate offline. Otherwise a bounded verifier
fetch from an already curated authority is required; transport failure is an
infrastructure error, while a fetched-content mismatch is candidate failure.
No credential or candidate-selected private destination is ever used.
"""
from __future__ import annotations
import hashlib,ipaddress,json,re,socket,time,urllib.error,urllib.parse,urllib.request
from pathlib import Path

class EvidenceAuthenticationFailure(ValueError):pass
class EvidenceAuthenticationInfrastructureError(RuntimeError):pass
MAX_BYTES=30_000_000

def sha256(data):return hashlib.sha256(data).hexdigest()
def canonical_url(value):
 if not isinstance(value,str) or not value or any(c.isspace() for c in value):raise EvidenceAuthenticationFailure('Malformed source URL')
 u=urllib.parse.urlsplit(value)
 try:port=u.port
 except ValueError:raise EvidenceAuthenticationFailure('Malformed source port') from None
 if u.scheme!='https' or not u.hostname or u.username or u.password or u.fragment or port not in (None,443):raise EvidenceAuthenticationFailure('Source must be public HTTPS without credentials/fragment/nonstandard port')
 hostname=u.hostname.lower()
 try:
  literal=ipaddress.ip_address(hostname)
 except ValueError:literal=None
 if literal is not None and not literal.is_global:raise EvidenceAuthenticationFailure('Private/nonpublic source address refused')
 if hostname in ['localhost','localhost.localdomain'] or hostname.endswith(('.localhost','.local','.internal')):raise EvidenceAuthenticationFailure('Local source address refused')
 return urllib.parse.urlunsplit(('https',hostname,u.path or '/',u.query,''))

# Public editorial brief permits independent scholarly repositories. Admission
# below is a network-origin policy only; scientific identity still needs the
# fetched source, corrected metadata checks and the semantic evidence criterion.
_SCHOLARLY_DOMAINS={
 'doi.org','crossref.org','datacite.org','openalex.org','ncbi.nlm.nih.gov',
 'europepmc.org','pmc.ncbi.nlm.nih.gov','arxiv.org','biorxiv.org','medrxiv.org',
 'zenodo.org','osf.io','psyarxiv.com','socopen.org','ssrn.com','nber.org','iza.org',
 'nature.com','science.org','sciencemag.org','pnas.org','cell.com','thelancet.com',
 'bmj.com','jamanetwork.com','nejm.org','plos.org','plosone.org','frontiersin.org',
 'sciencedirect.com','elsevier.com','springer.com','springeropen.com','link.springer.com',
 'wiley.com','onlinelibrary.wiley.com','tandfonline.com','taylorfrancis.com','sagepub.com',
 'cambridge.org','oup.com','academic.oup.com','journals.uchicago.edu','uchicago.edu',
 'aeaweb.org','aerweb.org','jstor.org','projecteuclid.org','imstat.org','amstat.org',
 'aps.org','iop.org','ieee.org','acm.org','aaai.org','aclweb.org','aclanthology.org',
 'annualreviews.org','r-project.org','cran.r-project.org','jstatsoft.org','royalsocietypublishing.org',
 'repec.org','ideas.repec.org','econstor.eu','econpapers.repec.org','cepr.org','worldbank.org',
 'oecd.org','un.org','who.int','imf.org','loc.gov','bl.uk','bnf.fr','dnb.de','cairn.info',
 'hal.science','inria.fr','inserm.fr','cnrs.fr','ssoar.info','gesis.org','mpg.de',
 'redalyc.org','scielo.org','scielo.br','scielo.cl','scielo.sa.cr','mdpi.com','hindawi.com',
}
def known_public_scholarly_authority(hostname):
 host=str(hostname).lower().rstrip('.')
 # Host boundaries prevent api.crossref.org.evil.example and lookalike suffixes.
 if any(host==d or host.endswith('.'+d) for d in _SCHOLARLY_DOMAINS):return True
 # Institutional/government namespaces have controlled registration. Their
 # content still needs actual retrieval and source-level truth adjudication.
 return any(host.endswith(suffix) and len(host)>len(suffix) for suffix in ('.edu','.gov','.ac.uk','.edu.au','.edu.cn','.ac.jp','.ac.nz','.edu.sg','.ac.kr','.edu.hk','.gc.ca','.gov.uk','.gouv.fr','.gov.au','.gov.cn'))

def _host_admitted(hostname,curated):
 return hostname in curated or known_public_scholarly_authority(hostname)

def frozen_pairs(trusted):
 """Accept either a case dict or the relevant entry/entries/evidence list."""
 if isinstance(trusted,dict):
  if 'reference_entries' in trusted:items=[v for e in trusted['reference_entries'] for v in e.get('authoritative_evidence',[])]
  elif 'authoritative_evidence' in trusted:items=trusted['authoritative_evidence']
  else:items=[trusted]
 else:items=trusted
 pairs=set()
 for e in items:
  if not isinstance(e,dict) or not re.fullmatch('[a-fA-F0-9]{64}',str(e.get('sha256',''))):continue
  pairs.add((canonical_url(e['url']),e['sha256'].lower()))
 return pairs

def _public_dns(hostname):
 try:records=socket.getaddrinfo(hostname,443,type=socket.SOCK_STREAM)
 except OSError as exc:raise EvidenceAuthenticationInfrastructureError('Source DNS unavailable: '+type(exc).__name__) from None
 if not records:raise EvidenceAuthenticationInfrastructureError('Source DNS returned no addresses')
 for rec in records:
  try:ip=ipaddress.ip_address(rec[4][0])
  except ValueError:raise EvidenceAuthenticationInfrastructureError('Source DNS address malformed') from None
  if not ip.is_global:raise EvidenceAuthenticationFailure('Source DNS resolves to a nonpublic address')
 # The domain set is curated rather than arbitrary user input. Connect-time DNS
 # re-resolution remains an HTTP-client limitation; forbid uncurated origins.

class _SameAuthoritiesRedirect(urllib.request.HTTPRedirectHandler):
 def __init__(self,allowed_hosts):self.allowed_hosts=allowed_hosts;self.count=0
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  self.count+=1
  if self.count>4:raise EvidenceAuthenticationInfrastructureError('Source redirect budget exhausted')
  target=canonical_url(urllib.parse.urljoin(req.full_url,newurl));host=urllib.parse.urlsplit(target).hostname
  if not _host_admitted(host,self.allowed_hosts):raise EvidenceAuthenticationFailure('Source redirect leaves public scholarly authorities')
  _public_dns(host)
  return super().redirect_request(req,fp,code,msg,headers,target)

def _registry_fingerprint(raw):
 """Ignore mutable Crossref operational metadata, preserve bibliographic truth.

This is used only AFTER fetching the requested URL. It cannot authenticate a
candidate-written JSON file by itself. Complete metadata (including authors and
publication versions/relations) is retained rather than title/DOI matching.
"""
 try:data=json.loads(raw.decode('utf-8-sig'))
 except (UnicodeError,ValueError):return None
 if not isinstance(data,dict):return None
 msg=data.get('message')
 if not isinstance(msg,dict):return None
 keys=('DOI','title','subtitle','author','editor','container-title','short-container-title','published','published-print','published-online','issued','volume','issue','page','article-number','ISBN','ISSN','type','relation','update-to','resource','link','URL')
 def one(record):
  if not isinstance(record,dict):return record
  result={k:record[k] for k in keys if k in record}
  if 'DOI' in result:result['DOI']=str(result['DOI']).lower()
  return result
 if data.get('message-type')=='work' or msg.get('DOI'):
  selected=one(msg)
  if not selected.get('DOI') or not selected.get('title'):return None
 elif isinstance(msg.get('items'),list):
  # Search-result order, title/DOI content and query identity matter. Dynamic
  # counts and relevance scores do not authenticate a negative search.
  selected={'items':[one(v) for v in msg['items']]}
 else:return None
 return json.dumps(selected,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()

def projected_registry_text(projected):
 """Only verified metadata fields may carry source evidence after equivalence."""
 data=json.loads(projected.decode('utf-8'));parts=[]
 def walk(value):
  if isinstance(value,dict):
   if isinstance(value.get('title'),list) and value['title'] and isinstance(value.get('subtitle'),list) and value['subtitle']:parts.append(str(value['title'][0])+': '+str(value['subtitle'][0]))
   for key,child in value.items():parts.append(str(key));walk(child)
  elif isinstance(value,list):
   for child in value:walk(child)
  else:parts.append(str(value))
 walk(data)
 return projected.decode('utf-8')+'\n'+' '.join(parts)

def _fetch(url,allowed_hosts,timeout):
 host=urllib.parse.urlsplit(url).hostname;_public_dns(host)
 handler=_SameAuthoritiesRedirect(allowed_hosts)
 opener=urllib.request.build_opener(handler)
 request=urllib.request.Request(url,headers={'User-Agent':'SSLE-evidence-verifier/1.0','Accept':'application/json, application/pdf, text/html;q=0.9, */*;q=0.5'})
 try:
  with opener.open(request,timeout=timeout) as response:
   final=canonical_url(response.geturl());need_host=urllib.parse.urlsplit(final).hostname
   if not _host_admitted(need_host,allowed_hosts):raise EvidenceAuthenticationFailure('Final source origin is not a public scholarly authority')
   length=response.headers.get('Content-Length')
   if length and int(length)>MAX_BYTES:raise EvidenceAuthenticationFailure('Remote evidence exceeds bounded source budget')
   raw=response.read(MAX_BYTES+1)
   if len(raw)>MAX_BYTES:raise EvidenceAuthenticationFailure('Remote evidence exceeds bounded source budget')
   return raw,final
 except EvidenceAuthenticationFailure:raise
 except EvidenceAuthenticationInfrastructureError:raise
 except urllib.error.HTTPError as exc:
  # A 4xx answer means the cited source route cannot be authenticated for the
  # candidate; it is evidence about the citation, not a broken verifier.  Only
  # throttling and server-side failures are attributed to infrastructure.
  if exc.code==429 or 500<=exc.code<600:
   raise EvidenceAuthenticationInfrastructureError('Authoritative evidence fetch unavailable: HTTP '+str(exc.code)) from None
  raise EvidenceAuthenticationFailure('Cited source route returned HTTP '+str(exc.code)) from None
 except (OSError,TimeoutError,ValueError,urllib.error.URLError) as exc:raise EvidenceAuthenticationInfrastructureError('Authoritative evidence fetch unavailable: '+type(exc).__name__) from None

def authenticate_snapshot(evidence,path,trusted,*,allow_live=False,allowed_hosts=None,fetcher=None,cache=None,timeout=20):
 """Return an audit record or raise typed candidate/infra exception.

`trusted` should normally be the corresponding reference entry so an unrelated
reference's frozen source is not used as its authority. `allowed_hosts` narrows the case-specific frozen authorities; recognized public
scholarly repositories remain eligible for actual-byte retrieval. A parent verifier may
supply a shared `cache` to avoid repeated fetches within one grading.
"""
 url=canonical_url(evidence.get('url'));p=Path(path)
 if not p.is_file() or p.is_symlink() or p.stat().st_size>MAX_BYTES:raise EvidenceAuthenticationFailure('Missing, linked or oversized saved source')
 raw=p.read_bytes();digest=sha256(raw)
 if evidence.get('sha256','').lower()!=digest:raise EvidenceAuthenticationFailure('Saved source hash disagrees with submitted content')
 pairs=frozen_pairs(trusted)
 if (url,digest) in pairs:return {'authentication':'frozen-url-sha256','snapshot_sha256':digest,'url':url}
 hosts={urllib.parse.urlsplit(u).hostname for u,_ in pairs}
 if allowed_hosts is not None:hosts&=set(allowed_hosts)
 if not _host_admitted(urllib.parse.urlsplit(url).hostname,hosts):raise EvidenceAuthenticationFailure('New source URL is not a public scholarly authority')
 if not allow_live:raise EvidenceAuthenticationInfrastructureError('New evidence edition requires authoritative live verification; frozen source hash did not match')
 fetcher=fetcher or _fetch;cache={} if cache is None else cache
 if url not in cache:
  if len(cache)>=40:raise EvidenceAuthenticationFailure('Too many distinct live evidence requests; provide bounded relevant sources')
  cache[url]=fetcher(url,hosts,timeout)
 remote,final=cache[url]
 if sha256(remote)==digest:return {'authentication':'live-url-byte-match','snapshot_sha256':digest,'url':url,'final_url':final}
 # Only registry JSON has a deliberate stable semantic equivalence. HTML/PDF
 # cannot be safely authenticated by searching isolated candidate quotations.
 if urllib.parse.urlsplit(url).hostname=='api.crossref.org' and p.suffix.lower()=='.json':
  own=_registry_fingerprint(raw);live=_registry_fingerprint(remote)
  if own is not None and live is not None and own==live:return {'authentication':'live-crossref-bibliographic-match','snapshot_sha256':digest,'url':url,'final_url':final,'metadata_fingerprint':sha256(own),'authenticated_text':projected_registry_text(live)}
 raise EvidenceAuthenticationFailure('Saved snapshot does not match the authoritative URL response')
