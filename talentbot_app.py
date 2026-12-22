import streamlit as st, pandas as pd, numpy as np, sqlite3, hashlib, os, re, io, json, smtplib, random, datetime as dt
from collections import Counter
from email.message import EmailMessage
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from pypdf import PdfReader
import docx

st.set_page_config(page_title="TalentBot", page_icon="💼", layout="wide")
S = st.session_state
now = lambda: dt.datetime.now().strftime("%Y-%m-%d %H:%M")
def sec(k, d=None):
    try: return st.secrets[k]
    except Exception: return os.environ.get(k, d)

# ---------- database (parameterised SQL only) ----------
db = sqlite3.connect("recruit.db", check_same_thread=False)
def q(sql, a=(), one=False):
    c = db.execute(sql, a); db.commit(); r = c.fetchall()
    return (r[0] if r else None) if one else r
for t in ["users(u TEXT PRIMARY KEY,pw TEXT,salt TEXT,role TEXT,name TEXT,email TEXT)",
          "profile(u TEXT PRIMARY KEY,resume TEXT,skills TEXT,years REAL,edu TEXT,loc TEXT)",
          "jobs(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT,company TEXT,loc TEXT,type TEXT,salary REAL,skills TEXT,descr TEXT,owner TEXT,posted TEXT)",
          "apps(id INTEGER PRIMARY KEY AUTOINCREMENT,job INTEGER,u TEXT,ts TEXT,status TEXT,letter TEXT,score REAL)",
          "slots(id INTEGER PRIMARY KEY AUTOINCREMENT,app INTEGER,whn TEXT,status TEXT)",
          "note(id INTEGER PRIMARY KEY AUTOINCREMENT,u TEXT,ts TEXT,msg TEXT)",
          "events(u TEXT,job INTEGER,kind TEXT,ts TEXT)", "chat(u TEXT,ts TEXT,role TEXT,txt TEXT,sent REAL)"]:
    q("CREATE TABLE IF NOT EXISTS " + t)
h = lambda p, s: hashlib.pbkdf2_hmac("sha256", p.encode(), bytes.fromhex(s), 100000).hex()
def add_user(u, p, role, name, email=""):
    s = os.urandom(16).hex(); q("INSERT INTO users VALUES(?,?,?,?,?,?)", (u, h(p, s), s, role, name, email))
ADMIN_PW = sec("ADMIN_PASSWORD", "Admin@123")
if not q("SELECT 1 FROM users WHERE u='admin'"): add_user("admin", ADMIN_PW, "hr", "HR Admin")
def send_mail(to, subj, body):
    host = sec("SMTP_HOST")
    if not (host and to): return
    try:
        m = EmailMessage(); m["Subject"], m["From"], m["To"] = subj, sec("SMTP_USER"), to; m.set_content(body)
        with smtplib.SMTP_SSL(host, 465, timeout=10) as s: s.login(sec("SMTP_USER"), sec("SMTP_PASS")); s.send_message(m)
    except Exception: pass
def notify(u, msg):
    q("INSERT INTO note(u,ts,msg) VALUES(?,?,?)", (u, now(), msg))
    r = q("SELECT email FROM users WHERE u=?", (u,), True)
    if r and r[0]: send_mail(r[0], "TalentBot notification", msg)

# ---------- sample job data ----------
ROLES = {"Data Scientist": ["python", "machine learning", "sql", "statistics", "pandas"], "Data Analyst": ["sql", "excel", "power bi", "tableau", "python"],
         "Backend Developer": ["python", "django", "flask", "sql", "docker", "rest api"], "Frontend Developer": ["javascript", "react", "html", "css", "typescript"],
         "Full Stack Developer": ["javascript", "react", "node.js", "sql", "mongodb"], "DevOps Engineer": ["aws", "docker", "kubernetes", "linux", "ci/cd"],
         "Java Developer": ["java", "spring boot", "sql", "microservices", "git"], "HR Executive": ["recruitment", "communication", "excel", "onboarding", "hr policies"],
         "Digital Marketer": ["seo", "google analytics", "content marketing", "social media", "excel"], "UI/UX Designer": ["figma", "user research", "wireframing", "prototyping", "css"],
         "ML Engineer": ["python", "tensorflow", "pytorch", "nlp", "docker"], "Cloud Engineer": ["azure", "aws", "terraform", "linux", "python"]}
EXTRA = ["c++", "git", "agile", "scrum", "leadership", "problem solving", "javascript", "java", "spark", "excel", "nlp", "deep learning"]
SKILLS = sorted({s for v in ROLES.values() for s in v} | set(EXTRA))
if not q("SELECT 1 FROM jobs LIMIT 1"):
    rnd = random.Random(7)
    for i in range(36):
        t = list(ROLES)[i % len(ROLES)]; sk = ROLES[t] + [rnd.choice(EXTRA)]; typ = rnd.choice(["Full-time", "Full-time", "Internship", "Contract"])
        sal = round(rnd.uniform(1.2, 4), 1) if typ == "Internship" else round(rnd.uniform(3, 28), 1)
        q("INSERT INTO jobs(title,company,loc,type,salary,skills,descr,owner,posted) VALUES(?,?,?,?,?,?,?,?,?)",
          (t, rnd.choice(["Zoho", "TCS", "Infosys", "Freshworks", "Accenture", "Wipro", "Cognizant", "HCL", "Paytm", "Swiggy"]),
           rnd.choice(["Chennai", "Bengaluru", "Hyderabad", "Pune", "Mumbai", "Remote"]), typ, sal, json.dumps(sorted(set(sk))),
           f"We are hiring a {t} to build and improve our products. Required skills: {', '.join(sorted(set(sk)))}. (Sample listing)", "admin", now()))

