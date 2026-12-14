import os, re, json, tempfile, time, hmac
from collections import defaultdict, deque
from flask import Flask, request, jsonify, render_template_string
from werkzeug.utils import secure_filename
from werkzeug.middleware.proxy_fix import ProxyFix

app = Flask(__name__)
# Render sits behind a proxy; this makes request.remote_addr the visitor's real IP
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)

# Only people who know ACCESS_CODE can use the Gemini-powered features.
ACCESS_CODE = os.getenv('ACCESS_CODE', '').strip()
_hits = defaultdict(deque)

def _rate_limited(bucket, limit, window_seconds):
    ip = request.remote_addr or 'unknown'
    now = time.time()
    q = _hits[(bucket, ip)]
    while q and now - q[0] > window_seconds:
        q.popleft()
    if len(q) >= limit:
        return True
    q.append(now)
    return False

def _code_ok(code):
    if not ACCESS_CODE:
        return False
    return hmac.compare_digest((code or '').encode('utf-8'), ACCESS_CODE.encode('utf-8'))
app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024

ALLOWED = {'pdf', 'docx', 'txt'}

# Models tried in order: env override first, then known-good fallbacks.
# If one model is retired/unavailable (404), the next is attempted automatically.
FALLBACK_MODELS = ['gemini-3.6-flash', 'gemini-3.5-flash', 'gemini-2.5-flash']

def _model_candidates():
    configured = os.getenv('GEMINI_MODEL', '').strip()
    cands = [configured] if configured else []
    for m in FALLBACK_MODELS:
        if m not in cands:
            cands.append(m)
    return cands
ROLE_KEYWORDS = {
    'Java Developer': ['java','spring','spring boot','hibernate','sql','rest api','git','maven','oop'],
    'Python Developer': ['python','django','flask','fastapi','sql','pandas','numpy','git','api'],
    'Frontend Developer': ['html','css','javascript','react','responsive','git','figma','api'],
    'Full Stack Developer': ['html','css','javascript','react','node','python','java','sql','api','git'],
    'Data Analyst': ['python','sql','excel','power bi','tableau','pandas','numpy','statistics'],
    'Machine Learning Engineer': ['python','machine learning','tensorflow','pytorch','scikit-learn','pandas','numpy','sql'],
    'UI/UX Designer': ['figma','wireframe','prototype','user research','ui','ux','design system'],
    'HR / Recruiter': ['recruitment','talent acquisition','interview','onboarding','communication','hris'],
    'Digital Marketing': ['seo','sem','social media','google analytics','content','email marketing','ads'],
    'Customer Support': ['communication','customer service','crm','ticketing','problem solving','email','chat']
}

