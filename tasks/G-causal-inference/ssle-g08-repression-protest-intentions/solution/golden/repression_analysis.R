# Embedded in each native R DOCX generator: no added runtime dependency.
# Only font and language properties change; text, math structure and layout stay intact.
fonts_zhcn_parts <- function(root) {
  transform <- function(s, pattern, fun) {
    hits <- gregexpr(pattern,s,perl=TRUE)[[1]]
    if(hits[1]<0) return(s)
    lens <- attr(hits,'match.length')
    for(i in rev(seq_along(hits))) {
      a<-hits[i];b<-a+lens[i]-1L
      s<-paste0(if(a>1)substr(s,1,a-1)else'',fun(substr(s,a,b)),substr(s,b+1,nchar(s)))
    };s
  }
  rf <- function(east='Noto Serif CJK SC',math=FALSE) paste0('<w:rFonts w:ascii="',if(math)'STIX Math'else'Liberation Serif','" w:hAnsi="',if(math)'STIX Math'else'Liberation Serif','" w:cs="',if(math)'STIX Math'else'Liberation Serif','" w:eastAsia="',if(math)'STIX Math'else east,'"/>')
  lang <- '<w:lang w:val="en-US" w:eastAsia="zh-CN" w:bidi="en-US"/>'
  props <- function(s,east='Noto Serif CJK SC',math=FALSE) {
    s<-gsub('<w:rFonts\\b[^>]*/>|<w:lang\\b[^>]*/>','',s,perl=TRUE)
    sub('<w:rPr>',paste0('<w:rPr>',rf(east,math),lang),s,fixed=TRUE)
  }
  nodeprops <- function(s,east='Noto Serif CJK SC',math=FALSE) {
    s<-gsub('<w:rPr/>','<w:rPr></w:rPr>',s,fixed=TRUE)
    if(!grepl('<w:rPr>',s,fixed=TRUE)) {
      if(grepl('<w:style ',s,fixed=TRUE))s<-sub('</w:style>','<w:rPr></w:rPr></w:style>',s,fixed=TRUE)
      else s<-sub('^(<[^>]+>)','\\1<w:rPr></w:rPr>',s,perl=TRUE)
    }
    transform(s,'<w:rPr>.*?</w:rPr>',function(q)props(q,east,math))
  }
  for(path in list.files(file.path(root,'word'),pattern='[.]xml$',recursive=TRUE,full.names=TRUE)) {
    s<-paste(readLines(path,warn=FALSE,encoding='UTF-8'),collapse='\n')
    s<-gsub('Songti SC','Noto Serif CJK SC',s,fixed=TRUE);s<-gsub('Heiti SC','Noto Sans CJK SC',s,fixed=TRUE)
    s<-gsub('STIX Math','STIX Math',s,fixed=TRUE)
    s<-gsub(' w:(asciiTheme|hAnsiTheme|eastAsiaTheme|csTheme|cstheme)="[^"]*"','',s,perl=TRUE)
    s<-gsub('ja-JP','zh-CN',s,fixed=TRUE)
    if(basename(path)=='styles.xml') {
      s<-transform(s,'<w:style\\b.*?</w:style>',function(q) {
        east<-if(grepl('w:styleId="(Title|Heading[0-9]+)"|w:eastAsia="Noto Sans CJK SC"',q,perl=TRUE))'Noto Sans CJK SC'else'Noto Serif CJK SC'
        nodeprops(q,east)
      })
      s<-transform(s,'<w:rPr>.*?</w:rPr>',function(q)props(q,if(grepl('Noto Sans CJK SC',q,fixed=TRUE))'Noto Sans CJK SC'else'Noto Serif CJK SC'))
    } else if(grepl('<w:p',s,fixed=TRUE)) {
      s<-transform(s,'<w:p>.*?</w:p>',function(p) {
        east<-if(grepl('w:pStyle w:val="(Title|Heading[0-9]+)"|w:eastAsia="Noto Sans CJK SC"',p,perl=TRUE))'Noto Sans CJK SC'else'Noto Serif CJK SC'
        p<-transform(p,'<w:r>.*?</w:r>',function(q)nodeprops(q,if(grepl('w:eastAsia="Noto Sans CJK SC"',q,fixed=TRUE))'Noto Sans CJK SC'else east))
        p<-transform(p,'<m:r>.*?</m:r>',function(q)nodeprops(q,'Noto Serif CJK SC',TRUE))
        if(!grepl('<w:pPr>',p,fixed=TRUE))p<-sub('<w:p>','<w:p><w:pPr></w:pPr>',p,fixed=TRUE)
        p<-sub('</w:pPr>',paste0('<w:rPr>',rf(east),lang,'</w:rPr></w:pPr>'),p,fixed=TRUE)
        p
      })
    }
    writeLines(enc2utf8(s),path,useBytes=TRUE)
  }
}

#!/usr/bin/env Rscript
# R >= 4.3, base/recommended packages only. Rebuild:
# Rscript repression_analysis.R --workspace /path/Workspace --output /path/output
# All report contents are computed from panel_items.csv. No other inputs are read.
options(stringsAsFactors=FALSE, warn=1)
a <- commandArgs(trailingOnly=TRUE)
arg <- function(k,default=NULL) { j<-match(k,a); if(is.na(j)) default else a[j+1] }
workspace <- normalizePath(arg('--workspace','../Workspace'),mustWork=TRUE)
out <- arg('--output','.'); dir.create(out,recursive=TRUE,showWarnings=FALSE); out<-normalizePath(out)
B <- as.integer(arg('--replicates','499')); if(B<199) stop('At least 199 multiplier draws are required.')
set.seed(20261116)
tmp<-tempfile('study_',tmpdir=out);dir.create(tmp)
x<-read.csv(file.path(workspace,'panel_items.csv'),na.strings=c('','NA'),check.names=FALSE)
req<-c('resp_id','round','date','repress_event_intim','repress_event_assault','repress_event_property','activism_likely_protest','constit','age','gender','education','urban','party_id_which','activism_nonelec_protest','panas_anger','panas_fear','viol_likely_intim','others_likely_protest')
stopifnot(identical(names(x),req))
f<-x[x$round!='base',]; f$t<-as.integer(sub('wap','',f$round)); f$date<-as.Date(f$date)
stopifnot(!anyDuplicated(f[c('resp_id','t')]),all(f$t%in%1:5),all(!is.na(f$date)))
items<-c('repress_event_intim','repress_event_assault','repress_event_property')
stopifnot(all(as.matrix(f[items])%in%c('no','heard','seen')))
f$D<-as.integer(rowSums(sapply(f[items],function(z)z%in%c('heard','seen')))>0)
f$Y<-f$activism_likely_protest; stopifnot(all(na.omit(f$Y)%in%0:3))
ids<-sort(unique(f$resp_id)); base<-x[x$round=='base',]; bsub<-base[base$resp_id%in%ids,]
stopifnot(!anyDuplicated(bsub$resp_id)); bsub<-bsub[match(ids,bsub$resp_id),]
# Keep unmatched baseline records as missing; do not deduplicate ambiguous links.
bl<-data.frame(resp_id=ids,geo=ifelse(is.na(bsub$constit),'未记录地区',bsub$constit),age=bsub$age,
 female=as.numeric(bsub$gender=='female'),edu=as.numeric(sub(' .*','',bsub$education)),urban=bsub$urban,
 past=as.numeric(bsub$activism_nonelec_protest%in%c('yes_once','yes_often')),
 missing=as.numeric(is.na(bsub$resp_id)),party=ifelse(is.na(bsub$party_id_which),'missing',bsub$party_id_which))