# ---------- language ----------
LANGS = ["English", "தமிழ்", "हिन्दी"]
TXT = {"Assistant": ("உதவியாளர்", "सहायक"), "Resume": ("ரெஸ்யூம்", "रिज़्यूमे"), "Job search": ("வேலை தேடல்", "नौकरी खोज"),
       "Recommendations": ("பரிந்துரைகள்", "सिफ़ारिशें"), "Applications": ("விண்ணப்பங்கள்", "आवेदन"), "Interviews": ("நேர்காணல்கள்", "साक्षात्कार"),
       "Notifications": ("அறிவிப்புகள்", "सूचनाएँ"), "Post job": ("வேலையைப் பதிவிடு", "नौकरी पोस्ट करें"), "Candidates": ("வேட்பாளர்கள்", "उम्मीदवार"),
       "Candidate search": ("வேட்பாளர் தேடல்", "उम्मीदवार खोज"), "Analytics": ("பகுப்பாய்வு", "विश्लेषण"), "Users": ("பயனர்கள்", "उपयोगकर्ता"),
       "Login": ("உள்நுழை", "लॉग इन"), "Register": ("பதிவு செய்", "पंजीकरण"), "Logout": ("வெளியேறு", "लॉग आउट"), "Menu": ("பட்டியல்", "मेनू"),
       "Username": ("பயனர் பெயர்", "यूज़रनेम"), "Password": ("கடவுச்சொல்", "पासवर्ड"), "Full name": ("முழு பெயர்", "पूरा नाम"), "Email": ("மின்னஞ்சல்", "ईमेल"),
       "Create account": ("கணக்கை உருவாக்கு", "खाता बनाएँ"), "Apply": ("விண்ணப்பி", "आवेदन करें"), "Save job": ("வேலையைச் சேமி", "नौकरी सहेजें"),
       "Ask me about jobs, your applications or hiring policies": ("வேலைகள், விண்ணப்பங்கள் அல்லது நியமனக் கொள்கைகள் பற்றி கேளுங்கள்", "नौकरियों, आवेदनों या भर्ती नीतियों के बारे में पूछें")}
def tr(s):
    i = LANGS.index(S.get("lang", "English")) if S.get("lang", "English") in LANGS else 0
    return s if i == 0 or s not in TXT else TXT[s][i - 1]
def prefs(loc):
    S.lang = loc.selectbox("🌐 Language / மொழி / भाषा", LANGS, index=LANGS.index(S.get("lang", "English")), key="lang_" + ("x" if loc is st else "s"))
def style():
    st.markdown("""<style>
    .stApp{background:#ece5dd url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='90' height='90'><circle cx='15' cy='15' r='2.2' fill='%23075e54' fill-opacity='.08'/><path d='M60 55h10M65 50v10' stroke='%23075e54' stroke-opacity='.08' stroke-width='2'/></svg>");}
    [data-testid="stHeader"]{background:transparent;}
    .block-container{max-width:980px;background:rgba(255,255,255,.55);border-radius:18px;padding:1.2rem 2rem 6rem;margin-top:.8rem;box-shadow:0 6px 28px rgba(0,0,0,.06);}
    section[data-testid="stSidebar"]{background:#fff;border-right:1px solid #dfe5e1;}
    h1,h2,h3{color:#075e54;letter-spacing:-.01em;}
    .chat-head{display:flex;align-items:center;gap:.8rem;background:#075e54;color:#fff;padding:.7rem 1.1rem;border-radius:14px;margin-bottom:.9rem;box-shadow:0 2px 10px rgba(7,94,84,.25);}
    .chat-head .av{width:42px;height:42px;border-radius:50%;background:#dcf8c6;display:flex;align-items:center;justify-content:center;font-size:1.3rem;}
    .chat-head b{font-size:1.05rem;} .chat-head span{font-size:.8rem;opacity:.85;display:block;}
    [data-testid="stChatMessage"]{background:#fff;border-radius:16px 16px 16px 4px;padding:.65rem 1rem;margin:.4rem 0;max-width:86%;box-shadow:0 1px 2px rgba(0,0,0,.10);}
    [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]),[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]){background:#d9fdd3;margin-left:auto;flex-direction:row-reverse;border-radius:16px 16px 4px 16px;}
    [data-testid="stBottom"]>div{background:transparent;}
    [data-testid="stChatInput"]{border-radius:26px;border:1px solid #cfd8d3;background:#fff;box-shadow:0 2px 10px rgba(0,0,0,.08);}
    .stButton>button,.stFormSubmitButton>button,.stDownloadButton>button{background:#128c7e;color:#fff;border:0;border-radius:999px;font-weight:600;padding:.35rem 1.1rem;}
    .stButton>button:hover,.stFormSubmitButton>button:hover{background:#075e54;color:#fff;}
    [data-testid="stMetric"],[data-testid="stForm"],[data-testid="stExpander"]{background:#fff;border:1px solid #e3e8e5;border-radius:14px;padding:.4rem .8rem;}
    </style>""", unsafe_allow_html=True)

# ---------- resume parsing, skills, scoring ----------
def read_resume(f):
    n, b = f.name.lower(), f.getvalue()
    try:
        if n.endswith(".pdf"): return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(b)).pages)
        if n.endswith(".docx"): return "\n".join(p.text for p in docx.Document(io.BytesIO(b)).paragraphs)
    except Exception: return ""
    return b.decode("utf-8", "ignore")
def skills_in(t):
    t = t.lower(); return sorted(s for s in SKILLS if re.search(r"(?<![a-z0-9])" + re.escape(s) + r"(?![a-z0-9])", t))
def analyse(t):
    y = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\+?\s*(?:years|yrs|year)", t.lower())]
    edu = [e for e in ["b.tech", "b.e", "m.tech", "mba", "b.sc", "m.sc", "phd", "bachelor", "master", "diploma", "bca", "mca"] if re.search(r"(?<![a-z])" + re.escape(e) + r"(?![a-z])", t.lower())]
    return skills_in(t), (max(y) if y else 0.0), ", ".join(edu)