HTML = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Resume Analyzer</title><script src="https://cdn.jsdelivr.net/npm/chart.js"></script><style>
:root{--g:#138a63;--b:#1467c9;--ink:#17302a;--muted:#66756f;--bg:#f7fbf9;--card:#fff;--line:#dce9e3}*{box-sizing:border-box}body{margin:0;font-family:Inter,system-ui,-apple-system,Segoe UI,Arial,sans-serif;color:var(--ink);background:linear-gradient(135deg,#fff 0,#f5fbf8 55%,#eef6ff 100%)}a{text-decoration:none;color:inherit}.nav{position:sticky;top:0;z-index:5;display:flex;align-items:center;justify-content:space-between;padding:16px 5%;background:rgba(255,255,255,.92);backdrop-filter:blur(12px);border-bottom:1px solid var(--line)}.brand{font-size:20px;font-weight:700;display:flex;align-items:center;gap:10px}.logo{width:36px;height:36px;border-radius:10px;display:grid;place-items:center;background:linear-gradient(135deg,var(--g),var(--b));color:white;font-size:13px}.nav nav{display:flex;gap:22px;font-size:14px;color:#47615a}.nav nav a:hover{color:var(--g)}button,.cta{border:0;border-radius:12px;padding:12px 18px;font-weight:700;cursor:pointer}.cta,.primary{background:linear-gradient(90deg,var(--g),var(--b));color:#fff}.hero{max-width:1180px;margin:0 auto;padding:72px 24px 48px;display:grid;grid-template-columns:1.25fr .75fr;gap:50px;align-items:center}.pill{display:inline-block;padding:8px 12px;border-radius:999px;background:#eaf8f2;color:#08704e;font-size:13px;font-weight:700}.hero h1{font-size:clamp(42px,6vw,72px);line-height:1.02;margin:20px 0}.hero h1 span{background:linear-gradient(90deg,var(--g),var(--b));-webkit-background-clip:text;background-clip:text;color:transparent}.hero p{font-size:18px;line-height:1.7;color:var(--muted);max-width:680px;margin-bottom:30px}.hero-card,.panel{background:rgba(255,255,255,.9);border:1px solid var(--line);border-radius:24px;box-shadow:0 20px 60px rgba(28,73,57,.08)}.hero-card{padding:30px}.score-ring{width:150px;height:150px;border-radius:50%;margin:0 auto 24px;display:grid;place-items:center;align-content:center;background:conic-gradient(var(--g) 0deg,#e7efeb 0deg);position:relative}.score-ring:after{content:"";position:absolute;width:116px;height:116px;background:white;border-radius:50%}.score-ring strong,.score-ring small{z-index:1}.score-ring strong{font-size:40px}.score-ring small{font-size:10px;color:var(--muted)}.progress,.role-bar{height:9px;background:#e9f0ed;border-radius:99px;overflow:hidden}.progress i,.role-bar i{display:block;height:100%;background:linear-gradient(90deg,var(--g),var(--b));border-radius:inherit;width:0;transition:width .6s ease}.mini-label{font-size:12px;color:var(--muted);margin-bottom:8px}.spark{margin-top:22px;line-height:2;color:#4e675f;font-size:14px}.panel{max-width:1120px;margin:24px auto;padding:30px 32px}.hidden{display:none!important}.section-head{margin-bottom:24px}.eyebrow{color:var(--b);font-weight:800;font-size:12px}.section-head h2{margin:6px 0;font-size:30px}.section-head p{color:var(--muted)}.drop{display:grid;place-items:center;text-align:center;border:2px dashed #bcd7cb;border-radius:20px;padding:40px 20px;cursor:pointer;background:#fbfefc;transition:border-color .2s,background .2s}.drop:hover,.drop.over{border-color:var(--g);background:#f5fcf8}.drop input{display:none}.upload-icon{width:52px;height:52px;border-radius:15px;display:grid;place-items:center;background:#eaf8f2;color:var(--g);font-size:27px}.drop h3{margin:15px 0 5px}.drop p{margin:0;color:var(--muted)}#fileName{margin-top:14px;color:var(--b);font-weight:700}.role-box{margin-top:22px}.role-box label{display:block;font-weight:800}.role-box select,.role-box input,.role-box textarea{width:100%;margin-top:9px;padding:13px 14px;border:1px solid var(--line);border-radius:12px;font:inherit;background:white}.role-box textarea{resize:vertical;min-height:150px}.role-box p{font-size:13px;color:var(--muted)}.ai-toggle{display:flex;gap:12px;margin:20px 0;padding:15px;border:1px solid var(--line);border-radius:14px;background:#f5fbf8;cursor:pointer}.ai-toggle span{display:flex;flex-direction:column;gap:4px}.ai-toggle small{color:var(--muted);line-height:1.45}.primary{width:100%;font-size:16px}.status{margin-top:16px;font-weight:700;color:var(--b)}.status.err{color:#b3433b}.dashboard{display:grid;grid-template-columns:.7fr 1.3fr;gap:22px}.big-score,.chart-card,.metrics>div,.insight,.recommend,.keywords>div,.ai-summary,.ai-status,.rewrite-result{border:1px solid var(--line);border-radius:18px;background:#fff;padding:22px}.chart-card{position:relative;height:320px}.big-score{text-align:center}.large{width:190px;height:190px}.large:after{width:148px;height:148px}.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:15px;margin-top:18px}.metrics>div{text-align:center}.metrics b{display:block;font-size:28px;color:var(--g)}.metrics span{font-size:13px;color:var(--muted)}.keywords,.insights-grid{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:18px}.tag{display:inline-block;margin:4px;padding:6px 9px;border-radius:999px;background:#eaf8f2;color:#08704e;font-size:12px}.tag.miss{background:#fff0ef;color:#a3443c}.badge{display:inline-block;padding:5px 12px;border-radius:999px;font-size:12px;font-weight:800}.badge.High{background:#eaf8f2;color:#08704e}.badge.Medium{background:#fff7e6;color:#9a6a00}.badge.Low{background:#fff0ef;color:#a3443c}.insight.good{border-left:5px solid var(--g)}.insight.bad{border-left:5px solid #e36d5c}.insight ul,.recommend ul{padding-left:20px;line-height:1.7}.ai-summary{margin-top:18px;line-height:1.7}.ai-summary h4{margin:14px 0 6px}.ai-status{margin-top:18px;color:var(--muted)}.role-result{display:grid;grid-template-columns:180px 1fr 50px;gap:12px;align-items:center;margin:13px 0}.role-result small{display:block;color:#6b7c75;font-size:12px;margin-top:4px;grid-column:1/4}.method-note{color:var(--muted);font-size:13px;margin-top:16px}footer{text-align:center;padding:40px 20px;color:var(--muted);font-size:13px}@media(max-width:850px){.nav nav{display:none}.hero{grid-template-columns:1fr;padding-top:45px}.panel{margin:18px 12px;padding:24px 18px}.dashboard,.keywords,.insights-grid{grid-template-columns:1fr}.metrics{grid-template-columns:1fr}.role-result{grid-template-columns:1fr 1fr}.role-result .role-bar{grid-column:1/3}}
</style></head><body><header class="nav"><div class="brand"><span class="logo">RA</span>Resume <b>Analyzer</b></div><nav><a href="#upload">Upload Resume</a><a href="#analysis">ATS Analysis</a><a href="#insights">Pros &amp; Cons</a></nav></header>
<section class="hero"><div><span class="pill">Gemini AI • Privacy-first • Multi-role</span><h1>Turn your resume into a <span>career advantage.</span></h1><p>Analyze PDF, DOCX or TXT resumes against any target career. Get a transparent ATS estimate, strengths, weaknesses, skill gaps and job recommendations.</p><a class="cta" href="#upload">Analyze My Resume →</a></div><div class="hero-card"><div class="score-ring" id="heroRing"><strong id="heroScore">--</strong><small>ATS SCORE</small></div><div class="mini-label">Role match</div><div class="progress"><i id="heroBar"></i></div><div class="spark">✓ Keyword and section analysis<br>✓ Job-description matching<br>✓ Gemini semantic insights</div></div></section>
<section id="upload" class="panel"><div class="section-head"><span class="eyebrow">01</span><h2>Upload Resume</h2><p>PDF, DOCX or TXT • Maximum 10 MB</p></div><form id="form"><label class="drop" id="drop"><input type="file" id="resume" name="resume" accept=".pdf,.docx,.txt"><div class="upload-icon">↑</div><h3>Drag &amp; drop your resume here</h3><p>or click to browse files</p><span id="fileName">No file selected</span></label><div class="role-box"><label for="role">Target job role</label><input id="role" name="job_role" type="text" required placeholder="Enter any job role (e.g., Mechanical Engineer, Doctor, Java Developer)"><p>Enter any target role. The analyzer evaluates your resume against this role and the optional job description.</p></div><div class="role-box"><label for="jobDescription">Job description <span style="font-weight:400;color:#6a7772">(recommended)</span></label><textarea id="jobDescription" name="job_description" placeholder="Paste the target job description here..."></textarea></div><div class="role-box"><label for="accessCode">Access code <span style="font-weight:400;color:#6a7772">(required for Gemini AI features)</span></label><input id="accessCode" name="access_code" type="password" autocomplete="off" placeholder="Enter access code to use Gemini AI"><p>Without a code you still get the full local ATS analysis. Ask the site owner for a code to unlock AI insights and resume rewriting.</p></div><label class="ai-toggle"><input type="checkbox" id="useAI" checked><span><b>Use Gemini AI semantic analysis</b><small>If enabled, extracted resume text and the job description are sent to Google Gemini. Turn it off for local-only processing.</small></span></label><button class="primary" type="submit">Run ATS + AI Analysis</button></form><div id="status" class="status"></div></section>
<section id="analysis" class="panel hidden"><div class="section-head"><span class="eyebrow">02</span><h2>ATS Analysis</h2><p id="analysisSub"></p></div><div class="dashboard"><div class="big-score"><div class="score-ring large" id="scoreRing"><strong id="score">0</strong><small>/ 100</small></div><h3 id="grade">Ready to analyze</h3><p>Transparent local ATS compatibility</p></div><div class="chart-card"><canvas id="atsChart"></canvas></div></div><div class="metrics"><div><b id="kw">0%</b><span>Keyword Match</span></div><div><b id="sec">0%</b><span>Section Quality</span></div><div><b id="length">—</b><span>Resume Length</span></div></div><div class="keywords"><div><h3>Matched keywords</h3><div id="matched"></div></div><div><h3>Missing keywords</h3><div id="missing"></div></div></div><p class="method-note" id="method"></p></section>
<section id="insights" class="panel hidden"><div class="section-head"><span class="eyebrow">03</span><h2>Pros, Cons &amp; Job Recommendations</h2><p>Local recommendations based on detected resume content.</p></div><div class="insights-grid"><div class="insight good"><h3>✓ Strengths</h3><ul id="pros"></ul></div><div class="insight bad"><h3>! Improve</h3><ul id="cons"></ul></div></div><div class="recommend" style="margin-top:18px"><h3>Recommended job roles</h3><div id="roles"></div></div></section>
<section id="ai" class="panel hidden"><div class="section-head"><span class="eyebrow">04</span><h2>Gemini AI Insights</h2><p>Semantic analysis of your resume against the target role.</p></div><div id="aiBody"></div></section>
<section id="rewrite" class="panel hidden"><div class="section-head"><span class="eyebrow">05</span><h2>Rewrite Resume</h2><p>Generate an ATS-friendly version tailored to the selected job role.</p></div><button class="primary" id="rewriteBtn" type="button">Rewrite Resume for This Job Role</button><div id="rewriteStatus" class="status"></div><div id="rewriteResult" class="rewrite-result hidden"><h3>ATS-Optimized Resume Draft</h3><pre id="rewrittenResume"></pre></div></section>
<footer>Resume Analyzer • Python Flask + HTML/CSS/JavaScript + Google Gemini • No permanent database. Uploaded files are processed temporarily and deleted.</footer>
<script>
const $=id=>document.getElementById(id);
const resume=$('resume'),drop=$('drop'),form=$('form'),statusEl=$('status');
let chart=null;
window.latestAnalysis=null;window.latestResumeText='';

resume.addEventListener('change',()=>{$('fileName').textContent=resume.files.length?resume.files[0].name:'No file selected';});
['dragover','dragenter'].forEach(ev=>drop.addEventListener(ev,e=>{e.preventDefault();drop.classList.add('over');}));
['dragleave','drop'].forEach(ev=>drop.addEventListener(ev,e=>{e.preventDefault();drop.classList.remove('over');}));
drop.addEventListener('drop',e=>{if(e.dataTransfer.files.length){resume.files=e.dataTransfer.files;$('fileName').textContent=resume.files[0].name;}});
function esc(v){return String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}[c]))}
function chips(id,arr,miss){arr=arr||[];$(id).innerHTML=arr.length?arr.map(x=>'<span class="tag '+(miss?'miss':'')+'">'+esc(x)+'</span>').join(''):'<span class="tag">None detected</span>'}
function list(id,arr){$(id).innerHTML=(arr||[]).map(x=>'<li>'+esc(x)+'</li>').join('')||'<li>None detected</li>'}