for(k in c('age','female','edu','urban')) bl[[k]][is.na(bl[[k]])]<-median(bl[[k]],na.rm=TRUE)
bl$age<-bl$age/10
f<-merge(f,bl,by='resp_id',all.x=TRUE,sort=FALSE)
g<-expand.grid(resp_id=ids,t=1:5); g<-merge(g,f,by=c('resp_id','t'),all.x=TRUE,sort=TRUE)
g$R<-as.integer(!is.na(g$round)); g$hist<-NA_character_;g$ever<-0;g$histmiss<-0;g$nprev<-0
for(id in ids) {
 ii<-which(g$resp_id==id);ii<-ii[order(g$t[ii])]
 for(k in seq_along(ii)) {
  pre<-ii[seq_len(k)];v<-g$D[pre];g$hist[ii[k]]<-paste(ifelse(is.na(v),'M',v),collapse='')
  g$ever[ii[k]]<-as.integer(any(v==1,na.rm=TRUE));g$histmiss[ii[k]]<-sum(is.na(v));g$nprev[ii[k]]<-sum(!is.na(v))
 }
}
prev<-g[g$t<5,];prev$t<-prev$t+1
r<-merge(prev,g,by=c('resp_id','t'),all.x=TRUE,suffixes=c('_p',''),sort=TRUE)
r<-r[r$R_p==1 & r$D_p==0,]
for(k in names(bl)[-1]) r[[k]]<-bl[[k]][match(r$resp_id,bl$resp_id)]
r$hist<-r$hist_p;r$strata<-factor(paste(r$t,r$hist,sep=':'));r$ever<-r$ever_p;r$histmiss<-r$histmiss_p;r$nprev<-r$nprev_p
r$delta<-r$Y-r$Y_p;r$days<-as.numeric(r$date-r$date_p);r$ylag<-ifelse(is.na(r$Y_p),median(r$Y_p,na.rm=TRUE),r$Y_p);r$ymiss<-as.integer(is.na(r$Y_p))
r$ok<-r$R==1 & !is.na(r$Y_p) & !is.na(r$Y)
# Response depends only on information available before the target interview.
transport<-!is.na(r$Y_p) & r$missing==0
Z<-model.matrix(~factor(t)+ylag+ever+histmiss+nprev+age+female+edu+urban+past,data=r)
Z<-Z[,sort(qr(Z[transport,,drop=FALSE])$pivot[seq_len(qr(Z[transport,,drop=FALSE])$rank)]),drop=FALSE]
response<-function(w=rep(1,nrow(r))) {
 fit<-suppressWarnings(glm.fit(Z[transport,,drop=FALSE],r$R[transport],weights=w[transport],family=quasibinomial(),control=glm.control(maxit=60)))
 p<-rep(NA_real_,nrow(r));p[transport]<-fit$fitted.values
 if(any(!is.finite(p[transport])) || any(p[transport]<=0 | p[transport]>=1)) stop('Response probabilities outside the open unit interval')
 list(p=p,fit=fit)
}
rr<-response(); pi<-rr$p
# Control trend regression with exact recorded exposure histories and wave effects.
# Unknown earlier exposure is an explicit M category, never recoded as zero.
make_estimator<-function(subset=rep(TRUE,nrow(r)),covariates=TRUE,local=FALSE, outcome='Y', placebo=FALSE,ipw=FALSE) {
 d<-r; d$dy<-d[[outcome]]-d[[paste0(outcome,'_p')]];d$lp<-d[[paste0(outcome,'_p')]]
 if(placebo) {
  old<-f;old$t<-old$t+2;j<-match(paste(d$resp_id,d$t),paste(old$resp_id,old$t))
  d$dy<-d$Y_p-old$Y[j];d$lp<-old$Y[j];subset<-subset & !is.na(old$D[j]) & old$D[j]==0
 }
 use<-which(subset & d$R==1 & !is.na(d$D) & is.finite(d$dy) & is.finite(d$lp))
 d<-d[use,]; h<-if(local) paste(d$strata,d$geo,sep=':') else as.character(d$strata)
 controlhist<-unique(h[d$D==0]); keep<-h%in%controlhist;d<-d[keep,];use<-use[keep];h<-h[keep]
 d$hh<-factor(h)
 HX<-outer(as.character(d$hh),levels(d$hh),`==`)*1;colnames(HX)<-levels(d$hh)
 X<-if(covariates)cbind(HX,as.matrix(d[c('lp','age','female','edu','urban','past','missing')]))else HX
 c0<-d$D==0;t1<-d$D==1
 if(sum(t1)<1 || sum(c0)<2) stop('Insufficient comparison support')
 q<-qr(X[c0,,drop=FALSE]);cols<-sort(q$pivot[seq_len(q$rank)]);X<-X[,cols,drop=FALSE]
 # Check that all columns needed for treated predictions are identified by controls.
 if(q$rank<ncol(HX)) stop('History support failure')
 function(w=rep(1,nrow(r)),p=pi,details=FALSE) {
  ww<-w[use];if(ipw) ww<-ww/p[use]
  fit<-lm.wfit(X[c0,,drop=FALSE],d$dy[c0],ww[c0]);pred<-drop(X%*%fit$coefficients)
  est<-weighted.mean(d$dy[t1]-pred[t1],ww[t1])
  if(!details) return(est)
  list(est=est,n=nrow(d),nt=sum(t1),nc=sum(c0),clusters=length(unique(d$geo)),ids=length(unique(d$resp_id)),
       use=use,treat=t1,X=X,pred=pred,treated_change=weighted.mean(d$dy[t1],ww[t1]),counter_change=weighted.mean(pred[t1],ww[t1]),
       weights=ww,rank=ncol(X),support=length(unique(h[t1])))
 }
}
fs<-list(main=make_estimator(),history=make_estimator(covariates=FALSE),complete_history=make_estimator(r$histmiss==0),
 first=make_estimator(r$histmiss==0 & r$ever==0),reentry=make_estimator(r$ever==1 & r$histmiss==0),
 election=make_estimator(r$t==2),later=make_estimator(r$t>=3),local=make_estimator(local=TRUE),
 ipw=make_estimator(ipw=TRUE),placebo=make_estimator(placebo=TRUE),
 anger=make_estimator(outcome='panas_anger'),fear=make_estimator(outcome='panas_fear'),
 risk=make_estimator(outcome='viol_likely_intim'),others=make_estimator(outcome='others_likely_protest'))