def feedback(t):
    low, f = t.lower(), []
    if not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", t): f.append("Add a professional email address.")
    if not re.search(r"\+?\d[\d\s-]{8,}\d", t): f.append("Add a phone number.")
    for name, kw in [("Education", ["education", "degree"]), ("Experience", ["experience", "internship"]), ("Skills", ["skills"]), ("Projects", ["project"])]:
        if not any(k in low for k in kw): f.append(f"Add a '{name}' section.")
    n = len(t.split())
    if n < 150: f.append("The resume looks short; add more detail.")
    if n > 900: f.append("The resume is long; aim for 1-2 pages.")
    if not re.search(r"\d+\s*%|\d+\+|increased|reduced|improved", low): f.append("Add measurable achievements (numbers, percentages).")
    if len(skills_in(t)) < 5: f.append("List more relevant technical skills.")
    return f
@st.cache_resource(show_spinner="Loading language model (first run only)...")
def embedder():
    try:
        from fastembed import TextEmbedding
        return TextEmbedding("sentence-transformers/all-MiniLM-L6-v2")
    except Exception: return None
@st.cache_data(show_spinner=False)
def embed_c(texts):
    m = embedder()
    if m is None: return None
    try:
        E = np.array(list(m.embed(list(texts)))); return E / np.linalg.norm(E, axis=1, keepdims=True)
    except Exception: return None
def similarity(query, docs):
    """Semantic similarity with a MiniLM (BERT-family) sentence encoder; falls back to TF-IDF if the model is unavailable."""
    D, Q = embed_c(tuple(docs)), embed_c((query,))
    if D is not None and Q is not None: return D @ Q[0], True
    v = TfidfVectorizer(stop_words="english").fit(list(docs) + [query]); return cosine_similarity(v.transform([query]), v.transform(list(docs)))[0], False
def fit_score(text, need, desc):
    ov = len(set(skills_in(text)) & set(need)) / max(1, len(need))
    try:
        cs, sem = similarity(text[:1500], [desc + " " + " ".join(need)]); cs = float(cs[0]); cs = min(1, max(0, (cs - .15) / .5)) if sem else min(1, cs * 2.5)
    except ValueError: cs = 0
    return round(100 * (0.6 * ov + 0.4 * cs), 1)
def jobs_df():
    return pd.DataFrame(q("SELECT id,title,company,loc AS city,type,salary,skills,descr FROM jobs"), columns=["id", "title", "company", "city", "type", "salary", "skills", "descr"])
def recommend(text, skills, uid=None, n=8):
    J = jobs_df(); docs = (J.title + " " + J.skills + " " + J.descr).tolist(); sim, sem = similarity((text or " ")[:1500], docs)
    sim = (sim - sim.min()) / max(sim.max() - sim.min(), 1e-9) if sem else sim / max(sim.max(), 1e-9)
    ov = J.skills.apply(lambda s: len(set(json.loads(s)) & set(skills)) / max(1, len(json.loads(s)))); cf = pd.Series(0.0, index=J.index)
    if uid:  # collaborative filtering: jobs used by people who interacted with the same jobs
        mine = {r[0] for r in q("SELECT job FROM events WHERE u=? UNION SELECT job FROM apps WHERE u=?", (uid, uid))}
        if mine:
            for jid, c in q(f"SELECT job,COUNT(*) FROM events WHERE u IN (SELECT u FROM events WHERE job IN ({','.join('?' * len(mine))}) AND u!=?) GROUP BY job", (*mine, uid)): cf.loc[J.index[J.id == jid]] = c
            cf = cf / cf.max() if cf.max() else cf
    J["match"] = (100 * (0.45 * sim + 0.4 * ov + 0.15 * cf)).round(0)
    return J.sort_values("match", ascending=False).head(n)
def my_profile(u): return q("SELECT skills,resume,years,edu,loc FROM profile WHERE u=?", (u,), True)

# ---------- chatbot (FAQ retrieval + intents + sentiment) ----------
FAQ = [("How do I apply for a job?", "Open Job search, pick a role and use the Apply form. Your details and a cover letter draft are filled in from your resume profile."),
       ("How do I upload my resume?", "Go to the Resume page, upload a PDF, DOCX or TXT file and click Analyse and save. You will get your skills and feedback instantly."),
       ("How can I track my application status?", "Open Applications to see each status: Applied, Under review, Shortlisted, Interview scheduled, Offered or Rejected. You also get a notification on every change."),
       ("How does interview scheduling work?", "The recruiter proposes time slots. Open Interviews, choose one and confirm it. You can download a calendar file for Google Calendar or Outlook."),
       ("What is the recruitment process?", "Apply, resume screening, shortlisting, interview, offer. Recruiters rank applicants by a match score based on skills and resume relevance."),
       ("How are jobs recommended to me?", "We compare your skills and resume with each job description and also learn from jobs that similar users saved or applied for."),
       ("How can I improve my resume?", "Add contact details, clear Education, Experience, Skills and Projects sections, and measurable achievements. The Resume page lists what is missing."),
       ("What is the company leave policy?", "Policies differ by company. Typical private-sector policy: 12 casual and 12 sick days plus earned leave. Please check the job listing or ask the recruiter."),
       ("Is my data safe?", "Passwords are hashed, queries are parameterised, and only recruiters you apply to can see your application."),
       ("How do I post a job as a recruiter?", "Open Post job, fill in title, company, location, salary and required skills, then publish. Applicants appear under Candidates, ranked by match score."),
       ("How are applicants ranked?", "Each application gets a match score from skill overlap plus semantic similarity between the resume and the job description. The Candidates page sorts by that score."),
       ("How do I reset my password?", "Ask an HR admin to reset your account, or register a new one with a different username."),
       ("Can I apply for internships or remote jobs?", "Yes. In Job search filter by Type = Internship or Location = Remote.")]
SIA = SentimentIntensityAnalyzer()
INTENTS = {"recommend": ["recommend jobs for me", "find me a job", "suggest openings that match my skills", "what jobs suit my profile", "jobs for python and sql", "show me vacancies"],
           "status": ["what is my application status", "did I get shortlisted", "track my applications", "any update on my application", "where do I stand"],
           "interview": ["when is my interview", "show my interview slots", "interview schedule", "do I have an interview"],
           "resume": ["review my resume", "how can I improve my cv", "give feedback on my resume", "check my cv"],
           "greet": ["hi", "hello", "hey there", "good morning"], "thanks": ["thanks", "thank you so much", "great, appreciated"]}