form.addEventListener('submit',async e=>{
  e.preventDefault();
  statusEl.classList.remove('err');
  if(!resume.files||!resume.files[0]){statusEl.classList.add('err');statusEl.textContent='⚠️ No file selected. Please choose a resume (PDF, DOCX or TXT) first.';return;}
  const roleVal=$('role').value.trim();
  if(!roleVal){statusEl.classList.add('err');statusEl.textContent='⚠️ Please enter a target job role.';return;}
  statusEl.textContent='Analyzing locally and with Gemini AI…';
  const fd=new FormData(form);
  fd.set('job_role',roleVal);
  fd.set('use_ai',$('useAI').checked?'true':'false');
  try{
    const r=await fetch('/analyze',{method:'POST',body:fd});
    const d=await r.json();
    if(!r.ok)throw new Error(d.error||('Server error ('+r.status+')'));
    window.latestAnalysis=d;
    window.latestResumeText=d.resume_text||'';
    statusEl.textContent='✓ Analysis complete.'+(d.ai_analysis?(d.ai_analysis.enabled?' Gemini AI: '+d.ai_analysis.semantic_match+' semantic match.':' Gemini AI unavailable: '+(d.ai_analysis.message||'')+(d.ai_analysis.error?' Details: '+d.ai_analysis.error:'')):'');
    ['analysis','insights','rewrite'].forEach(id=>$(id).classList.remove('hidden'));
    $('analysisSub').textContent=d.filename+' • Target role: '+d.target_role;
    setScore(d.ats_score);
    $('kw').textContent=d.keyword_score+'%';
    $('sec').textContent=d.section_score+'%';
    $('length').textContent=d.length_score>=90?'Strong':d.length_score>=70?'Fair':'Needs work';
    $('method').textContent=d.scoring_method+' '+d.word_count+' words detected.';
    chips('matched',d.matched_keywords,false);
    chips('missing',d.missing_keywords,true);
    list('pros',d.pros);
    list('cons',d.cons);
    $('roles').innerHTML=(d.recommendations||[]).length?d.recommendations.map(x=>'<div class="role-result"><strong>'+esc(x.role)+'</strong><div class="role-bar"><i style="width:'+x.match+'%"></i></div><b>'+x.match+'%</b><small>'+esc(x.reason||'Recommended from resume skills.')+'</small></div>').join(''):'<p class="method-note">No alternative roles matched your current skills yet.</p>';
    renderAI(d.ai_analysis);
    $('analysis').scrollIntoView({behavior:'smooth'});
  }catch(err){statusEl.classList.add('err');statusEl.textContent='✗ '+err.message;}
});

