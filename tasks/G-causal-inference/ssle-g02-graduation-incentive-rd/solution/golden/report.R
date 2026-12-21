# Embedded in each native R DOCX generator: no added runtime dependency.
# Explicit English font and language properties preserve editable native mathematics.
fonts_english_parts <- function(root) {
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
        east<-if(grepl('w:styleId="(Title|Subtitle|Heading[0-9]+)"|w:eastAsia="Noto Sans CJK SC"',q,perl=TRUE))'Noto Sans CJK SC'else'Noto Serif CJK SC'
        nodeprops(q,east)
      })
      s<-transform(s,'<w:rPr>.*?</w:rPr>',function(q)props(q,if(grepl('Noto Sans CJK SC',q,fixed=TRUE))'Noto Sans CJK SC'else'Noto Serif CJK SC'))
    } else if(grepl('<w:p',s,fixed=TRUE)) {
      s<-transform(s,'<w:p>.*?</w:p>',function(p) {
        east<-if(grepl('w:pStyle w:val="(Title|Subtitle|Heading[0-9]+)"',p,perl=TRUE))'Noto Sans CJK SC'else'Noto Serif CJK SC'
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

# Native OOXML writer: self-contained DOCX with editable mathematics and three-line tables.
# All reported numbers come from objects created by analysis.R in the same process.
xml_escape <- function(x) {x<-gsub('&','&amp;',as.character(x),fixed=TRUE);x<-gsub('<','&lt;',x,fixed=TRUE);gsub('>','&gt;',x,fixed=TRUE)}
fmt <- function(x,digits=2) formatC(x,format='f',digits=digits)
pp <- function(x) fmt(100*x)
pval <- function(x) ifelse(x<.001,'<0.001',fmt(x,3))
ci <- function(x) paste0('[',pp(x['lo']),', ',pp(x['hi']),']')
result_row <- function(label,x) c(label,pp(x['est']),ci(x),pval(x['p']))
build_report <- function(path) {
 root <- file.path(work,'docx');dir.create(file.path(root,'word','_rels'),recursive=TRUE)
 dir.create(file.path(root,'_rels'));dir.create(file.path(root,'word','media'))
 file.copy(plotfile,file.path(root,'word','media','heterogeneity.png'))
 body <- character(); next_page <- FALSE
 # Native OMML: structural subscripts, accents, fractions and summation limits.
 mr <- function(t,plain=FALSE) paste0('<m:r><m:rPr><m:sty m:val="',if(plain)'p' else 'i','"/></m:rPr><w:rPr><w:rFonts w:ascii="STIX Math" w:hAnsi="STIX Math"/><w:sz w:val="22"/></w:rPr><m:t>',xml_escape(t),'</m:t></m:r>')
 subm <- function(base,index) paste0('<m:sSub><m:e>',base,'</m:e><m:sub>',index,'</m:sub></m:sSub>')
 acc <- function(base,char) paste0('<m:acc><m:accPr><m:chr m:val="',char,'"/></m:accPr><m:e>',base,'</m:e></m:acc>')
 frac <- function(a,b) paste0('<m:f><m:num>',a,'</m:num><m:den>',b,'</m:den></m:f>')
 summ <- function(index,base) paste0('<m:nary><m:naryPr><m:chr m:val="∑"/><m:limLoc m:val="undOvr"/><m:grow m:val="1"/><m:supHide m:val="1"/></m:naryPr><m:sub>',index,'</m:sub><m:sup/><m:e>',base,'</m:e></m:nary>')
 ybar <- subm(acc(mr('Y'),'̅'),mr('j'))
 zj <- subm(mr('Z'),mr('j')); hj <- subm(mr('H'),mr('j')); hb <- acc(mr('H'),'̅')
 tau <- subm(mr('τ'),mr('s')); tauhat <- subm(acc(mr('τ'),'̂'),mr('s'))
 inline <- c('Yᵢⱼ(z)'=paste0(subm(mr('Y'),mr('ij')),mr('(z)')),'Ȳⱼ(z)'=paste0(ybar,mr('(z)')),'Zⱼ'=zj,'Hⱼ'=hj)
 run <- function(t,bold=FALSE,size=22,font='Noto Serif CJK SC') {
   rawrun <- function(q) paste0('<w:r><w:rPr><w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif" w:eastAsia="',font,'"/><w:sz w:val="',size,'"/>',if(bold)'<w:b/>' else '', '</w:rPr><w:t xml:space="preserve">',xml_escape(q),'</w:t></w:r>')
   txt <- rawrun(t)
   for(k in names(inline)) txt <- gsub(k,paste0('</w:t></w:r><m:oMath>',inline[[k]],'</m:oMath><w:r><w:rPr><w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif" w:eastAsia="',font,'"/><w:sz w:val="',size,'"/></w:rPr><w:t xml:space="preserve">'),txt,fixed=TRUE)
   txt
 }
 para <- function(t,style='Normal',align='both',indent=TRUE) {
 sizes<-c(Title=32,Subtitle=24,Heading1=25,Caption=21,Note=19,Reference=19,Normal=22)
 body <<- c(body,paste0('<w:p><w:pPr>',if(next_page)'<w:pageBreakBefore/>' else '', '<w:pStyle w:val="',style,'"/><w:jc w:val="',align,'"/>',if(indent && style=='Normal')'<w:ind w:firstLine="440"/>' else if(style=='Reference')'<w:ind w:left="440" w:hanging="440"/>' else '', '</w:pPr>',run(t,bold=style %in% c('Title','Heading1','Caption'),size=unname(sizes[style]),font=if(style %in% c('Title','Heading1'))'Noto Sans CJK SC' else 'Noto Serif CJK SC'),'</w:p>'));next_page<<-FALSE
 }
 heading <- function(t) para(t,'Heading1','left',FALSE)
 note <- function(t) para(t,'Note','both',FALSE)
 # No forced section pagination: headings flow with their following paragraphs.
 equation <- function(t) {
 num <- sub('.*(\\([0-9]+\\))$', '\\1', t)
 key <- as.integer(gsub('[()]','',num))
 hdev <- paste0(mr('('),hj,mr(' − '),hb,mr(')'))
 math <- switch(key,
   paste0(mr('max',TRUE),mr(' U(e,s | a,Z) = (V + ZB) p(a,e,s) − c(e,s)')),
   paste0(tau,mr(' = '),frac(mr('1'),mr('39')),summ(mr('j'),paste0(mr('['),ybar,mr('(1) − '),ybar,mr('(0)]')))),
   paste0(ybar,mr(' = α + τ'),zj,mr(' + β'),hdev,mr(' + γ'),zj,hdev,mr(' + '),subm(mr('ε'),mr('j'))),
   paste0(tauhat,mr(' = '),summ(paste0(mr('j : '),zj,mr(' = 1')),frac(ybar,mr('20'))),mr(' − '),summ(paste0(mr('j : '),zj,mr(' = 0')),frac(ybar,mr('19')))))
 body<<-c(body,paste0('<w:tbl><w:tblPr><w:tblW w:w="9000" w:type="dxa"/><w:tblLayout w:type="fixed"/><w:tblBorders><w:top w:val="nil"/><w:bottom w:val="nil"/><w:left w:val="nil"/><w:right w:val="nil"/><w:insideH w:val="nil"/><w:insideV w:val="nil"/></w:tblBorders></w:tblPr><w:tblGrid><w:gridCol w:w="8200"/><w:gridCol w:w="800"/></w:tblGrid><w:tr><w:trPr><w:cantSplit/></w:trPr><w:tc><w:tcPr><w:tcW w:w="8200" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr><w:p><w:pPr><w:jc w:val="center"/><w:spacing w:before="100" w:after="100" w:line="360" w:lineRule="atLeast"/></w:pPr><m:oMath>',math,'</m:oMath></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="800" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr><w:p><w:pPr><w:jc w:val="right"/></w:pPr>',run(num),'</w:p></w:tc></w:tr></w:tbl>'))
 }

 table <- function(title,headers,rows,widths=NULL) {
 para(title,'Caption','center',FALSE)
 n<-length(headers);if(is.null(widths)) widths<-c(3500,rep(floor(5500/(n-1)),n-1))
 cell <- function(t,j,header=FALSE,last=FALSE) paste0('<w:tc><w:tcPr><w:tcW w:w="',widths[j],'" w:type="dxa"/>',if(header || last)paste0('<w:tcBorders><w:bottom w:val="single" w:sz="',if(header)'5' else '9','" w:color="000000"/></w:tcBorders>') else '', '</w:tcPr><w:p><w:pPr><w:pStyle w:val="TableText"/><w:keepNext/><w:jc w:val="',if(j==1)'left' else 'center','"/></w:pPr>',run(t,header,size=20),'</w:p></w:tc>')
 tr <- function(vals,header=FALSE,last=FALSE) paste0('<w:tr><w:trPr><w:cantSplit/>',if(header)'<w:tblHeader/>' else '', '</w:trPr>',paste(vapply(seq_len(n),function(j)cell(vals[j],j,header,last),character(1)),collapse=''),'</w:tr>')
 content<-paste0('<w:tbl><w:tblPr><w:tblW w:w="9000" w:type="dxa"/><w:tblLayout w:type="fixed"/><w:tblBorders><w:top w:val="single" w:sz="9"/><w:left w:val="nil"/><w:right w:val="nil"/><w:bottom w:val="nil"/><w:insideH w:val="nil"/><w:insideV w:val="nil"/></w:tblBorders><w:tblCellMar><w:top w:w="65" w:type="dxa"/><w:bottom w:w="65" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>',paste0('<w:gridCol w:w="',widths,'"/>',collapse=''),'</w:tblGrid>',tr(headers,TRUE),paste(vapply(seq_len(nrow(rows)),function(i)tr(rows[i,],last=i==nrow(rows)),character(1)),collapse=''),'</w:tbl>')
 body<<-c(body,content)
 }
 # Narrative section 1
 para('Do Achievement-Award Invitations Raise Graduation Eligibility?','Title','center',FALSE)
 para('Causal evidence on randomized school invitations, prior achievement, and examination responses','Subtitle','center',FALSE)
 para('Abstract','Heading1','left',FALSE)
 para(paste0('Whether achievement awards in low-performing schools enable more students to become eligible for graduation depends on whether incentives reach examination decisions that students can adjust. Using administrative observations from three cohorts, this study focuses on the 2001 cohort, defines treatment as a school receiving an invitation, and estimates the equal-school-weighted intention-to-treat effect (ITT) for all 39 observed schools. The primary eligibility outcome was recorded in June 2001. The unadjusted ITT is ',pp(results['raw','est']),' percentage points, with a 95% interval of ',ci(results['raw',]),'; adjustment for the 2000 cohort school eligibility rate yields ',pp(results['hist00','est']),' percentage points, with an interval of ',ci(results['hist00',]),'. The estimate for 36 schools in 18 intact original pairs is ',pp(paired['est']),' percentage points, with an exact randomization-test p-value of ',pval(paired['p_exact']),'. Joint evidence of differences by gender and pre-intervention achievement is weak; the positive point estimate for examination attempts exceeds the changes in the selected subject requirements. The study finds a positive but imprecisely estimated average effect, without stable evidence of differentiated responses.'))
 note('Keywords: educational incentives; randomized school invitations; intention-to-treat effect; equal school weights; few-cluster inference')
 heading('1. Research question and incentive mechanism')
 para('Graduation eligibility depends jointly on accumulated credits and subject requirements. A program rewarding final eligibility changes the returns to several choices at once: whether to attempt more examinations, whether to concentrate preparation on key subjects, and whether to complete eligibility requirements that were previously nearly satisfied. Eligibility and examination responses should therefore be considered within the same causal question.')
 para('Let prior achievement be a, preparation effort e, examination arrangements s, the probability of eligibility p(a,e,s), the near-term award B, the subjective value of further education V, and effort costs c(e,s). A simplified decision problem is:')
 equation('max U(e,s | a,Z) = (V + ZB) p(a,e,s) − c(e,s)      (1)')
 para('When costs increase and effort raises the probability of success, an award increases the marginal return to preparation and changes in examination arrangements. Students close to eligibility requirements may be more able to convert additional effort into eligibility; those with very weak preparation may still face a large credit shortfall. Gender differences depend on the combination of prior achievement, costs, and the school environment and are examined as a limited empirical heterogeneity question. The evidence is organized around the total effect on eligibility, with examination responses treated as secondary outcomes having their own potential outcomes.')
 # Narrative section 2
 heading('2. Institutional setting, data, and measurement')
 para('The program initially invited 20 of 40 low-performing schools at random. Schools were first matched into 20 pairs using 1999 administrative eligibility rates, and one school within each pair was randomly invited. One control school closed before assignment was announced, leaving 20 invited and 19 control schools in the observed data. Program information was provided in January 2001, and the main examinations took place in June. Five invited schools did not cooperate or complete the procedures on time; they remain included according to their initial invitations.')
 para('The three datasets are repeated cross-sections for the 1999, 2000, and 2001 cohorts. School identifiers link historical observations across cohorts, whereas student identifiers are valid only within each file. The administrative records have already been processed. Parental education and sibling counts include records imputed using means by gender and school type; original missingness indicators are unavailable. All eligibility observations are used, and the processed family variables describe sample composition.')
 rr<-do.call(rbind,lapply(names(d),function(yr) {
 t<-d[[yr]];q<-s[[yr]]
 c(yr,nrow(t),nrow(q),sum(t$treated==1),pp(mean(q$zakaibag[q$treated==1])),pp(mean(q$zakaibag[q$treated==0])))
 }))
 table('Table 1. Cohort observations and equal-school-weighted eligibility rates',c('Cohort','Students','Schools','Students in invited schools','Invited rate (%)','Control rate (%)'),rr,c(1050,1100,1100,1600,2075,2075))
 note('Note: Each cohort includes 20 invited and 19 control schools. Group rates are arithmetic means of school eligibility rates within each group. Students in invited schools are counts of students, not assignment units. The rate calculated from the 1999 records is a historical measure, not a replacement for the administrative rate used for matching at assignment.')
 para(paste0('The 2001 cohort contains ',nrow(z),' students: ',sum(z$boy==0),' girls and ',sum(z$boy==1),' boys. The student-level eligibility rate is ',pp(mean(z$zakaibag)),'%, compared with ',pp(mean(a$y)),'% under equal school weights. School sizes range from ',min(a$n),' to ',max(a$n),' students, so the two weighting schemes address different policy questions.'))
 para(paste0('Prior achievement is the credit-weighted average score from examinations taken before the program. Students who had not previously attempted examinations are coded 0; the 2000 and 2001 cohorts contain ',zero['2000'],' and ',zero['2001'],' such students, respectively. Prior achievement in the 1999 file contains no usable measurement, so only its school eligibility history is used. The stratification threshold is fixed at the median prior score in the 2000 cohort, ',fmt(cutoff,5),' points. Scores below the threshold define the lower-achievement group; scores at or above it define the higher-achievement group, with ties kept together. The lower- and higher-achievement groups in 2001 contain ',sum(z$high==0),' and ',sum(z$high==1),' students, respectively.'))
 para(paste0('In the 2000 cohort, mean paternal education at the student level is ',fmt(mean(d[['2000']]$educav)),' years, maternal education is ',fmt(mean(d[['2000']]$educem)),' years, and the sibling count is ',fmt(mean(d[['2000']]$m_ahim)),'. In the 2001 cohort, students in Arab schools account for ',pp(mean(z$semarab)),'% and those in religious schools for ',pp(mean(z$semrel)),'%. These variables describe the composition of observed students.'))
 para('The primary outcome is graduation eligibility in June. The three selected secondary outcomes are attempting at least 20 credits, meeting the mathematics requirement, and meeting the language-writing requirement, capturing examination scope and completion of key subjects. School rates are constructed from the supplied binary observations for all three outcomes, retaining schools with zero outcomes.')
 # Narrative section 3
 heading('3. Counterfactuals, estimands, and inference')
 para('Let Zⱼ indicate whether school j was invited, Yᵢⱼ(z) denote the eligibility outcome of a student in that school and cohort under invitation status z, and Ȳⱼ(z) denote the school eligibility rate. The primary scientific target is the average change in school eligibility rates across the 39 observed schools, weighting schools equally. Teacher, peer, and organizational responses induced by the invitation are all included in the total effect.')
 equation('τₛ = (1 / 39) ∑ⱼ [Ȳⱼ(1) − Ȳⱼ(0)]            (2)')
 para('Random invitation provides the basis for counterfactual comparison. Interpretation assumes that closure and sample retention are independent of invitation assignment, that invitations did not selectively alter cohort composition, that between-school interference does not affect this comparison, and that eligibility and pre-intervention achievement are valid measures. Adjustment uses only historical or pre-intervention information, and all invited schools are retained throughout.')
 para('The primary estimator is the mean school rate among invited schools minus that among control schools: a school-level Hájek difference in means. The main table also reports historical adjustment using the 2000 cohort school eligibility rate, centered at the school mean in the target sample and fully interacted with invitation (Lin, 2013). The treatment coefficient gives the average difference at a common covariate distribution.')
 equation('Ȳⱼ = α + τZⱼ + β(Hⱼ − H̄) + γZⱼ(Hⱼ − H̄) + εⱼ     (3)')
 para('Hⱼ is the 2000 cohort school eligibility rate; full interaction permits different historical slopes in the two groups. The 39-school comparison uses the small-sample CR2 covariance correction and Satterthwaite degrees of freedom (Bell and McCaffrey, 2002; Pustejovsky and Tipton, 2018), reporting two-sided 95% t intervals and p-values. Dependence groups follow the available analysis coding: each of 18 intact original pairs is one group, and the three schools coded 7 form one group. Variance estimation thus uses 19 groups. The merged group accommodates dependence only; assignment still derives from the original 20-pair design. These intervals use approximate few-cluster inference.')
 para(sprintf('The %d-school support check excludes the schools coded 7 and retains %d intact original pairs. Within-pair eligibility-rate differences are averaged equally, with a t interval based on those differences. The randomization test enumerates all %s within-pair flips, using the absolute mean pair difference to test the sharp null of no invitation effect in any school. This test covers only the intact-pair support.', paired['schools'], P, format(length(patterns),big.mark=',',trim=TRUE)))
 para('The student-weighted sensitivity analysis weights school rates by enrollment, producing the student eligibility rate in the invited group minus that in the control group; its weighting unit is students rather than schools. A separate cross-cohort change-score analysis uses school eligibility rates in 2001 minus those in 2000 as the outcome. Its interpretation additionally requires equal mean untreated changes and comparable composition across groups. The primary identification basis remains the cross-sectional comparison under randomized invitation.')
 para('Heterogeneity is restricted to gender and prior achievement. Subgroup estimates weight equally the schools containing students in that subgroup and use the same historical adjustment. Between-group differences are tested on common school support, using the within-school difference in subgroup eligibility rates as the outcome. The two difference tests form one Holm-adjustment family; the three examination responses form a separate family (Holm, 1979).')
 # Narrative section 4
 heading('4. Average causal effects on graduation eligibility')
 rows<-rbind(result_row('39 schools: unadjusted (primary)',results['raw',]),result_row('39 schools: 2000-history adjustment',results['hist00',]),result_row('36 schools: 18 intact original pairs',paired),result_row('39 schools: student-weighted',results['student',]))
 table('Table 2. Invitation ITT on graduation eligibility',c('Estimand and specification','Effect (pp)','95% interval','p-value'),rows,c(3700,1500,2500,1300))
 note(sprintf('Note: The first two rows weight schools equally without using school size. The %d-school result weights intact pairs equally and includes %s students. Its row p-value is from the paired-difference t test; the exact sharp-null test p-value is reported in the text. The student-weighted row has a distinct target.', paired['schools'], format(paired['students'],big.mark=',',trim=TRUE)))
 para(paste0('The unadjusted 39-school estimate is ',pp(results['raw','est']),' percentage points. The equal-school-weighted eligibility rate is ',pp(mean(a$y[a$treated==0])),'% in control schools and ',pp(mean(a$y[a$treated==1])),'% in invited schools. The 95% interval ranges from ',pp(results['raw','lo']),' to ',pp(results['raw','hi']),' percentage points, including both zero and substantively important increases. The school-level comparison gives a positive point estimate while retaining considerable sampling uncertainty.'))
 para(paste0('After including the 2000 historical eligibility rate and allowing different historical slopes across groups, the estimate is ',pp(results['hist00','est']),' percentage points, with a standard error of ',pp(results['hist00','se']),' percentage points and effective degrees of freedom of ',fmt(results['hist00','df'],1),'. The adjusted interval is ',ci(results['hist00',]),', p=',pval(results['hist00','p']),'. Historical adjustment changes how school composition is compared across groups, while the effect remains positive in direction.'))
 para(paste0('The estimate in the intact-original-pair sample is ',pp(paired['est']),' percentage points, with a 95% interval of ',ci(paired),'; the enumeration-test p-value is ',pval(paired['p_exact']),'. The 18 within-pair differences have a positive center consistent with the 39-school difference in means. Their target population comprises 36 schools; the primary question covering all observed schools is still answered by the 39-school results.'))
 para(paste0('The student-weighted estimate is ',pp(results['student','est']),' percentage points, with a 95% interval of ',ci(results['student',]),'. Relative to the equal-school-weighted result, the smaller student-weighted point estimate indicates that smaller schools contribute more to the equal-school-weighted comparison. If the policy target is improvement in the average school, equal school weights are appropriate; if it is the eligibility probability of the average enrolled student, student weights are closer to that target.'))
 para('This evidence most clearly points toward a positive average change, while its precision allows both zero and large positive effects. The main conclusion rests on an explicitly defined equal-school-weighted target. Subsequent subgroup and response results describe the internal structure of that average change.')
 # Narrative section 5
 heading('5. Gender and pre-intervention achievement')
 para(sprintf('Girls and boys appear in %d and %d schools, respectively; %d schools contain both. The lower- and higher-achievement groups cover %d and %d schools, respectively. Figure 1 shows equal-school-weighted estimates adjusted for 2000 history on each support, with individual 95%% intervals. The overall row is the adjusted %d-school result.', hetero['girls','schools'], hetero['boys','schools'], contrasts['gender','schools'], hetero['lower','schools'], hetero['upper','schools'], results['hist00','schools']))
 body<-c(body,paste0('<w:p><w:pPr><w:keepNext/><w:jc w:val="center"/><w:spacing w:line="240" w:lineRule="auto"/></w:pPr><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="5715000" cy="3007895"/><wp:docPr id="1" name="Heterogeneity confidence intervals"/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="0" name="heterogeneity.png"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="rIdImage1"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="5715000" cy="3007895"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>'))
 para('Figure 1. Equal-school-weighted ITT and subgroup estimates','Caption','center',FALSE)
 note('Note: Points are equal-school-weighted invitation effects adjusted for the 2000 cohort history; horizontal lines are individual 95% confidence intervals, and the vertical dashed line denotes zero effect. Units are percentage points. The intervals are not interpreted as simultaneous coverage across rows.')
 table('Table 3. Effect differences on common school support',c('Contrast','Difference (pp)','95% interval','Holm p-value'),rbind(c('Girls minus boys',pp(contrasts['gender','est']),ci(contrasts['gender',]),pval(contrast_holm['gender'])),c('Higher minus lower achievement',pp(contrasts['achievement','est']),ci(contrasts['achievement',]),pval(contrast_holm['achievement']))),c(3300,1600,2600,1500))
 note('Note: Differences use the school support common to both groups and are measured in percentage points. The 95% intervals are individual intervals; p-values for the two difference tests are Holm-adjusted.')
 para(paste0('The ITTs for girls and boys on their respective supports are ',pp(hetero['girls','est']),' and ',pp(hetero['boys','est']),' percentage points; those for the lower- and higher-achievement groups are ',pp(hetero['lower','est']),' and ',pp(hetero['upper','est']),' percentage points. The higher-achievement point estimate is larger, consistent in direction with greater responsiveness among students closer to eligibility requirements, but its interval is also wider.'))
 para(paste0('Formal difference tests restrict comparisons to common schools. Girls minus boys is ',pp(contrasts['gender','est']),' percentage points, and higher minus lower achievement is ',pp(contrasts['achievement','est']),' percentage points; the Holm-adjusted p-values are ',pval(contrast_holm['gender']),' and ',pval(contrast_holm['achievement']),', respectively. These comparisons do not precisely establish gender or achievement differences. Together with the overall estimate, the limited subgroup results suggest directional patterns rather than a stable pattern of targeted benefits.'))
 # Narrative section 6
 heading('6. Examination responses and observable implications of the mechanism')
 para('Eligibility awards can operate through additional examination attempts, greater success in existing attempts, or completion of subject requirements. This study selects the 20-credit attempt threshold and fulfillment of mathematics and language-writing requirements, directly estimating the invitation ITT among all 2001 students. All three outcomes retain the 39-school, equal-school-weighted target and use the same 2000 eligibility-history adjustment.')
 table('Table 4. Selected examination responses: 39 schools, history-adjusted',c('Outcome','Effect (pp)','95% interval','Holm p-value'),rbind(c('Attempted at least 20 credits',pp(response['att20','est']),ci(response['att20',]),pval(response_holm[1])),c('Met mathematics requirement',pp(response['achv_math','est']),ci(response['achv_math',]),pval(response_holm[2])),c('Met language-writing requirement',pp(response['achv_hib','est']),ci(response['achv_hib',]),pval(response_holm[3]))),c(3300,1600,2600,1500))
 stopifnot(all(response[,'students']==nrow(z)), all(response[,'schools']==nrow(a)))
 note(sprintf('Note: The 95%% intervals are individual CR2 intervals; p-values are Holm-adjusted across the three responses. Each outcome includes %s students in %d schools.', format(response[1,'students'],big.mark=',',trim=TRUE), response[1,'schools']))
 para(paste0('The effect on attempting at least 20 credits is ',pp(response['att20','est']),' percentage points, the largest of the three point estimates. The effect on meeting the mathematics requirement is ',pp(response['achv_math','est']),' percentage points, and that on language writing is ',pp(response['achv_hib','est']),' percentage points. After multiple-comparison adjustment, the smallest p-value is ',pval(min(response_holm)),'. The center of the examination-attempt estimate is positive, whereas changes in the two subject requirements are smaller. Overall, the behavioral evidence does not yet show a clear, consistent chain of responses.'))
 para('This mechanism discussion rests on the direction and precision of several outcomes. Examination attempts and subject completion are both possible program responses and choices or states related to graduation eligibility. Separate invitation effects are estimated for all three to preserve a total-effect interpretation. The eligibility-analysis sample is always defined by pre-intervention and assignment information.')
 heading('7. Historical adjustment and limited robustness analyses')
 table('Table 5. Sensitivity specifications for the equal-school-weighted target',c('Specification','Effect (pp)','95% interval','p-value'),rbind(result_row('1999 eligibility-history adjustment',results['hist99',]),result_row('2000 history + score + female share',results['expanded',]),result_row('School-rate change: 2001−2000',change_est),result_row('School-level HC2 (ignoring pair dependence)',results['schoolHC2',])),c(3700,1500,2500,1300))
 note('Note: Expanded adjustment centers all covariates and includes invitation interactions. Change-score analysis requires common untreated changes and comparable composition. School-level HC2 is only a variance-structure sensitivity check; main inference continues to use 19 dependence groups.')
 para(paste0('Point estimates are positive across adjustment specifications. The expanded-adjustment estimate is ',pp(results['expanded','est']),' percentage points, and the change-score estimate is ',pp(change_est['est']),' percentage points. Deleting each dependence group in turn and recentering the fitted model gives 2000-history-adjusted estimates ranging from ',pp(min(loo)),' to ',pp(max(loo)),' percentage points. Using the 2001 cohort median of ',fmt(median(z$lagscore),2),' points as an alternative threshold yields a higher-achievement estimate of ',pp(alt_est['est']),' percentage points, with an interval of ',ci(alt_est),'. These results indicate a relatively stable central direction, while precision and effect magnitude depend on the particular comparison.'))
 # Narrative section 7
 heading('8. Conclusion')
 para(paste0('For the 39 observed low-performing schools, random invitation to an achievement-award program is associated with a positive change in graduation eligibility. The primary equal-school-weighted estimate is ',pp(results['raw','est']),' percentage points, and the history-adjusted estimate is ',pp(results['hist00','est']),' percentage points. Both 95% intervals include zero; the intact-original-pair randomization check also gives a positive but imprecise result. The plausible range of average effects includes both very small changes and policy-relevant improvements.'))
 para('School size affects policy aggregation: student weighting produces a smaller point estimate than equal school weighting. Thus, when discussing award resources targeted to schools, specifying whether the target is the average school or the average student is an important part of interpreting policy benefits. All five noncooperating schools remain in the invited group, so the estimate corresponds to the policy process of actually issuing invitations.')
 para('The limited subgroup analysis gives a larger point estimate for the higher-achievement group, and the estimate for girls exceeds that for boys; adjusted difference tests on common support remain imprecise. Among the three examination responses, attempting 20 credits has the largest point estimate, while subject-completion changes are smaller. Taken together, the average effects, heterogeneity, and examination responses indicate a positive but still imprecise invitation effect and weak evidence of differentiated mechanisms.')
 heading('Technical supplement: constructing comparisons from school rates')
 para('Eligibility rates are first calculated within each school using all students in that cohort, and then averaged equally across schools within invitation groups. Weights in the unadjusted difference in means are 1/20 for invited schools and −1/19 for control schools. Student weighting instead gives each school a within-group weight equal to its enrollment divided by total group enrollment. Both use the same student outcome records; the difference is the policy aggregation unit.')
 equation('τ̂ₛ = ∑ⱼ:Zⱼ=1 Ȳⱼ / 20 − ∑ⱼ:Zⱼ=0 Ȳⱼ / 19       (4)')
 para('The covariate center for historical adjustment is the school mean on the support being estimated. With invitation interactions included, the treatment coefficient is the difference between the two fitted counterfactuals evaluated at that common center. For between-group difference tests, a within-school subgroup-rate difference is first constructed and then explained by school invitation, keeping school support identical on both sides of the comparison.')
 para('CR2 constructs the covariance matrix from outer products of group residuals after small-sample leverage correction. The Satterthwaite method derives effective degrees of freedom from contributions to the variance of the linear contrast. The intact-pair analysis instead treats the 18 independent pair differences as the basic observations: the t interval measures the mean difference, whereas enumeration measures how extreme the observed statistic is under the sharp null. Each inference procedure corresponds to an explicit target and null hypothesis.')
 heading('References')
 para('Bell, R. M., and D. F. McCaffrey. 2002. Bias Reduction in Standard Errors for Linear Regression with Multi-Stage Samples. Survey Methodology, 28(2): 169–181.','Reference','left',FALSE)
 para('Holm, S. 1979. A Simple Sequentially Rejective Multiple Test Procedure. Scandinavian Journal of Statistics, 6(2): 65–70.','Reference','left',FALSE)
 para('Lin, W. 2013. Agnostic Notes on Regression Adjustments to Experimental Data: Reexamining Freedman’s Critique. Annals of Applied Statistics, 7(1): 295–318.','Reference','left',FALSE)
 para('Pustejovsky, J. E., and E. Tipton. 2018. Small-Sample Methods for Cluster-Robust Variance Estimation and Hypothesis Testing in Fixed Effects Models. Journal of Business & Economic Statistics, 36(4): 672–683.','Reference','left',FALSE)
 ns <- 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"'
 sect <- '<w:sectPr><w:footerReference w:type="default" r:id="rIdFooter"/><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1417" w:right="1417" w:bottom="1417" w:left="1417" w:header="500" w:footer="650"/></w:sectPr>'
 doc<-paste0('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document ',ns,'><w:body>',paste(body,collapse=''),sect,'</w:body></w:document>')
 styles <- '<?xml version="1.0" encoding="UTF-8"?><w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif" w:eastAsia="Noto Serif CJK SC"/><w:sz w:val="22"/><w:color w:val="000000"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="80" w:line="360" w:lineRule="atLeast"/><w:widowControl/></w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style><w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:pPr><w:spacing w:before="60" w:after="200"/></w:pPr><w:rPr><w:rFonts w:eastAsia="Noto Sans CJK SC"/><w:b/><w:sz w:val="32"/></w:rPr></w:style><w:style w:type="paragraph" w:styleId="Subtitle"><w:name w:val="Subtitle"/><w:pPr><w:spacing w:after="220"/></w:pPr><w:rPr><w:sz w:val="24"/></w:rPr></w:style><w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:pPr><w:keepNext/><w:spacing w:before="160" w:after="120"/></w:pPr><w:rPr><w:rFonts w:eastAsia="Noto Sans CJK SC"/><w:b/><w:sz w:val="25"/></w:rPr></w:style><w:style w:type="paragraph" w:styleId="Caption"><w:name w:val="Caption"/><w:pPr><w:keepNext/><w:spacing w:before="120" w:after="100"/></w:pPr><w:rPr><w:b/><w:sz w:val="21"/></w:rPr></w:style><w:style w:type="paragraph" w:styleId="Note"><w:name w:val="Note"/><w:pPr><w:spacing w:after="90" w:line="260" w:lineRule="atLeast"/></w:pPr><w:rPr><w:sz w:val="19"/></w:rPr></w:style><w:style w:type="paragraph" w:styleId="TableText"><w:name w:val="Table Text"/><w:pPr><w:spacing w:after="0" w:line="260" w:lineRule="atLeast"/></w:pPr><w:rPr><w:sz w:val="20"/></w:rPr></w:style><w:style w:type="paragraph" w:styleId="Reference"><w:name w:val="Reference"/><w:pPr><w:keepLines/><w:spacing w:after="70" w:line="260" w:lineRule="atLeast"/></w:pPr><w:rPr><w:sz w:val="19"/></w:rPr></w:style></w:styles>'
 rels<-'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/><Relationship Id="rIdSettings" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/><Relationship Id="rIdImage1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/heterogeneity.png"/><Relationship Id="rIdFooter" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/></Relationships>'
 types<-'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/><Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/><Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/></Types>'
 footer<-paste0('<?xml version="1.0" encoding="UTF-8"?><w:ftr ',ns,'><w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> PAGE </w:instrText></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>')
 writeLines('<?xml version="1.0" encoding="UTF-8"?><w:settings xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"><m:mathPr><m:mathFont m:val="STIX Math"/></m:mathPr></w:settings>',file.path(root,'word','settings.xml'),useBytes=TRUE)
 writeLines(doc,file.path(root,'word','document.xml'),useBytes=TRUE)
 writeLines(styles,file.path(root,'word','styles.xml'),useBytes=TRUE)
 writeLines(rels,file.path(root,'word','_rels','document.xml.rels'),useBytes=TRUE)
 writeLines(types,file.path(root,'[Content_Types].xml'),useBytes=TRUE)
 writeLines(footer,file.path(root,'word','footer1.xml'),useBytes=TRUE)
 writeLines('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',file.path(root,'_rels','.rels'))
  fonts_english_parts(root)
 old<-getwd();setwd(root);on.exit(setwd(old),add=TRUE)
 # Standard system zip, using relative paths and explicit hidden relationship member.
 files<-c('[Content_Types].xml','_rels/.rels',list.files('word',recursive=TRUE,all.files=TRUE,full.names=TRUE))
 if(file.exists(path)) unlink(path)
 zip(path,files=files,flags='-q -X');stopifnot(file.exists(path),file.info(path)$size>10000)
}