def llm(msg, facts):
    """Optional LLM layer: active only if ANTHROPIC_API_KEY is set in secrets."""
    k = sec("ANTHROPIC_API_KEY")
    if not k: return None
    try:
        import anthropic
        r = anthropic.Anthropic(api_key=k).messages.create(model="claude-haiku-5-5", max_tokens=350, system="You are TalentBot, a friendly recruitment assistant. Use the provided facts, never invent company policies, salaries or openings, and keep answers short.",
                                                           messages=[{"role": "user", "content": f"Facts: {facts}\n\nUser message: {msg}"}])
        return r.content[0].text
    except Exception: return None
def job_lines(R): return "\n".join(f"- **#{r.id} {r.title}** · {r.company} · {r.city} · ₹{r.salary} LPA · {int(r.match)}% match" for r in R.itertuples()) + "\n\nSay `apply 12`, `save 12` or `details 12` (use the job number)."
def apply_job(u, name, jid):
    r = q("SELECT title,company,skills,descr,owner FROM jobs WHERE id=?", (jid,), True)
    if not r: return f"I couldn't find job #{jid}."
    if q("SELECT 1 FROM apps WHERE job=? AND u=?", (jid, u)): return f"You have already applied for **{r[0]}**."
    p = my_profile(u)
    if not p: return "Please attach your resume first (the 📎 button in the chat box), then I can apply for you."
    need, mine = json.loads(r[2]), json.loads(p[0])
    letter = f"Dear Hiring Team,\n\nI am applying for the {r[0]} role at {r[1]}. I have {p[2]:g} years of experience and skills in {', '.join(sorted(set(need) & set(mine)) or mine[:5])}. I would welcome the chance to discuss how I can contribute.\n\nRegards,\n{name}"
    q("INSERT INTO apps(job,u,ts,status,letter,score) VALUES(?,?,?,?,?,?)", (jid, u, now(), "Applied", letter, fit_score(p[1], need, r[3]))); q("INSERT INTO events VALUES(?,?,?,?)", (u, jid, "apply", now()))
    notify(u, f"Application submitted for {r[0]} at {r[1]}.")
    if r[4]: notify(r[4], f"New application from {name} for {r[0]}.")
    return f"✅ Applied to **{r[0]}** at **{r[1]}** with an auto-drafted cover letter. Skills to work on: {', '.join(sorted(set(need) - set(mine))) or 'none'}. Say `status` to track it."
def job_info(jid):
    r = q("SELECT title,company,loc,type,salary,skills,descr FROM jobs WHERE id=?", (jid,), True)
    return f"**#{jid} {r[0]}** · {r[1]} · {r[2]} · {r[3]} · ₹{r[4]} LPA\n\n{r[6]}\n\n**Skills:** {', '.join(json.loads(r[5]))}" if r else f"I couldn't find job #{jid}."
def confirm_slot(u, name, sid):
    r = q("SELECT s.app,j.title,s.whn,j.owner FROM slots s JOIN apps a ON a.id=s.app JOIN jobs j ON j.id=a.job WHERE s.id=? AND a.u=? AND s.status='Proposed'", (sid, u), True)
    if not r: return f"I couldn't find an open interview slot #{sid} for you."
    q("UPDATE slots SET status='Confirmed' WHERE id=?", (sid,)); q("UPDATE slots SET status='Declined' WHERE app=? AND id!=? AND status='Proposed'", (r[0], sid)); q("UPDATE apps SET status='Interview scheduled' WHERE id=?", (r[0],))
    if r[3]: notify(r[3], f"{name} confirmed the interview for {r[1]} on {r[2]}.")
    return f"📅 Interview confirmed: **{r[1]}** on **{r[2]}**. Download the calendar file from the Interviews page."
def top_candidates(u, role, jid):
    R = q("SELECT a.id,x.name,a.score,a.status FROM apps a JOIN users x ON x.u=a.u JOIN jobs j ON j.id=a.job WHERE a.job=? AND (j.owner=? OR ?='hr') ORDER BY a.score DESC LIMIT 5", (jid, u, role))
    return "Top candidates:\n" + "\n".join(f"{i + 1}. **{n}** · {sc}% match · {st_}" for i, (_, n, sc, st_) in enumerate(R)) if R else "No applications found for that job (or it isn't yours)."
def take_resume(u, f):
    t = read_resume(f)
    if len(t.split()) < 20: return "I couldn't read enough text from that file. Please attach a text-based PDF, DOCX or TXT."
    sk, y, e = analyse(t); old = my_profile(u); q("INSERT OR REPLACE INTO profile VALUES(?,?,?,?,?,?)", (u, t, json.dumps(sk), y, e, old[4] if old and old[4] else "")); fb = feedback(t)
    return f"📄 **Resume received.**\n- Skills found: {', '.join(sk) or 'none'}\n- Experience: {y:g} years\n- Education: {e or 'not detected'}\n- Quality: **{max(0, 100 - 12 * len(fb))}/100**\n\n" + ("**To improve:**\n" + "\n".join("- " + x for x in fb) if fb else "Looks complete!") + "\n\nSay `find jobs for me` to see matches."