function setScore(n){
  n=Math.max(0,Math.min(100,Math.round(n||0)));
  $('score').textContent=n;$('heroScore').textContent=n;
  $('heroBar').style.width=n+'%';
  $('grade').textContent=n>=80?'Excellent ATS readiness':n>=65?'Good ATS readiness':n>=50?'Needs targeted improvement':'Major optimization recommended';
  const grad='conic-gradient(#138a63 '+(n*3.6)+'deg,#e7efeb 0deg)';
  $('scoreRing').style.background=grad;$('heroRing').style.background=grad;
  if(chart){chart.destroy();chart=null;}
  if(typeof Chart==='undefined')return;
  chart=new Chart($('atsChart'),{type:'doughnut',data:{labels:['Keyword Match','Section Quality','Resume Length'],datasets:[{data:[Math.round(n*.55),Math.round(n*.30),Math.max(0,100-Math.round(n*.85))],backgroundColor:['#138a63','#1467c9','#dce9e3'],borderWidth:0}]},options:{responsive:true,maintainAspectRatio:false,cutout:'65%',plugins:{legend:{position:'bottom'}}}});
}

function renderAI(ai){
  const body=$('ai');
  if(!ai){body.classList.add('hidden');return;}
  body.classList.remove('hidden');
  if(!ai.enabled){$('aiBody').innerHTML='<div class="ai-status">'+esc(ai.message||'Gemini AI is not enabled.')+(ai.error?'<br><br><b>Error details:</b><br><code>'+esc(ai.error)+'</code>':'')+'</div>';return;}
  const recs=(ai.recommended_roles||[]).map(x=>'<div class="role-result"><strong>'+esc(x.role)+'</strong><div class="role-bar"><i style="width:80%"></i></div><b></b><small>'+esc(x.reason||'')+'</small></div>').join('');
  $('aiBody').innerHTML=
    '<div class="ai-summary"><span class="badge '+esc(ai.semantic_match)+'">Semantic match: '+esc(ai.semantic_match)+'</span>'+(ai.model?'<span class="method-note" style="margin-left:10px">'+esc(ai.model)+'</span>':'')+
    '<h4>Summary</h4><p>'+esc(ai.summary||'')+'</p>'+
    '<h4>Matched skills</h4><div>'+chipsHtml(ai.matched_skills,false)+'</div>'+
    '<h4>Skill gaps</h4><div>'+chipsHtml(ai.skill_gaps,true)+'</div>'+
    '<h4>Strengths</h4><ul>'+lis(ai.strengths)+'</ul>'+
    '<h4>Improvements</h4><ul>'+lis(ai.improvements)+'</ul>'+
    (recs?'<h4>AI recommended roles</h4>'+recs:'')+
    '<h4>ATS tips</h4><ul>'+lis(ai.ats_tips)+'</ul></div>';
}
function chipsHtml(arr,miss){arr=arr||[];return arr.length?arr.map(x=>'<span class="tag '+(miss?'miss':'')+'">'+esc(x)+'</span>').join(''):'<span class="tag">None</span>'}
function lis(arr){arr=arr||[];return arr.length?arr.map(x=>'<li>'+esc(x)+'</li>').join(''):'<li>None</li>'}