point<-sapply(fs,function(fun)fun());det<-lapply(fs,function(fun)fun(details=TRUE))
# Positive cluster multiplier draws retain finite-sample comparison support.
# All nuisance regressions, including response, are re-estimated in each draw.
boot<-function(cluster,which,B) {
 lev<-unique(cluster);map<-match(cluster,lev);ans<-matrix(NA_real_,B,length(which),dimnames=list(NULL,which))
 for(bb in seq_len(B)) {
  w<-rexp(length(lev))[map];p<-if('ipw'%in%which)response(w)$p else pi
  ans[bb,]<-sapply(fs[which],function(fun)fun(w,p));if(bb%%100==0) cat('draw',bb,'of',B,'clusters',length(lev),'\n')
 }
 ans
}
bgeo<-boot(r$geo,names(fs),B);bid<-boot(r$resp_id,c('main','ipw'),B)
G<-sapply(det,`[[`,'clusters');crit<-qt(.975,G-1);se<-apply(bgeo,2,sd);lo<-point-crit*se;hi<-point+crit*se
fmt<-function(v,n=3) formatC(v,format='f',digits=n)
ci<-function(n)paste0(fmt(point[n]),' [',fmt(lo[n]),', ',fmt(hi[n]),']')
cat('RESULTS\n');print(data.frame(est=point,se=se,lo=lo,hi=hi,nt=sapply(det,`[[`,'nt'),n=sapply(det,`[[`,'n')))
# Sample flow, transitions, exact support and response diagnostics.
wave<-do.call(rbind,lapply(1:5,function(t){z<-f[f$t==t,];data.frame(check.names=FALSE,`Wave`=t,`Interview dates`=paste(format(min(z$date),'%m-%d'),format(max(z$date),'%m-%d'),sep='—'),`Interviews`=nrow(z),`Exposed`=sum(z$D),`Missing intentions`=sum(is.na(z$Y)),`Mean intentions`=fmt(mean(z$Y,na.rm=TRUE),2))}))
trans<-table(factor(r$D_p,levels=0:1),factor(r$D,levels=0:1))
# All adjacent observed transitions, including exits and continued exposure.
allpair<-merge(f,transform(f,t=t+1),by=c('resp_id','t'),suffixes=c('','_p'))
allpair<-allpair[allpair$t<=5,];tt<-table(allpair$D_p,allpair$D)
support<-do.call(rbind,lapply(split(r,r$strata),function(d) data.frame(check.names=FALSE,`Wave`=unique(d$t),`Recorded history`=unique(d$hist),`Candidates`=nrow(d),`Responded`=sum(d$R),`Entries`=sum(d$D==1,na.rm=TRUE),`Complete entries`=sum(d$D==1 & d$ok,na.rm=TRUE),`Complete unexposed`=sum(d$D==0 & d$ok,na.rm=TRUE))))
support<-support[support$Entries>0,]
# Baseline and pre-interview balance among the actual comparison sample.
dm<-det$main;dmain<-r[dm$use,];balvars<-c('Y_p','age','female','edu','urban','past')
supportvars<-c('Y_p','age','female','edu','urban','past')
outsupport<-sapply(which(dmain$D==1),function(i){cc<-dmain[dmain$D==0 & dmain$strata==dmain$strata[i],];any(sapply(supportvars,function(k)dmain[[k]][i]<min(cc[[k]]) || dmain[[k]][i]>max(cc[[k]])))})
balance<-data.frame(check.names=FALSE,`Variable`=c('Prior intentions (0–3)','Age (years)','Female share','Education (0–9)','Urban share','Past protest at baseline'),`Entries`=NA_character_,`Persistently unexposed`=NA_character_,`Std. difference`=NA_character_)
for(j in seq_along(balvars)){v<-dmain[[balvars[j]]];if(balvars[j]=='age')v<-10*v;u<-v[dmain$D==1];v0<-v[dmain$D==0];balance[j,2:4]<-c(fmt(mean(u),2),fmt(mean(v0),2),fmt((mean(u)-mean(v0))/sqrt((var(u)+var(v0))/2),2))}
rsp<-do.call(rbind,lapply(split(r,r$t),function(d)data.frame(check.names=FALSE,`Next wave`=unique(d$t),`Candidates`=nrow(d),`Interviewed`=sum(d$R),`Missed`=sum(d$R==0),`Missed share`=fmt(mean(d$R==0),3),`Observed entries`=sum(d$D==1,na.rm=TRUE))))
rspcompare<-data.frame(check.names=FALSE,`Prior information`=c('Prior intentions','Age (years)','Known earlier exposure','Earlier missed-wave history','Missing baseline record'),`Interviewed`=NA_character_,`Missed`=NA_character_)
vv<-list(r$ylag,10*r$age,r$ever,as.numeric(r$histmiss>0),r$missing)
for(j in seq_along(vv))rspcompare[j,2:3]<-fmt(c(mean(vv[[j]][r$R==1]),mean(vv[[j]][r$R==0])),2)
# No-assumption outer bounds jointly allow any missing D and any potential Y in [0,3].
ntobs<-sum(r$D==1,na.rm=TRUE);sumy<-sum(r$Y[r$D==1 & !is.na(r$D)]);nm<-sum(r$R==0)
outer<-c((sumy-3*ntobs-3*nm)/(ntobs+nm),(sumy+3*nm)/(ntobs+nm))
knownmiss<-r[r$D==1 & !is.na(r$D) & !r$ok,];stopifnot(nrow(knownmiss)==1,!is.na(knownmiss$Y))
# Conditional-on-observed-trends mixture envelope; these are sensitivity sets, not CIs.
conditional<-c((dm$nt*point['main']+knownmiss$Y-3-3*nm)/(ntobs+nm),(dm$nt*point['main']+knownmiss$Y+3*nm)/(ntobs+nm))
qs<-c(0,.10,.25,.50,1);ds<-c(-1,-.5,0,.5,1)
sens<-outer(qs,ds,function(q,d)point['main']+nm*q/(ntobs+nm*q)*d)
senstable<-data.frame(check.names=FALSE,`Entry share q`=fmt(qs,2),`Unknown entries`=fmt(nm*qs,1),`δ=-1`=fmt(sens[,1]),`δ=-0.5`=fmt(sens[,2]),`δ=0`=fmt(sens[,3]),`δ=0.5`=fmt(sens[,4]),`δ=1`=fmt(sens[,5]))
# Tipping: a common-trend violation b subtracts one for one from the estimate.
trendb<-c(0,.10,.25,.50);trendtab<-data.frame(check.names=FALSE,`Extra counterfactual rise b`=fmt(trendb,2),`Adjusted ATT`=fmt(point['main']-trendb),`Lower bound`=fmt(lo['main']-trendb),`Upper bound`=fmt(hi['main']-trendb))
loo<-sapply(unique(r$geo),function(k){w<-as.numeric(r$geo!=k);w[w==0]<-1e-8;fs$main(w)})
# Graphics, black/white, at print resolution; no intermediate data are delivered.
plotfile<-function(name,w=7,h=3.15){p<-file.path(tmp,paste0(name,'.png'));png(p,width=w,height=h,units='in',res=300,type='cairo',family='Liberation Serif');par(mar=c(3.7,4.0,1,1),mgp=c(2.3,.7,0),cex=1.03);p}
p1<-plotfile('transitions',h=3)
mat<-rbind(c(sum(r$D==0,na.rm=TRUE),sum(r$D==1,na.rm=TRUE),nm),c(tt[2,1],tt[2,2],0))
barplot(t(mat),beside=FALSE,col=c('white','grey65','grey25'),border='black',names.arg=c('Previously unexposed','Previously exposed; adjacent interviews'),ylab='Intervals',ylim=c(0,820))
legend('topright',legend=c('Currently unexposed','Currently exposed','Current interview missed'),fill=c('white','grey65','grey25'),bty='n',cex=.85)
text(c(.7,1.9),c(740,sum(mat[2,])+20),labels=rowSums(mat),cex=.9);dev.off()
p2<-plotfile('effects',w=8,h=3.45);par(mar=c(3.7,11,1,1))
kn<-c('main','history','complete_history','first','reentry','local','ipw');labs<-c('Main: history + covariates','Wave-history only','Complete history','No earlier exposure','Reentry','Local support','Response weighting')
plot(point[kn],rev(seq_along(kn)),xlim=range(c(lo[kn],hi[kn],0)),ylim=c(.5,7.5),yaxt='n',ylab='',xlab='Entry ATT on intentions (0–3 points)',pch=16);axis(2,at=7:1,labels=labs,las=1,cex.axis=.88);segments(lo[kn],7:1,hi[kn],7:1);abline(v=0,lty=2);dev.off()
p3<-plotfile('selection',h=3.3)
plot(qs,sens[,1],type='l',lty=1,ylim=range(sens),xlab='Entry share among missed intervals, q',ylab='Full-risk-set mixture ATT (points)');for(j in 2:5)lines(qs,sens[,j],lty=j);abline(h=0,col='grey50');legend('topleft',legend=paste0('δ = ',ds),lty=1:5,bty='n',ncol=2,cex=.8);dev.off()
# Minimal Office Open XML writer: all narrative, tables and mathematics are native Word objects.
esc<-function(s){s<-gsub('&','&amp;',s,fixed=TRUE);s<-gsub('<','&lt;',s,fixed=TRUE);gsub('>','&gt;',s,fixed=TRUE)}
pendingbreak<-FALSE
parts<-character();add<-function(z)parts<<-c(parts,z)
run<-function(s,size=22,bold=FALSE,font='Liberation Serif',east='Noto Serif CJK SC')paste0('<w:r><w:rPr><w:rFonts w:ascii="',font,'" w:hAnsi="',font,'" w:eastAsia="',east,'"/><w:sz w:val="',size,'"/><w:szCs w:val="',size,'"/>',if(bold)'<w:b/>' else '', '</w:rPr><w:t xml:space="preserve">',esc(s),'</w:t></w:r>')
para<-function(s,size=22,bold=FALSE,align='both',before=0,after=80,indent=TRUE,keep=FALSE){pb<-if(pendingbreak)'<w:pageBreakBefore/>'else'';pendingbreak<<-FALSE;add(paste0('<w:p><w:pPr>',pb,'<w:jc w:val="',align,'"/><w:spacing w:before="',before,'" w:after="',after,'" w:line="336" w:lineRule="auto"/>',if(indent)'<w:ind w:firstLine="440"/>'else'',if(keep)'<w:keepNext/>'else'','<w:widowControl/></w:pPr>',run(s,size,bold,east=if(bold)'Noto Sans CJK SC'else'Noto Serif CJK SC'),'</w:p>'))}
head<-function(s){para(s,25,TRUE,align='left',before=160,after=120,indent=FALSE,keep=TRUE)}
caption<-function(s)para(s,21,TRUE,align='center',after=100,indent=FALSE,keep=TRUE)
note<-function(s)para(s,21,align='left',after=90,indent=FALSE)
ref<-function(s){add(paste0('<w:p><w:pPr><w:jc w:val="both"/><w:ind w:left="380" w:hanging="380"/><w:spacing w:after="75" w:line="280" w:lineRule="auto"/><w:keepLines/><w:widowControl/></w:pPr>',run(s,21),'</w:p>'))}
page<-function(){invisible(NULL)}
mathrun<-function(z)paste0('<m:r><m:rPr><m:sty m:val="p"/></m:rPr><w:rPr><w:rFonts w:ascii="STIX Math" w:hAnsi="STIX Math" w:eastAsia="Noto Serif CJK SC"/><w:sz w:val="22"/></w:rPr><m:t xml:space="preserve">',esc(z),'</m:t></m:r>')
mathxml<-function(s){
 chars<-strsplit(s,'')[[1]];nodes<-character();i<-1
 subchars<-strsplit('₀₁₂₃₄₅₆₇₈₉ᵢⱼₜₛ₋','')[[1]];subvals<-strsplit('0123456789ijts−','')[[1]]
 supchars<-strsplit('⁻¹ᴿ','')[[1]];supvals<-c('−','1','R')
 while(i<=length(chars)){
  ch<-chars[i]
  if(ch=='̂' && length(nodes)>0){k<-length(nodes);nodes[k]<-paste0('<m:acc><m:accPr><m:chr m:val="̂"/></m:accPr><m:e>',nodes[k],'</m:e></m:acc>');i<-i+1;next}
  isub<-ch%in%subchars;isup<-ch%in%supchars
  if((isub||isup)&&length(nodes)>0){cc<-if(isub)subchars else supchars;vv<-if(isub)subvals else supvals;z<-character();while(i<=length(chars)&&chars[i]%in%cc){z<-c(z,vv[match(chars[i],cc)]);i<-i+1};tag<-if(isub)'sSub'else'sSup';slot<-if(isub)'sub'else'sup';k<-length(nodes);nodes[k]<-paste0('<m:',tag,'><m:e>',nodes[k],'</m:e><m:',slot,'>',mathrun(paste(z,collapse='')),'</m:',slot,'></m:',tag,'>');next}
  nodes<-c(nodes,mathrun(ch));i<-i+1
 };paste(nodes,collapse='')
}
frac<-function(n,d)paste0('<m:f><m:fPr><m:type m:val="bar"/></m:fPr><m:num>',mathxml(n),'</m:num><m:den>',mathxml(d),'</m:den></m:f>')
eq<-function(s,num){
 z<-mathxml(s)
 if(num==6)z<-paste0(mathxml('τ̂ᴿ = '),frac('∑ Sᵢₜ Dᵢₜ [ΔYᵢₜ − m̂₀ᴿ(Zᵢₜ)] / π̂ᵢₜ','∑ Sᵢₜ Dᵢₜ / π̂ᵢₜ'))
 if(num==7)z<-paste0(mathxml('τ(q, δ) = τₛ + '),frac('145q','87 + 145q'),mathxml(' δ'))
 if(num==8)z<-paste0(mathxml('τ(m) ∈ ['),frac('111 − 261 − 3m','87 + m'),mathxml(', '),frac('111 + 3m','87 + m'),mathxml(']'))
 add(paste0('<w:p><w:pPr><w:tabs><w:tab w:val="center" w:pos="4592"/><w:tab w:val="right" w:pos="9184"/></w:tabs><w:spacing w:before="110" w:after="150"/><w:keepLines/><w:widowControl/></w:pPr><w:r><w:tab/></w:r><m:oMath>',z,'</m:oMath><w:r><w:tab/></w:r>',run(paste0('(',num,')'),21),'</w:p>'))
}