def bot(msg, u, name, role):
    s = SIA.polarity_scores(msg)["compound"]; low = msg.lower(); js = role == "jobseeker"
    pre = "I'm sorry this has been frustrating, let me help. " if s < -0.4 else ("Great to hear! " if s > 0.5 else "")
    m = re.search(r"\bapply\b\D{0,15}(\d+)", low)
    if m and js: return s, apply_job(u, name, int(m.group(1)))
    m = re.search(r"\bsave\b\D{0,15}(\d+)", low)
    if m and js: q("INSERT INTO events VALUES(?,?,?,?)", (u, int(m.group(1)), "save", now())); return s, f"🔖 Saved job #{m.group(1)}. I'll use it to improve your recommendations."
    m = re.search(r"\bconfirm\b\D{0,12}(\d+)", low)
    if m and js: return s, confirm_slot(u, name, int(m.group(1)))
    m = re.search(r"candidates?\b.*?\bjob\b\D{0,5}(\d+)", low)
    if m and not js: return s, top_candidates(u, role, int(m.group(1)))
    m = re.search(r"\b(?:details?|job)\b\D{0,10}(\d+)", low)
    if m: return s, job_info(int(m.group(1)))
    docs = [x for v in INTENTS.values() for x in v]; own = [k for k, v in INTENTS.items() for _ in v]; faq = [a for a, b in FAQ]
    sim, sem = similarity(msg, docs + faq); i = int(sim[:len(docs)].argmax()); intent = own[i] if sim[i] >= (0.45 if sem else 0.35) else None
    fbest = float(sim[len(docs):].max())
    if intent and fbest > float(sim[i]): intent = None
    if intent is None and fbest < (0.5 if sem else 0.3):  # keyword safety net
        intent = "recommend" if re.search(r"recommend|suggest|find .*job|jobs? for|openings?", low) else "status" if re.search(r"status|my application|applied", low) else "interview" if re.search(r"interview", low) and re.search(r"my|when|slot|scheduled", low) else "resume" if re.search(r"\b(resume|cv)\b", low) and re.search(r"review|feedback|improve|check|analy", low) and js else None
    first = name.split()[0] if name else "there"
    if intent == "greet": return s, f"Hi {first}! 👋 I'm TalentBot. " + ("I can find jobs, review your resume (attach it with 📎), apply for you, track applications and book interviews." if js else "Ask me about posting jobs, ranking applicants or hiring policies, or say `candidates for job 3`.")
    if intent == "thanks": return s, "You're welcome! Anything else I can help with?"
    if intent in ("recommend", "status", "interview", "resume") and not js: return s, "That's a job-seeker feature. Recruiters can use the Candidates and Post job pages from the menu."
    if intent == "recommend":
        p = my_profile(u); sk = skills_in(msg) or (json.loads(p[0]) if p and p[0] else [])
        if not sk: return s, pre + "Tell me your skills (for example 'jobs for python and sql') or attach your resume with 📎."
        return s, pre + "Top matches for " + ", ".join(sk) + ":\n" + job_lines(recommend(((p[1] if p else "") + " " + " ".join(sk)), sk, u, 4))
    if intent == "status":
        R = q("SELECT j.id,j.title,a.status FROM apps a JOIN jobs j ON j.id=a.job WHERE a.u=?", (u,))
        return s, pre + ("Your applications:\n" + "\n".join(f"- #{a} {b}: **{c}**" for a, b, c in R) if R else "You have no applications yet. Say `find jobs for me` to start.")
    if intent == "interview":
        R = q("SELECT s.id,j.title,s.whn,s.status FROM slots s JOIN apps a ON a.id=s.app JOIN jobs j ON j.id=a.job WHERE a.u=?", (u,))
        return s, pre + ("Your interviews:\n" + "\n".join(f"- Slot #{a} · {b} · {c} · {d}" for a, b, c, d in R) + "\n\nSay `confirm slot 5` to confirm a proposed time." if R else "No interview slots yet. Recruiters will propose times after shortlisting.")
    if intent == "resume":
        p = my_profile(u)
        if not p: return s, "Attach your resume with the 📎 button and I'll review it."
        fb = feedback(p[1]); return s, f"Resume quality: **{max(0, 100 - 12 * len(fb))}/100**.\n" + ("\n".join("- " + x for x in fb) if fb else "It looks complete!")
    fs = sim[len(docs):]; j = int(fs.argmax()); ans = FAQ[j][1] if fs[j] >= (0.38 if sem else 0.12) else None
    return s, pre + (llm(msg, ans or "No FAQ matches; answer only about recruitment in general.") or ans or "I'm not sure about that. Try `find jobs for me`, `status`, `review my resume`, or ask how hiring works.")
def handle(m, files):
    out = []
    if files and S.role == "jobseeker": out.append(take_resume(S.u, files[0]))
    if m:
        sc, a = bot(m, S.u, S.name, S.role); q("INSERT INTO chat VALUES(?,?,?,?,?)", (S.u, now(), "user", m, sc)); out.append(a)
    elif files and S.role != "jobseeker": out.append("Attachments are only used for job-seeker resumes.")
    return "\n\n".join(out)
def chat_box():
    ph = tr("Ask me about jobs, your applications or hiring policies")
    try: return st.chat_input(ph, accept_file=True, file_type=["pdf", "docx", "txt"])
    except TypeError: return st.chat_input(ph)
def assistant():
    st.markdown('<div class="chat-head"><div class="av">💼</div><div><b>TalentBot</b><span>● online · your recruitment assistant</span></div></div>', unsafe_allow_html=True); S.setdefault("hist", [])
    for r, t in S.hist: st.chat_message(r, avatar="🧑" if r == "user" else "💼").write(t)
    if not S.hist:
        st.chat_message("assistant", avatar="💼").write(f"Hi {S.name.split()[0]}! 👋 " + ("Attach your resume with 📎 and I'll analyse it, find matching jobs, and apply for you." if S.role == "jobseeker" else "Ask me about posting jobs, ranking applicants or hiring policies."))
        chips = ["💼 Find jobs for me", "📄 Review my resume", "📊 Application status", "📅 My interviews", "❓ How does hiring work?"] if S.role == "jobseeker" else ["❓ How do I post a job?", "❓ How are applicants ranked?", "❓ What is the recruitment process?"]
        for c, t in zip(st.columns(len(chips)), chips):
            if c.button(t, key="chip" + t): S.pending = t.split(" ", 1)[1]; st.rerun()
    inp = chat_box(); m = S.pop("pending", None); files = []
    if inp:
        m = inp if isinstance(inp, str) else getattr(inp, "text", None); files = [] if isinstance(inp, str) else (getattr(inp, "files", None) or [])
    if m or files:
        label = ((m or "") + "".join(f"\n📎 {f.name}" for f in files)).strip(); st.chat_message("user", avatar="🧑").write(label)
        with st.chat_message("assistant", avatar="💼"):
            with st.spinner("TalentBot is typing..."): a = handle(m or "", files)
            st.write(a)
        S.hist += [("user", label), ("assistant", a)]