$('rewriteBtn').addEventListener('click',async()=>{
  const st=$('rewriteStatus');
  st.classList.remove('err');
  if(!window.latestAnalysis||!window.latestResumeText){st.classList.add('err');st.textContent='⚠️ Please complete the resume analysis first.';return;}
  st.textContent='Gemini is rewriting your resume…';
  try{
    const r=await fetch('/rewrite-resume',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({access_code:$('accessCode').value,resume_text:window.latestResumeText,job_role:window.latestAnalysis.target_role,
      job_description:$('jobDescription').value||'',analysis:window.latestAnalysis})});
    const d=await r.json();
    if(!r.ok)throw new Error((d.error||('Server error ('+r.status+')'))+(d.details?' — '+d.details:''));
    $('rewrittenResume').textContent=d.rewritten_resume||'';
    $('rewriteResult').classList.remove('hidden');
    st.textContent='✓ Resume rewrite completed.';
  }catch(err){st.classList.add('err');st.textContent='✗ '+err.message;}
});
</script>
</body></html>"""

def extract_text(path, ext):
    if ext == 'txt':
        return open(path, 'r', encoding='utf-8', errors='ignore').read()
    if ext == 'pdf':
        last_err = None
        try:
            from pypdf import PdfReader
            return '\n'.join(p.extract_text() or '' for p in PdfReader(path).pages)
        except Exception as e:
            last_err = e
        try:
            from PyPDF2 import PdfReader
            return '\n'.join(p.extract_text() or '' for p in PdfReader(path).pages)
        except Exception as e:
            last_err = e
        raise RuntimeError('PDF text extraction failed: %s' % last_err)
    if ext == 'docx':
        from docx import Document
        return '\n'.join(p.text for p in Document(path).paragraphs)
    return ''

def local_analysis(text, role, jd=''):
    clean = text.lower()
    if jd.strip():
        raw = re.findall(r'[a-zA-Z][a-zA-Z0-9+#./-]{2,}', jd.lower())
        stop = {'the','and','for','with','that','this','from','you','your','our','are','will','have','has','into','using','about','work','role','job','years','year','required','preferred','should','must','can','able','good'}
        keywords = []
        for w in raw:
            if w not in stop and w not in keywords:
                keywords.append(w)
        keywords = keywords[:40]
    else:
        keywords = ROLE_KEYWORDS.get(role, [])
    matched = [k for k in keywords if re.search(r'(?<!\w)' + re.escape(k) + r'(?!\w)', clean)]
    missing = [k for k in keywords if k not in matched]
    sections = {
        'Contact': bool(re.search(r'email|phone|linkedin|github', clean)),
        'Summary': bool(re.search(r'summary|objective|profile', clean)),
        'Skills': bool(re.search(r'skills|technical skills|technologies', clean)),
        'Experience': bool(re.search(r'experience|internship|employment', clean)),
        'Education': bool(re.search(r'education|degree|bachelor|master|mca|bca', clean)),
        'Projects': bool(re.search(r'projects|project', clean)),
        'Certifications': bool(re.search(r'certification|certified|certificate', clean)),
    }
    section_score = sum(sections.values()) / len(sections) * 100
    keyword_score = len(matched) / max(len(keywords), 1) * 100
    words = len(clean.split())
    length_score = 100 if 250 <= words <= 900 else (70 if words >= 150 else 40)
    ats = round(keyword_score * .55 + section_score * .30 + length_score * .15)
    pros, cons = [], []
    if keyword_score >= 60:
        pros.append('Good alignment with the selected role or job description.')
    else:
        cons.append('Add more relevant keywords and skills from the target job description.')
    for s, ok in sections.items():
        (pros if ok else cons).append(('%s section is detected.' if ok else '%s section is missing or not clearly labeled.') % s)
    if len(matched) >= 6:
        pros.append('Strong role-specific keyword coverage.')
    role_keywords = ROLE_KEYWORDS.get(role, [])
    role_skill_gaps = [k for k in role_keywords if k not in matched]
    if role_skill_gaps:
        cons.append('Target-role skill gaps: ' + ', '.join(role_skill_gaps[:10]) + '.')
        for skill in role_skill_gaps[:6]:
            cons.append('Improvement: if you have %s knowledge or experience, add it to Skills, Projects, Experience, or Certifications with a specific example.' % skill)
    rec = []
    for r, kws in ROLE_KEYWORDS.items():
        if r.lower() == role.lower():
            continue
        overlap = sum(1 for k in kws if re.search(r'(?<!\w)' + re.escape(k) + r'(?!\w)', clean))
        if overlap:
            rec.append((r, overlap))
    rec.sort(key=lambda x: x[1], reverse=True)
    recommended_roles = [
        {'role': r, 'match': min(100, round(o / max(len(ROLE_KEYWORDS[r]), 1) * 100)),
         'reason': 'Based on %d matching skill(s) found in your resume.' % o}
        for r, o in rec[:5]
    ]
    return {
        'ats_score': max(0, min(100, ats)),
        'keyword_score': round(keyword_score),
        'section_score': round(section_score),
        'length_score': round(length_score),
        'matched_keywords': matched,
        'missing_keywords': missing,
        'pros': pros[:10],
        'cons': cons[:16],
        'role_skill_gaps': role_skill_gaps,
        'recommendations': recommended_roles,
        'word_count': words,
        'scoring_method': '55% keyword match + 30% section quality + 15% resume length.',
    }

def _extract_json(text):
    t = (text or '').strip()
    if t.startswith('```'):
        t = re.sub(r'^```(json)?\s*', '', t)
        t = re.sub(r'\s*```$', '', t)
    s, e = t.find('{'), t.rfind('}')
    if s != -1 and e != -1 and e > s:
        t = t[s:e+1]
    return json.loads(t)

def _normalize_ai(data):
    data.setdefault('summary', '')
    data.setdefault('semantic_match', 'Medium')
    if data.get('semantic_match') not in ('High', 'Medium', 'Low'):
        data['semantic_match'] = 'Medium'
    for k in ('matched_skills', 'skill_gaps', 'strengths', 'improvements', 'ats_tips'):
        v = data.get(k)
        data[k] = v if isinstance(v, list) else []
    recs = data.get('recommended_roles')
    fixed = []
    if isinstance(recs, list):
        for r in recs:
            if isinstance(r, dict) and r.get('role'):
                fixed.append({'role': str(r.get('role')), 'reason': str(r.get('reason', ''))})
            elif isinstance(r, str):
                fixed.append({'role': r, 'reason': ''})
    data['recommended_roles'] = fixed
    return data

def gemini(text, role, jd):
    key = os.getenv('GEMINI_API_KEY')
    if not key:
        return {'enabled': False, 'message': 'Gemini is not enabled. Set the GEMINI_API_KEY environment variable, then RESTART the Flask server.'}
    try:
        from google import genai
        from google.genai import types
    except ImportError as e:
        return {'enabled': False, 'message': 'The google-genai package is not installed. Run: pip install -r requirements.txt', 'error': str(e)}
    prompt = """You are an expert resume and recruitment analyst. Analyze the supplied resume against the target role and job description. The system separately calculates a transparent local ATS score. Do not invent a numerical ATS score. Return only valid JSON with these keys: summary (string), semantic_match (High/Medium/Low), matched_skills (array), skill_gaps (array), strengths (array), improvements (array), recommended_roles (array of objects with role and reason), ats_tips (array). Base every conclusion on the supplied content. Prefer semantic relationships over exact keyword matching. Keep lists concise. Target role: %s\nJob description: %s\nResume: %s""" % (role, jd or '(not supplied; infer from role)', text[:20000])
    schema = {'type': 'object', 'properties': {
        'summary': {'type': 'string'},
        'semantic_match': {'type': 'string', 'enum': ['High', 'Medium', 'Low']},
        'matched_skills': {'type': 'array', 'items': {'type': 'string'}},
        'skill_gaps': {'type': 'array', 'items': {'type': 'string'}},
        'strengths': {'type': 'array', 'items': {'type': 'string'}},
        'improvements': {'type': 'array', 'items': {'type': 'string'}},
        'recommended_roles': {'type': 'array', 'items': {'type': 'object', 'properties': {'role': {'type': 'string'}, 'reason': {'type': 'string'}}, 'required': ['role', 'reason']}},
        'ats_tips': {'type': 'array', 'items': {'type': 'string'}}},
        'required': ['summary', 'semantic_match', 'matched_skills', 'skill_gaps', 'strengths', 'improvements', 'recommended_roles', 'ats_tips']}
    try:
        schema_obj = types.Schema(**schema)
    except Exception:
        schema_obj = schema
    errors = []
    for model in _model_candidates():
        # Attempt A: schema-constrained JSON mode
        try:
            client = genai.Client(api_key=key)
            response = client.models.generate_content(
                model=model, contents=prompt,
                config=types.GenerateContentConfig(response_mime_type='application/json', response_schema=schema_obj, temperature=0.2))
            data = _normalize_ai(_extract_json(response.text))
            data['enabled'] = True
            data['model'] = model
            return data
        except Exception as e:
            errors.append('%s schema mode: %s' % (model, e))
        # Attempt B: plain generation with lenient JSON parsing
        try:
            client = genai.Client(api_key=key)
            response = client.models.generate_content(
                model=model, contents=prompt,
                config=types.GenerateContentConfig(temperature=0.2))
            data = _normalize_ai(_extract_json(response.text))
            data['enabled'] = True
            data['model'] = model
            return data
        except Exception as e:
            errors.append('%s plain mode: %s' % (model, e))
    return {'enabled': False, 'message': 'Gemini analysis could not be completed with any available model. Update google-genai (pip install -U google-genai) or set GEMINI_MODEL to a model available on your account.', 'error': ' | '.join(errors)}

@app.route('/')
def home():
    return render_template_string(HTML)

@app.route('/analyze', methods=['POST'])
def analyze():
    if _rate_limited('analyze', 20, 3600):
        return jsonify({'error': 'Too many requests. Please try again later.'}), 429
    f = request.files.get('resume')
    role = request.form.get('job_role', '').strip() or 'General'
    jd = request.form.get('job_description', '').strip()
    ai_requested = request.form.get('use_ai', 'true').lower() == 'true'
    use_ai = ai_requested and _code_ok(request.form.get('access_code'))
    if not f or not f.filename:
        return jsonify({'error': 'Please upload a resume.'}), 400
    ext = f.filename.rsplit('.', 1)[-1].lower() if '.' in f.filename else ''
    if ext not in ALLOWED:
        return jsonify({'error': 'Supported formats: PDF, DOCX and TXT.'}), 400
    path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix='.' + ext) as tmp:
            f.save(tmp.name)
            path = tmp.name
        try:
            text = extract_text(path, ext)
        except RuntimeError as e:
            return jsonify({'error': str(e)}), 422
        if len(text.strip()) < 30:
            return jsonify({'error': 'Could not read enough text from the file. If it is a scanned PDF, export it as text-based PDF or DOCX.'}), 422
        result = local_analysis(text, role, jd)
        result['filename'] = secure_filename(f.filename)
        result['resume_text'] = text
        result['target_role'] = role
        if use_ai:
            result['ai_analysis'] = gemini(text, role, jd)
        elif ai_requested:
            result['ai_analysis'] = {'enabled': False, 'message': 'Gemini AI features need a valid access code. The local ATS analysis is shown above.'}
        else:
            result['ai_analysis'] = {'enabled': False, 'message': 'AI analysis was disabled for this analysis.'}
        return jsonify(result)
    finally:
        if path:
            try:
                os.remove(path)
            except OSError:
                pass

@app.route('/rewrite-resume', methods=['POST'])
def rewrite_resume():
    if _rate_limited('rewrite', 10, 3600):
        return jsonify({'error': 'Too many requests. Please try again later.'}), 429
    if not _code_ok((request.get_json(silent=True) or {}).get('access_code')):
        return jsonify({'error': 'A valid access code is required to rewrite resumes with Gemini.'}), 403
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        return jsonify({'error': 'Gemini is not enabled. Set GEMINI_API_KEY first.'}), 400
    data = request.get_json(silent=True) or {}
    resume_text = data.get('resume_text', '').strip()
    role = data.get('job_role', '').strip()
    job_description = data.get('job_description', '').strip()
    analysis = data.get('analysis', {})
    if not resume_text or not role:
        return jsonify({'error': 'Complete the resume analysis first.'}), 400
    try:
        from google import genai
        from google.genai import types
    except ImportError as e:
        return jsonify({'error': 'The google-genai package is not installed. Run: pip install -r requirements.txt', 'details': str(e)}), 500
    errors = []
    for model in _model_candidates():
        try:
            client = genai.Client(api_key=api_key)
            prompt = """Rewrite this resume for the target job role.
Target role: %s
Job description: %s
ATS analysis: %s
Original resume:
%s
Return only a clean ATS-friendly resume draft. Preserve factual information.
Do not invent employers, education, dates, certifications, skills, achievements,
metrics, or experience. Improve structure, wording, keyword alignment and bullet
clarity. Do not falsely claim missing skills.""" % (role, job_description or '(not supplied)', json.dumps(analysis, ensure_ascii=False)[:4000], resume_text[:20000])
            response = client.models.generate_content(
                model=model, contents=prompt,
                config=types.GenerateContentConfig(temperature=0.2))
            return jsonify({'rewritten_resume': response.text})
        except Exception as e:
            errors.append('%s: %s' % (model, e))
    return jsonify({'error': 'Gemini could not rewrite the resume with any available model.', 'details': ' | '.join(errors)}), 500

if __name__ == '__main__':
    print('\nResume Analyzer starting...')
    print('Open http://127.0.0.1:5000')
    print('Gemini AI:', 'ENABLED' if os.getenv('GEMINI_API_KEY') else 'DISABLED (set GEMINI_API_KEY)')
    print('Access code:', 'SET' if ACCESS_CODE else 'NOT SET (AI features locked, set ACCESS_CODE)')
    app.run(debug=True)