table<-function(d,widths=NULL){d<-as.data.frame(d,check.names=FALSE);if(is.null(widths))widths<-rep(floor(9200/ncol(d)),ncol(d));widths<-round(widths/sum(widths)*9184);widths[length(widths)]<-9184-sum(widths[-length(widths)]);rows<-rbind(names(d),as.matrix(d));z<-'<w:tbl><w:tblPr><w:tblW w:w="9184" w:type="dxa"/><w:tblBorders><w:top w:val="single" w:sz="10"/><w:bottom w:val="single" w:sz="10"/><w:left w:val="nil"/><w:right w:val="nil"/><w:insideH w:val="nil"/><w:insideV w:val="nil"/></w:tblBorders><w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>'
 z<-paste0(z,paste0('<w:gridCol w:w="',widths,'"/>',collapse=''),'</w:tblGrid>')
 for(i in seq_len(nrow(rows))){z<-paste0(z,'<w:tr><w:trPr><w:cantSplit/>',if(i==1)'<w:tblHeader/>'else'','</w:trPr>');for(j in seq_len(ncol(rows))){z<-paste0(z,'<w:tc><w:tcPr><w:tcW w:w="',widths[j],'" w:type="dxa"/>',if(i==1)'<w:tcBorders><w:bottom w:val="single" w:sz="6"/></w:tcBorders>'else'','<w:tcMar><w:top w:w="70" w:type="dxa"/><w:bottom w:w="70" w:type="dxa"/><w:left w:w="70" w:type="dxa"/><w:right w:w="70" w:type="dxa"/></w:tcMar></w:tcPr><w:p><w:pPr><w:jc w:val="',if(j==1)'left'else'center','"/>',if(i==1)'<w:keepNext/>'else'','<w:spacing w:line="260" w:after="0"/></w:pPr>',run(as.character(rows[i,j]),21,i==1),'</w:p></w:tc>')};z<-paste0(z,'</w:tr>')};add(paste0(z,'</w:tbl>'));add('<w:p><w:pPr><w:keepNext/><w:spacing w:after="0" w:line="20"/></w:pPr></w:p>')}