# ---------- job seeker pages ----------
def resume():
    st.header(tr("Resume")); p = my_profile(S.u)
    f = st.file_uploader("Upload resume (PDF, DOCX or TXT)", type=["pdf", "docx", "txt"]); loc = st.text_input("Preferred location", p[4] if p and p[4] else "")
    if f and st.button("Analyse and save"):
        t = read_resume(f)
        if len(t.split()) < 20: st.error("Could not read enough text from this file."); return
        sk, y, e = analyse(t); q("INSERT OR REPLACE INTO profile VALUES(?,?,?,?,?,?)", (S.u, t, json.dumps(sk), y, e, loc)); p = my_profile(S.u)
    if not p: st.info("Upload your resume to get skills extraction and feedback."); return
    fb = feedback(p[1]); c = st.columns(3); c[0].metric("Resume quality", f"{max(0, 100 - 12 * len(fb))}/100"); c[1].metric("Experience (years)", f"{p[2]:g}"); c[2].metric("Skills found", len(json.loads(p[0])))
    st.write("**Skills:** " + (", ".join(json.loads(p[0])) or "none found")); st.write("**Education:** " + (p[3] or "not detected"))
    st.write("**Feedback**"); [st.write("- " + x) for x in fb] if fb else st.success("Looks complete.")
def job_detail(r):
    jid = int(r["id"]); need = json.loads(r["skills"]); st.subheader(f"{r['title']} - {r['company']}"); st.write(f"📍 {r['city']} · {r['type']} · ₹{r['salary']} LPA"); st.write(r["descr"])
    p = my_profile(S.u); mine = json.loads(p[0]) if p and p[0] else []
    st.write("**Matched:** " + (", ".join(sorted(set(need) & set(mine))) or "none") + "  |  **Missing:** " + (", ".join(sorted(set(need) - set(mine))) or "none"))
    if st.button(tr("Save job"), key=f"sv{jid}"): q("INSERT INTO events VALUES(?,?,?,?)", (S.u, jid, "save", now())); st.success("Saved")
    if q("SELECT 1 FROM apps WHERE job=? AND u=?", (jid, S.u)): st.info("You have already applied for this job."); return
    if not p: st.warning("Upload your resume first (Resume page) so we can pre-fill your application."); return
    draft = f"Dear Hiring Team,\n\nI am applying for the {r['title']} role at {r['company']}. I have {p[2]:g} years of experience and skills in {', '.join(sorted(set(need) & set(mine)) or mine[:5])}. I would welcome the chance to discuss how I can contribute.\n\nRegards,\n{S.name}"
    with st.form(f"ap{jid}"):
        letter = st.text_area("Cover letter (auto-drafted, edit freely)", draft, height=170)
        if st.form_submit_button(tr("Apply")):
            q("INSERT INTO apps(job,u,ts,status,letter,score) VALUES(?,?,?,?,?,?)", (jid, S.u, now(), "Applied", letter, fit_score(p[1], need, r["descr"])))
            q("INSERT INTO events VALUES(?,?,?,?)", (S.u, jid, "apply", now()))
            notify(S.u, f"Application submitted for {r['title']} at {r['company']}."); o = q("SELECT owner FROM jobs WHERE id=?", (jid,), True)
            if o: notify(o[0], f"New application from {S.name} for {r['title']}.")
            st.success("Application submitted. You will be notified of updates."); st.rerun()
def search():
    st.header(tr("Job search")); J = jobs_df(); c = st.columns(4)
    kw = c[0].text_input("Keyword"); locs = c[1].multiselect("Location", sorted(J["city"].unique())); typ = c[2].multiselect("Type", sorted(J["type"].unique())); sal = c[3].slider("Min salary (LPA)", 0.0, 30.0, 0.0)
    sk = st.multiselect("Required skills", SKILLS); M = J[J.salary >= sal]
    if kw: M = M[(M.title + " " + M.company + " " + M.descr).str.contains(kw, case=False, regex=False)]
    if locs: M = M[M["city"].isin(locs)]
    if typ: M = M[M["type"].isin(typ)]
    if sk: M = M[M.skills.apply(lambda s: set(sk) <= set(json.loads(s)))]
    st.caption(f"{len(M)} jobs found"); st.dataframe(M[["id", "title", "company", "city", "type", "salary"]], hide_index=True)
    if M.empty: return
    jid = st.selectbox("Open job id", M.id.tolist(), format_func=lambda i: f"{i} - {M[M.id == i].title.iloc[0]} ({M[M.id == i].company.iloc[0]})")
    job_detail(M[M.id == jid].iloc[0])
def recs():
    st.header(tr("Recommendations")); p = my_profile(S.u)
    if not p: st.info("Upload your resume first so we can match jobs to your skills."); return
    extra = st.text_input("Preferences (optional, e.g. remote data analyst)")
    for r in recommend(p[1] + " " + extra, json.loads(p[0]), S.u, 8).itertuples():
        with st.expander(f"{r.title} · {r.company} · {r.city} — {int(r.match)}% match"):
            need = json.loads(r.skills); st.write(r.descr); st.write("**Matched:** " + (", ".join(sorted(set(need) & set(json.loads(p[0])))) or "none") + "  |  **Missing:** " + (", ".join(sorted(set(need) - set(json.loads(p[0])))) or "none"))
def my_apps():
    st.header(tr("Applications")); R = q("SELECT j.title,j.company,a.ts,a.status,a.score FROM apps a JOIN jobs j ON j.id=a.job WHERE a.u=? ORDER BY a.id DESC", (S.u,))
    st.dataframe(pd.DataFrame(R, columns=["job", "company", "applied", "status", "match %"]), hide_index=True) if R else st.info("No applications yet.")
