

https://github.com/user-attachments/assets/2f2b59e9-5c22-4808-b2b4-ebecfe449c46

# Resume Analyzer

Flask app that scores a resume for ATS readiness and uses Google Gemini for semantic analysis and resume rewriting.

## Run locally

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
export GEMINI_API_KEY="your-key"  # Windows (cmd): set GEMINI_API_KEY=your-key
python Resume_Analyzer.py
```

Open http://127.0.0.1:5000

## Deploy (Render)

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn Resume_Analyzer:app`
- Environment variable: `GEMINI_API_KEY`
