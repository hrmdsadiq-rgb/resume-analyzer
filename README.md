

https://github.com/user-attachments/assets/2f2b59e9-5c22-4808-b2b4-ebecfe449c46

## Run locally

- python -m venv venv
- venv\Scripts\activate
- pip install -r requirements.txt
- set GEMINI_API_KEY=your-gemini-key
- set ACCESS_CODE=choose-a-secret-code
- python Resume_Analyzer.py

Open http://127.0.0.1:5000

## AI features and access code

The local ATS analysis is open to everyone. Gemini AI insights and resume rewriting
require an access code, which protects the API quota. To try the AI features on the
live demo, contact me for a code.

## Deploy (Render)

- Build command: pip install -r requirements.txt
- Start command: gunicorn Resume_Analyzer:app --timeout 120
- Environment variables: GEMINI_API_KEY, ACCESS_CODE

## Contact 

- mail : hrmdsadiq@gmail.com
- Linkedin : https://www.linkedin.com/in/mohammedsadiqhr