def ics(title, whn):
    s = dt.datetime.strptime(whn, "%Y-%m-%d %H:%M"); e = s + dt.timedelta(hours=1); f = "%Y%m%dT%H%M%S"
    return f"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//TalentBot//EN\r\nBEGIN:VEVENT\r\nUID:{s:{f}}@talentbot\r\nDTSTAMP:{s:{f}}\r\nDTSTART:{s:{f}}\r\nDTEND:{e:{f}}\r\nSUMMARY:Interview - {title}\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
def my_interviews():
    st.header(tr("Interviews")); R = q("SELECT s.id,j.title,j.company,s.whn,s.status,a.id FROM slots s JOIN apps a ON a.id=s.app JOIN jobs j ON j.id=a.job WHERE a.u=? ORDER BY s.id DESC", (S.u,))
    if not R: st.info("No interview slots yet. Recruiters will propose times after shortlisting."); return
    st.dataframe(pd.DataFrame([r[1:5] for r in R], columns=["job", "company", "time", "status"]), hide_index=True)
    prop = [r for r in R if r[4] == "Proposed"]
    if prop:
        pick = st.radio("Choose a slot", prop, format_func=lambda r: f"{r[1]} at {r[2]}: {r[3]}")
        if st.button("Confirm this slot"):
            q("UPDATE slots SET status='Confirmed' WHERE id=?", (pick[0],)); q("UPDATE slots SET status='Declined' WHERE app=? AND id!=? AND status='Proposed'", (pick[5], pick[0]))
            q("UPDATE apps SET status='Interview scheduled' WHERE id=?", (pick[5],)); o = q("SELECT owner FROM jobs WHERE id=(SELECT job FROM apps WHERE id=?)", (pick[5],), True)
            if o: notify(o[0], f"{S.name} confirmed the interview for {pick[1]} on {pick[3]}.")
            notify(S.u, f"Interview confirmed: {pick[1]} on {pick[3]}."); st.rerun()
    for r in R:
        if r[4] == "Confirmed": st.download_button(f"📅 Add to Google Calendar / Outlook: {r[1]} ({r[3]})", ics(r[1], r[3]), f"interview_{r[0]}.ics", "text/calendar", key=f"ics{r[0]}")
def notes():
    st.header(tr("Notifications"))
    for ts, msg in q("SELECT ts,msg FROM note WHERE u=? ORDER BY id DESC", (S.u,)): st.info(f"{ts} - {msg}")

# ---------- recruiter / HR pages ----------
def post_job():
    st.header(tr("Post job"))
    with st.form("pj"):
        c = st.columns(3); t = c[0].text_input("Job title"); co = c[1].text_input("Company"); ci = c[2].text_input("Location", "Chennai")
        c = st.columns(3); ty = c[0].selectbox("Type", ["Full-time", "Internship", "Contract"]); sa = c[1].number_input("Salary (LPA)", 0.0, 100.0, 6.0); sk = c[2].multiselect("Required skills", SKILLS)
        d = st.text_area("Description")
        if st.form_submit_button("Publish job"):
            if not (t and co and sk): st.error("Title, company and at least one skill are required.")
            else: q("INSERT INTO jobs(title,company,loc,type,salary,skills,descr,owner,posted) VALUES(?,?,?,?,?,?,?,?,?)", (t, co, ci, ty, sa, json.dumps(sorted(sk)), d, S.u, now())); st.success("Job published.")
def candidates():
    st.header(tr("Candidates")); J = q("SELECT id,title,company FROM jobs" + ("" if S.role == "hr" else " WHERE owner=?"), () if S.role == "hr" else (S.u,))
    if not J: st.info("No jobs yet. Use Post job first."); return
    jid = st.selectbox("Job", [j[0] for j in J], format_func=lambda i: next(f"{j[1]} - {j[2]}" for j in J if j[0] == i))
    R = q("SELECT a.id,u.name,a.score,a.status,COALESCE(p.years,0),COALESCE(p.skills,'[]'),a.u FROM apps a JOIN users u ON u.u=a.u LEFT JOIN profile p ON p.u=a.u WHERE a.job=? ORDER BY a.score DESC", (jid,))
    if not R: st.info("No applications yet."); return
    c = st.columns(2); mn = c[0].slider("Minimum match score", 0, 100, 0); sk = c[1].multiselect("Must have skills", SKILLS, key="cs")
    D = pd.DataFrame([(i + 1, r[0], r[1], r[2], r[3], r[4], ", ".join(json.loads(r[5]))) for i, r in enumerate(R) if r[2] >= mn and set(sk) <= set(json.loads(r[5]))], columns=["rank", "app id", "candidate", "match %", "status", "years", "skills"])
    st.dataframe(D, hide_index=True)
    if D.empty: return
    aid = st.selectbox("Application id", D["app id"].tolist()); who = next(r for r in R if r[0] == aid)
    with st.expander("Cover letter"): st.write(q("SELECT letter FROM apps WHERE id=?", (aid,), True)[0])
    c = st.columns([3, 1]); stt = c[0].radio("Set status", ["Under review", "Shortlisted", "Rejected", "Offered"], horizontal=True)
    if c[1].button("Update status"): q("UPDATE apps SET status=? WHERE id=?", (stt, aid)); notify(who[6], f"Your application status changed to: {stt}."); st.rerun()
    with st.form("sch"):
        c = st.columns(2); d = c[0].date_input("Interview date"); times = c[1].multiselect("Time options", ["10:00", "11:00", "14:00", "15:00", "16:00"], default=["10:00", "14:00"])
        if st.form_submit_button("Propose interview slots") and times:
            for tm in times: q("INSERT INTO slots(app,whn,status) VALUES(?,?,?)", (aid, f"{d} {tm}", "Proposed"))
            notify(who[6], f"Interview slots proposed for {d}. Open Interviews to confirm one."); st.success("Slots sent to the candidate.")