images<-character()
image<-function(p,w=6.1,h=2.8){images<<-c(images,p);i<-length(images);cx<-round(w*914400);cy<-round(h*914400);add(paste0('<w:p><w:pPr><w:jc w:val="center"/><w:keepNext/><w:spacing w:after="50"/></w:pPr><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="',cx,'" cy="',cy,'"/><wp:docPr id="',i,'" name="Figure ',i,'"/><a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:nvPicPr><pic:cNvPr id="',i,'" name="Figure ',i,'"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="rIdImg',i,'"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="',cx,'" cy="',cy,'"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>'))}
# The report flows continuously; headings, captions and tables stay together.
para('Local Political Repression Exposure and Protest Intentions',35,TRUE,'center',after=150,indent=FALSE)
para('A Panel Study of Reversible Exposure, Adjacent Interviews, and Nonresponse Selection',24,TRUE,'center',after=220,indent=FALSE)
head('Abstract')
para(sprintf('Local political repression may deter protest through risk and costs, or provoke a backlash through anger and collective identification. This study examines %d respondents interviewed by telephone in five follow-up waves from July to November 2018. Three community-repression items define exposure that can begin and end. The risk set comprises %d scheduled adjacent intervals with a previous interview and no previous exposure; persistently unexposed respondents in the same wave with the same recorded exposure history provide counterfactual changes in intentions.',length(ids),nrow(r)))
para(sprintf('Across %d intervals with complete outcomes, the conditional difference estimate for %d entries into exposure is %s points (region-clustered 95%% interval). The treated group changes by %s points, compared with an estimated counterfactual change without entry of %s points. Accounting for response probabilities yields %s points.',sum(r$ok),dm$nt,ci('main'),fmt(dm$treated_change),fmt(dm$counter_change),ci('ipw')))
para(sprintf('Current exposure and outcomes are jointly unknown in %d target risk-set intervals. If 0.25 of nonrespondents enter exposure and their entry effect is 0.5 points below that of interviewed entrants, the mixture effect is %s points. Using only the scale and known observations, the outer envelope for the full-risk-set ATT is [%s, %s] points. Its direction must be read together with the conditional parallel-trends and selection assumptions.',nm,fmt(sens[3,2]),fmt(outer[1]),fmt(outer[2])) )
note('Keywords: political repression; protest intentions; reversible treatment; conditional differences; intermittent nonresponse')
head('1. Research Question and Competing Explanations')
para('The intervention of interest is as follows: when a respondent who previously reported no local repression reports at least one community-repression experience during the next interview interval, how does willingness to join a protest or stay-away in the following week change? The counterfactual is the same respondent continuing to report no exposure in the same wave with a comparable history. The population consists of individuals who have entered telephone follow-up. Effects are aggregated over entry transitions, counting each repeated entry separately.')
para('The deterrence account emphasizes expected punishment and action costs: hearing about or witnessing political intimidation, assault, or property loss raises perceived risk and reduces intentions (Opp and Roehl, 1990). The mobilization account emphasizes moral anger, shared experiences, and dissatisfaction: backlash may increase willingness even when risk rises (Jasper, 1998). The sign of the main result therefore distinguishes the two net effects, while concurrent changes in emotions and risk perceptions help interpret their combination.')
page();head('2. Measurement and Interview Timing')
para('The input contains cleaned baseline observations and five waves of WhatsApp voice interviews. Repression items ask whether, since the last interview, anyone in the community was threatened or intimidated, physically assaulted, or lost business or suffered property destruction because of political beliefs. Responses are no, heard, and seen. Let Qⱼ denote item j: D=1 if any item is heard or seen, and D=0 if all three are no. Treatment includes indirect knowledge and direct witnessing and measures reported exposure to local political repression; the items do not separately verify perpetrator identities.')
eq('Dᵢₜ = 1{ ∑ⱼ 1(Qⱼᵢₜ ∈ {heard, seen}) > 0 }',1)
para('The outcome asks: if a protest or stay-away were organized for a service you care about, how likely would you be to participate in the next week? Responses are 0, not at all likely; 1, a little likely; 2, somewhat likely; and 3, very likely. This is a context-specific action intention. Anger, fear, and expected intimidation use 0–3 scales; beliefs about others protesting use 0–4. Each outcome retains its own scale and is estimated separately.')
caption('Table 1. Interviews, Exposure, and Outcome Observations in Five Waves');table(wave,c(600,1800,1150,1000,1800,1650));note('Note: Interviews, exposure, and missing intentions count person-interviews. Mean intentions use nonmissing responses in each wave on the 0–3 scale. Dates are actual interview month-days in 2018.')
para(sprintf('For interviewed intervals in adjacent scheduled waves, actual interview gaps range from %d to %d days, with a median of %s days. Repression is measured retrospectively over that actual gap, whereas intentions refer to the week after the interview: the exposure and intention windows are temporally ordered. Wave terms absorb common calendar shocks; actual dates establish ordering and interval lengths.',min(allpair$date-allpair$date_p),max(allpair$date-allpair$date_p),fmt(median(as.numeric(allpair$date-allpair$date_p)),0)))
para('The risk set requires response in the previous scheduled wave. Interviews separated by a missed wave are not spliced into a scheduled adjacent interval. After return to interviewing, recalled exposure may span a longer period, so previous missed waves are explicitly recorded as M. A complete-history subsample examines this difference in exposure windows. The baseline lacks a comparable community-exposure item and is not treated as an unexposed wave zero.')
page();head('3. Sample Flow and Reversible Transitions')
para(sprintf('The long file contains %d rows: %d baseline and %d follow-up observations. Respondent-by-wave follow-up keys are unique. One duplicate baseline key belongs to a respondent who never entered follow-up and is therefore not merged into this study; %d follow-up respondents lack a linkable baseline row but remain in follow-up. Baseline age, gender, education, urban residence, and past protest are linked by respondent key. Missing baseline covariates are median-imputed with a missing-record indicator.',nrow(x),nrow(base),nrow(f),sum(bl$missing)))
para(sprintf('A five-wave scheduled skeleton is constructed for %d follow-up respondents. Previous response with D=0 produces %d candidate intervals. Of these, %d have a next-wave interview: %d transitions are 0→1 and %d are 0→0; respectively %d and %d have complete outcome pairs. D and Y remain unknown in the remaining %d intervals.',length(ids),nrow(r),sum(r$R),ntobs,sum(r$D==0,na.rm=TRUE),sum(r$D==1 & r$ok,na.rm=TRUE),sum(r$D==0 & r$ok,na.rm=TRUE),nm))
para(sprintf('In the original baseline party item for the follow-up population, %d respondents identify with the governing party and %d identify with no party; the remainder report other parties, refuse, or lack a record. This description uses the original baseline item, not model-predicted party classifications.',sum(bl$party=='zanupf'),sum(bl$party=='none')))
image(p1,6.1,2.614);caption('Figure 1. Response and Exposure Transitions across Adjacent Intervals')
note('Note: Bar heights count adjacent intervals. The left bar includes all candidate intervals unexposed in the previous wave; the right includes previously exposed intervals with adjacent interviews. Gray shades distinguish current nonexposure, exposure, and nonresponse.')
para(sprintf('Among all adjacent interviewed intervals, %d are exits from exposure (1→0) and %d remain exposed (1→1). They demonstrate reversibility but are not pooled into the entry ATT. Within the risk set, reentry after known earlier exposure is analyzed separately from entry without previously observed exposure; earlier missed waves retain distinct history categories.',tt[2,1],tt[2,2]))
para('History strings follow earlier scheduled waves: 0 denotes nonexposure, 1 exposure, and M a missed interview. The final character in the risk set must be 0. For example, 010 means unexposed in wave one, exposed in wave two, and unexposed in wave three; entry in the next wave is reentry. The string 000 means continuously observed nonexposure only since follow-up began, not an absence of lifetime exposure beforehand.')
page();head('4. Estimand, Identification, and Estimation')
para('Let A indicate response with D=0 in the previous scheduled wave, and S indicate current response with intentions observed in both waves. H is the full recorded exposure-history string; X contains baseline age, gender, education, urban residence, past protest, and a missing-baseline indicator. Write Z=(H,X,Yₜ₋₁,t). The entry ATT among S=1 is estimated first, followed by a separate assessment of transport to the entire A=1 risk set. Potential outcomes hold earlier history fixed and vary only entry in the current interval.')
eq('τₛ = E[ Yₜ(1, H) − Yₜ(0, H) | A = 1, Dₜ = 1, S = 1 ]',2)
para('Identification assumes that, conditional on H, prior intentions, X, and wave, entrants and persistently unexposed respondents would have the same average change in intentions without entry; pretreatment intentions are unaffected by anticipation of future entry. Reported exposure has a consistent meaning within histories, and control trends have support for entrants. Local contemporaneous shocks affecting both exposure and intentions must be absorbed by the comparison design or examined as trend deviations.')
eq('E[ΔYₜ(0) | Dₜ = 1, Z, S = 1] = E[ΔYₜ | Dₜ = 0, Z, S = 1]',3)
para('A linear change model m₀ is fitted among persistently unexposed respondents, using wave-by-full-recorded-history intercepts, prior intentions, and X. It predicts the no-entry trend at each entrant’s history and characteristics. Each entry receives equal weight; actual minus predicted changes are averaged. A difference estimate using only history-cell means illustrates the contribution of predetermined covariate adjustment. Current emotions, risk perceptions, and other contemporaneous political responses are analyzed as outcomes.')
eq('τ̂ₛ = N₁ₛ⁻¹ ∑ [ΔYᵢₜ − m̂₀(Zᵢₜ)]',4)
para(sprintf('The main analysis includes %d entry transitions and %d persistently unexposed transitions, covering %d respondents and %d regions. All %d history cells containing entrants have controls. The control-trend model has rank %d. Unknown regions form one “unrecorded region” cluster. Independent exponential multipliers are assigned to regions in %d draws, refitting all models each time. Standard deviations and t(%d) quantiles yield 95%% intervals; respondent multipliers separately assess the inference unit.',dm$nt,dm$nc,dm$ids,dm$clusters,dm$support,dm$rank,B,dm$clusters-1))
para('Region clustering allows correlated responses among people in the same region; respondent clustering allows repeated entry by the same individual. Multipliers are always positive, retaining comparison support in sparse history cells. Local region-by-wave-by-history controls are reported for their own comparable subsample, with the estimand explicitly tied to that support.')
page();head('5. Entry into Exposure and Protest Intentions')
caption('Table 2. Core Estimates and Comparison Support')
kt<-c('main','history','complete_history','first','reentry','election','later','local','ipw')
labt<-c('Main: history + covariates','Wave-history mean differences','Complete history','First entry, complete history','Reentry, complete history','Wave-two entry','Entry in waves three to five','Local controls within region','Response-probability weighting')
et<-data.frame(check.names=FALSE,`Analysis`=labt,`Entries`=sapply(det[kt],`[[`,'nt'),`Intervals`=sapply(det[kt],`[[`,'n'),`ATT [95% interval]`=sapply(kt,ci));table(et,c(3400,900,1000,2700));note('Note: ATT is in intention-score points. Brackets are 95% intervals from region-multiplier inference. Rows refer to their own supported populations; Section 7 defines transport for response weighting.')
para(sprintf('The main estimate is %s points. Entrants’ actual mean change is %s points and their conditional counterfactual change is %s points; the difference is the net entry effect. Comparing only within the same wave and history yields %s points. The change after predetermined-covariate adjustment reflects group differences in intentions and baseline composition.',ci('main'),fmt(dm$treated_change),fmt(dm$counter_change),ci('history')))
image(p2,6.25,2.6953125);caption('Figure 2. Entry ATT across Analytical Specifications')
note('Note: Horizontal lines are 95% intervals from region-multiplier inference. Each row aggregates its own entry transitions; first entry, reentry, and local-support rows refer to their respective populations. Section 8 analyzes full-risk-set selection.')
page();head('6. Comparability and Parallel-Trends Sensitivity')
caption('Table 3. Predetermined Characteristics of the Main Comparison Groups');table(balance,c(3500,1400,1800,1400));note('Note: Group columns are unweighted means; shares range from 0 to 1. Standardized differences divide the mean difference by the square root of the mean of the two group variances.')
para(sprintf('Within the respondent’s own history cell, %d entries have at least one predetermined covariate outside the observed range of that covariate among controls. The main analysis extends the linear trend function to these records. Other entries satisfy variable-by-variable range support; this diagnostic is distinct from the joint-support assumption.',sum(outsupport)))
para('Table 3 describes comparability using unweighted observations. The main analysis adjusts these predetermined characteristics within wave and history. Baseline past protest uses the original responses yes_once or yes_often. Education uses original category numbers and enters the main model as an ordinal linear covariate. The complete-history subsample removes retrospective windows spanning missed interviews; the reentry subsample retains a conditional interpretation given known past exposure.')
para(sprintf('The testable pretreatment diagnostic is restricted to entries in waves three to five whose two preceding waves were interviewed, unexposed, and had intentions observed. It includes %d future entries and %d intervals, with an estimated difference in earlier intention changes of %s points. Of %d main-analysis entries, %d occur in wave two and lack an earlier comparable follow-up change. The diagnostic therefore covers only this subset of times and entrants.',det$placebo$nt,det$placebo$n,ci('placebo'),dm$nt,det$election$nt))
para('Define b as the additional change in intentions entrants would experience without entry, relative to modeled controls. Conditional parallel trends corresponds to b=0; b>0 attributes some apparent mobilization to an existing differential trend. The adjusted effect and both interval endpoints subtract b.')
eq('τ(b) = τ̂ₛ − b;  CI(b) = [ Lₛ − b, Uₛ − b ]',5)
caption('Table 4. Quantitative Consequences of Parallel-Trends Deviations');table(trendtab,c(3300,1600,1600,1600));note('Note: All values are intention-score points. Adjusted ATT and 95% endpoints subtract the parallel-trends deviation b from the main estimate and endpoints.')
para(sprintf('An additional rise of %s points makes the main point estimate exactly zero. Approximate leave-one-region-out estimates range from [%s, %s] points. The respondent-clustered standard deviation is %s, compared with %s for regions. Fully absorbing region-by-wave-by-history shocks leaves %d entries with local controls and an ATT of %s points.',fmt(point['main']),fmt(min(loo)),fmt(max(loo)),fmt(sd(bid[,'main'])),fmt(se['main']),det$local$nt,ci('local')))
page();head('7. Intermittent Nonresponse and Response Selection')
caption('Table 5. Next-Wave Response in the Candidate Risk Set');table(rsp,c(1100,1400,1400,1400,1700,1700));note('Note: Candidates, interviews, missed interviews, and observed entries count scheduled adjacent intervals. The missed share ranges from 0 to 1.')
caption('Table 6. Prior Information by Interview Response');table(rspcompare,c(4400,2200,2200));note('Note: Means of predetermined information are grouped by next-wave response in candidate intervals. All rows except age and intentions are 0–1 shares.')
para(sprintf('Response R in each candidate interval indicates whether the next scheduled interview exists. The nonresponse proportion is %s; D and Y are both unknown for missed interviews. Within the risk set with observed prior intentions and baseline information, response probabilities π(H,X) are modeled using wave, prior intentions, known earlier exposure, previous missed-wave counts, previous interview counts, and X. Probabilities range from [%s, %s], and the maximum inverse-probability weight among interviewed intervals is %s.',fmt(mean(r$R==0),3),fmt(min(pi,na.rm=TRUE)),fmt(max(pi,na.rm=TRUE)),fmt(max(1/pi[r$R==1],na.rm=TRUE),2)))
para('Transport to the risk set assumes that, conditional on this predetermined information, response is jointly independent of current D and the relevant potential outcomes, with positive response probabilities. Interviewed intervals are reweighted by 1/π while refitting control trends and the mean entrant effect. This adjusts both who is observed entering and their outcome distribution; π is also re-estimated in every multiplier draw.')
eq('τ̂ᴿ = ∑ Sᵢₜ Dᵢₜ [ΔYᵢₜ − m̂₀ᴿ(Zᵢₜ)] / π̂ᵢₜ  ÷  ∑ Sᵢₜ Dᵢₜ / π̂ᵢₜ',6)
para(sprintf('The response-weighted estimate is %s points. There are %d target candidate intervals with observed prior intentions and baseline information; one lacks the current intention item, additionally requiring ignorable item observation conditional on prior information and D. Another %d intervals lack prior intentions, while two lack baseline records and are both missed currently; the latter have no empirical response support. All five remain in full-risk-set counts and bounds. This weighted row is therefore reported separately from unconditional point identification for all 729 intervals.',ci('ipw'),sum(transport),sum(is.na(r$Y_p))))
para(sprintf('Among four interviewed intervals with incomplete outcome pairs, one is an entry with current intention %s and missing prior intention; three are persistently unexposed. The entrant’s current effect lies in [%s, %s] by the outcome scale. The next section incorporates this known entry separately from %d unknown-treatment intervals, rather than coding missed interviews as D=0.',fmt(knownmiss$Y,0),fmt(knownmiss$Y-3,0),fmt(knownmiss$Y,0),nm))
page();head('8. Joint Sensitivity to Unknown Treatment and Outcomes')
para(sprintf('Let q be the fraction entering among %d missed intervals, and τₘ their mean effect. Define δ=τₘ−τₛ. Table 7 temporarily assigns τₛ to the one known entrant lacking a prior outcome, combining %d known entries with %dq potential missed entries. Both q and δ vary as selection parameters.',nm,ntobs,nm))
eq('τ(q, δ) = τₛ + [145q / (87 + 145q)] δ',7)
caption('Table 7. Selection Parameters and Full-Risk-Set Mixture ATT (Points)');table(senstable,c(1550,1150,1300,1300,1300,1300,1300));note('Note: The first column is selection parameter q; unknown entries equal 145q. Both δ and mixture ATT are in points. These are sensitivity point values, not confidence intervals.')
image(p3,6.1,2.875714);caption('Figure 3. Entry among Nonrespondents and Effect Differences')
note('Note: q is the fraction entering exposure among missed intervals; δ is the mean-effect difference between missed and interviewed entrants. Curves show the mixture effect in points under each selection setting.')
para(sprintf('For example, q=0.25 and δ=−0.5 yield a mixture ATT of %s points; q=0.5 and δ=−1 yield %s points. At q=0.25, δ=%s points makes the mixture point estimate zero. Replacing the single known entrant’s effect by its feasible values changes any table point within [(−1−τₛ)/(87+145q), (2−τₛ)/(87+145q)].',fmt(sens[3,2]),fmt(sens[4,1]),fmt(-point['main']*(ntobs+nm*.25)/(nm*.25))))
page();head('9. Feasible Bounds and Mechanism Responses')
para(sprintf('Using only consistency, the 0–3 scale, and current intentions among known entrants, there are %d known entries with current intentions summing to %s. If m missed intervals are entries, their treated and untreated potential intentions both lie in [0,3]. Taking the union over m from 0 to %d yields the full-risk-set ATT outer envelope [%s, %s]. This is a conservative outer envelope of the identified set, not a 95%% confidence interval.',ntobs,fmt(sumy,0),nm,fmt(outer[1]),fmt(outer[2])))
eq('τ(m) ∈ [(111 − 261 − 3m)/(87+m), (111 + 3m)/(87+m)]',8)
para(sprintf('Retaining the conditional-parallel-trends conclusion for 86 outcome-complete entries, assigning [−1,2] to the single entrant lacking a pair and [−3,3] to missed entrants yields the point-estimate mixture envelope [%s, %s] points. This answers a different question from Table 7: the envelope allows extreme selection, whereas the table quantifies specified shifts. Both sets jointly cover missing treatment and outcomes.',fmt(conditional[1]),fmt(conditional[2])))
caption('Table 8. Limited Mechanism Responses at Entry into Exposure')
km<-c('anger','fear','risk','others');mt<-data.frame(check.names=FALSE,`Response`=c('Anger (0–3)','Fear (0–3)','Expected intimidation (0–3)','Others protesting (0–4)'),`Entries`=sapply(det[km],`[[`,'nt'),`Intervals`=sapply(det[km],`[[`,'n'),`Change effect [95% interval]`=sapply(km,ci));table(mt,c(3300,1000,1000,2900));note('Note: Change effects use each response’s original scale. Brackets are 95% intervals from region-multiplier inference. Entry and interval counts use each outcome’s complete pairs.')
para(sprintf('The anger response is %s, fear %s, and expected intimidation %s. These results place mobilizing emotions and perceived risk in a common change-score framework. The response in beliefs about others protesting is %s points. Each response uses its own prior value and complete-pair sample, comparing within wave and history and adjusting the same baseline characteristics.',ci('anger'),ci('fear'),ci('risk'),ci('others')))
para('These estimates provide parallel evidence on multiple responses at exposure (Jasper, 1998; Kuran, 1991). Anger, perceived risk, and intentions are measured in the same interview and are treated as separate outcomes. Mechanism interpretation concerns their joint pattern; the main ATT neither controls for these contemporaneous variables nor decomposes natural indirect effects.')
page();head('10. Conclusion')
para(sprintf('Among adjacent interviewed intervals comparable in recorded history and predetermined characteristics, under conditional parallel trends without exposure, the protest-intention ATT of entering local repression exposure is %s points. Its sign is %s, consistent with net %s; the interval includes both a small negative effect and a larger positive effect. This concerns next-week intention scores and reversible entry transitions, in points rather than actual protest probabilities.',ci('main'),if(point['main']>=0)'positive'else'negative',if(point['main']>=0)'mobilization'else'deterrence'))
para(sprintf('The complete-history estimate is %s points and the reentry estimate %s points. Wave-two entries yield %s points, compared with %s in later waves. These contrasts reveal the time and history composition of the aggregate result and the substantive importance of transition weighting and separate reporting of entries and exits.',ci('complete_history'),ci('reentry'),ci('election'),ci('later')))
para(sprintf('Panel selection directly determines claims for the full risk set. Response weighting yields %s points, transported to 724 candidate intervals with prior intentions and baseline observations under jointly ignorable response and item missingness. Across all 729 candidates, q=0.25 and δ=−0.5 yield a mixture effect of %s points, while the scale-and-observation outer envelope is [%s, %s]. Thus the full-risk-set direction depends jointly on selection assumptions.',ci('ipw'),fmt(sens[3,2]),fmt(outer[1]),fmt(outer[2])))
para(sprintf('A parallel-trends deviation of b=%s points suffices to eliminate the main point estimate. Local common shocks, persistent effects of prior exposure, and reporting-window differences are directly examined through local controls, history stratification, and the complete-history subsample, respectively. Emotion and risk responses accompany the main intention result in describing political-psychological changes after repression. The study links observed entry differences, conditional causal interpretation, and full-risk-set selection parameters in one evidence chain.',fmt(point['main'])))
head('References')
ref('Jasper, J. M. (1998). The emotions of protest: Affective and reactive emotions in and around social movements. Sociological Forum, 13(3), 397–424.')
ref('Kuran, T. (1991). Now out of never: The element of surprise in the East European revolution of 1989. World Politics, 44(1), 7–48.')
ref('Opp, K. D., and Roehl, W. (1990). Repression, micromobilization, and political protest. Social Forces, 69(2), 521–547.')