def cand_search():
    st.header(tr("Candidate search")); c = st.columns(3); sk = c[0].multiselect("Skills (all required)", SKILLS); yr = c[1].slider("Minimum years of experience", 0, 15, 0); lc = c[2].text_input("Location contains")
    R = q("SELECT u.name,u.email,p.years,p.skills,p.loc FROM profile p JOIN users u ON u.u=p.u WHERE u.role='jobseeker'")
    D = pd.DataFrame([(a, b, c_, ", ".join(json.loads(d)), e) for a, b, c_, d, e in R if c_ >= yr and set(sk) <= set(json.loads(d)) and lc.lower() in (e or "").lower()], columns=["name", "email", "years", "skills", "location"])
    st.caption(f"{len(D)} candidates"); st.dataframe(D, hide_index=True)
def analytics():
    st.header(tr("Analytics")); c = st.columns(4)
    c[0].metric("Job seekers", q("SELECT COUNT(*) FROM users WHERE role='jobseeker'", (), True)[0]); c[1].metric("Recruiters", q("SELECT COUNT(*) FROM users WHERE role='recruiter'", (), True)[0])
    c[2].metric("Jobs", q("SELECT COUNT(*) FROM jobs", (), True)[0]); c[3].metric("Applications", q("SELECT COUNT(*) FROM apps", (), True)[0])
    st.subheader("Application funnel"); R = q("SELECT status,COUNT(*) FROM apps GROUP BY status")
    st.bar_chart(pd.DataFrame(R, columns=["status", "count"]).set_index("status")) if R else st.caption("No applications yet.")
    st.subheader("Skills in demand"); K = Counter(s for (j,) in q("SELECT skills FROM jobs") for s in json.loads(j)).most_common(10); st.bar_chart(pd.DataFrame(K, columns=["skill", "jobs"]).set_index("skill"))
    st.subheader("Chatbot user sentiment"); X = [r[0] for r in q("SELECT sent FROM chat WHERE role='user'")]
    st.bar_chart(pd.Series(["Positive" if x > .3 else "Negative" if x < -.3 else "Neutral" for x in X]).value_counts()) if X else st.caption("No chats yet.")
def users():
    st.header(tr("Users"))
    with st.form("nu"):
        c = st.columns(4); n = c[0].text_input("Name"); u = c[1].text_input("Username"); p = c[2].text_input("Password", type="password"); r = c[3].selectbox("Role", ["recruiter", "hr", "jobseeker"])
        go = st.form_submit_button("Create")
        if go and not (n and u and len(p) >= 8): st.error("Fill every field and use a password of 8 or more characters.")
        elif go: st.error("Username taken") if q("SELECT 1 FROM users WHERE u=?", (u,)) else (add_user(u, p, r, n), st.success("Created"))
    st.dataframe(pd.DataFrame(q("SELECT u,name,role,email FROM users"), columns=["username", "name", "role", "email"]), hide_index=True)
    d = st.text_input("Delete username")
    if st.button("Delete") and d not in ("admin", ""): q("DELETE FROM users WHERE u=?", (d,)); st.rerun()

# ---------- authentication + router ----------
def auth():
    st.title("💼 TalentBot: Smart Recruitment"); prefs(st); t1, t2 = st.tabs([tr("Login"), tr("Register")])
    with t1:
        u = st.text_input(tr("Username"), key="lu"); p = st.text_input(tr("Password"), type="password", key="lp")
        if st.button(tr("Login")):
            r = q("SELECT pw,salt,role,name FROM users WHERE u=?", (u,), True)
            if r and h(p, r[1]) == r[0]: S.u, S.role, S.name = u, r[2], r[3]; st.rerun()
            else: st.error("Invalid username or password")
        if ADMIN_PW == "Admin@123": st.caption("First HR admin login: admin / Admin@123 (set ADMIN_PASSWORD to change).")
    with t2:
        n = st.text_input(tr("Full name")); e = st.text_input(tr("Email")); u2 = st.text_input(tr("Username"), key="ru"); p2 = st.text_input(tr("Password") + " (8+)", type="password", key="rp")
        role = st.radio("I am a", ["jobseeker", "recruiter"], format_func=lambda x: "Job seeker" if x == "jobseeker" else "Recruiter", horizontal=True)
        if st.button(tr("Create account")):
            if not (n and u2 and len(p2) >= 8 and re.match(r"[^@\s]+@[^@\s]+\.[^@\s]+$", e)): st.error("Fill every field, use a valid email and a password of 8+ characters.")
            elif q("SELECT 1 FROM users WHERE u=?", (u2,)): st.error("Username taken")
            else: add_user(u2, p2, role, n, e); st.success("Account created. Please log in.")
style()
if "u" not in S: auth(); st.stop()
P = {"jobseeker": {"Assistant": assistant, "Resume": resume, "Job search": search, "Recommendations": recs, "Applications": my_apps, "Interviews": my_interviews, "Notifications": notes},
     "recruiter": {"Post job": post_job, "Candidates": candidates, "Candidate search": cand_search, "Assistant": assistant, "Notifications": notes},
     "hr": {"Analytics": analytics, "Candidates": candidates, "Candidate search": cand_search, "Users": users, "Assistant": assistant, "Notifications": notes}}[S.role]
P = {"Assistant": P["Assistant"], **{k: v for k, v in P.items() if k != "Assistant"}}
st.sidebar.title("💼 TalentBot"); st.sidebar.write(f"{S.name} ({S.role})"); prefs(st.sidebar)
if st.sidebar.button("➕ New chat"): S.hist = []; S.goto = "Assistant"
if S.get("goto") in P: S.nav = S.pop("goto")
pg = st.sidebar.radio(tr("Menu"), list(P), key="nav", format_func=tr)
if st.sidebar.button(tr("Logout")): S.clear(); st.rerun()
P[pg]()
st.caption("Sample job data. Decision-support tool: final hiring decisions stay with humans.")