# Package only the requested scientific report, without logs or auxiliary outputs.
pack<-file.path(tmp,'docx');dir.create(pack);for(z in c('_rels','word','word/_rels','word/media','docProps'))dir.create(file.path(pack,z),recursive=TRUE,showWarnings=FALSE)
writeutf<-function(z,p)writeLines(enc2utf8(z),file.path(pack,p),useBytes=TRUE)
writeutf('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/><Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/><Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/><Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>','[Content_Types].xml')
writeutf('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>','_rels/.rels')
writeutf('<?xml version="1.0" encoding="UTF-8"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Local Political Repression Exposure and Protest Intentions</dc:title><dc:creator>Research report</dc:creator></cp:coreProperties>','docProps/core.xml')
writeutf(paste0('<?xml version="1.0" encoding="UTF-8"?><w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif" w:eastAsia="Noto Serif CJK SC"/><w:sz w:val="22"/><w:lang w:val="en-US" w:eastAsia="zh-CN"/></w:rPr></w:rPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>'),'word/styles.xml')
writeutf('<?xml version="1.0" encoding="UTF-8"?><w:settings xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"><m:mathPr><m:mathFont m:val="STIX Math"/></m:mathPr></w:settings>','word/settings.xml')
writeutf(paste0('<?xml version="1.0" encoding="UTF-8"?><w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:pPr><w:jc w:val="center"/></w:pPr>','<w:fldSimple w:instr="PAGE">',run('1',19),'</w:fldSimple>','</w:p></w:ftr>'),'word/footer1.xml')
rels<-paste0('<Relationship Id="rIdImg',seq_along(images),'" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image',seq_along(images),'.png"/>',collapse='')
writeutf(paste0('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rIdSettings" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/><Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/><Relationship Id="rIdFooter" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>',rels,'</Relationships>'),'word/_rels/document.xml.rels')
sect<-'<w:sectPr><w:footerReference w:type="default" r:id="rIdFooter"/><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1361" w:right="1361" w:bottom="1361" w:left="1361" w:header="500" w:footer="550"/><w:cols w:space="425"/></w:sectPr>'
writeutf(paste0('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"><w:body>',paste(parts,collapse=''),sect,'</w:body></w:document>'),'word/document.xml')
for(i in seq_along(images))file.copy(images[i],file.path(pack,'word/media',paste0('image',i,'.png')))
fonts_zhcn_parts(pack)
oldwd<-getwd();setwd(pack);target<-file.path(out,'repression_study.docx');if(file.exists(target))unlink(target)
status<-utils::zip(target,list.files('.',recursive=TRUE,all.files=TRUE,no..=TRUE),flags='-q -X');setwd(oldwd);if(status!=0)stop('DOCX packaging failed')
# Optional audit output is a user-selected location, outside the delivered report directory.
audit<-arg('--audit',NULL)
if(!is.null(audit))saveRDS(list(point=point,se=se,lo=lo,hi=hi,details=det,risks=r,support=support,wave=wave,response=pi,outer=outer,conditional=conditional,sensitivity=sens,bgeo=bgeo,bid=bid,session=sessionInfo()),audit)
unlink(tmp,recursive=TRUE)
cat('WROTE',target,'\n')
