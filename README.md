# AI Interviewer 🎙️

An AI-powered voice interview platform that simulates real-world job interviews through natural, real-time voice conversations. It generates resume-based questions, evaluates candidate responses, asks dynamic follow-up questions, and provides detailed interview performance reports.

## 🚀 Key Features

* **Real-Time Voice Interviews:** Natural voice conversations using LiveKit.
* **Resume-Based Questions:** Generate relevant interview questions based on candidate resumes.
* **AI Interviewer:** Automatically starts the interview and asks questions.
* **Speech-to-Text:** Faster-Whisper Tiny for speech recognition.
* **Text-to-Speech:** Edge TTS for natural voice responses.
* **Voice Activity Detection:** Silero VAD for detecting speech and silence.
* **Barge-In Support:** Interrupt the AI interviewer while it is speaking.
* **Dynamic Follow-Up Questions:** AI-generated follow-ups based on candidate responses.
* **AI-Based Evaluation:** Evaluate answers and generate performance scores.
* **Interview History:** Store and review previous interview sessions.
* **PDF Reports:** Generate interview performance reports.

## 🛠️ Tech Stack

|Category|Technologies|
|-|-|
|Programming Language|Python|
|Frontend|Streamlit|
|Backend|FastAPI|
|AI Workflow|LangGraph|
|LLM|Groq|
|Voice Infrastructure|LiveKit|
|Speech-to-Text|Faster-Whisper Tiny|
|Text-to-Speech|Edge TTS|
|Voice Activity Detection|Silero VAD|
|Database|SQLite|
|Testing|Pytest|

## 🏗️ System Architecture

```text
             Candidate
                 |
                 v
       Streamlit Frontend
                 |
                 v
           LiveKit Cloud
                 |
                 v
          LiveKit Agent
                 |
        +--------+--------+
        |                 |
        v                 v
   Silero VAD       Faster-Whisper
        |                 |
        +--------+--------+
                 |
                 v
          Interview Logic
                 |
                 v
          FastAPI Backend
                 |
                 v
             LangGraph
                 |
                 v
            Groq LLM
                 |
        +--------+--------+
        |                 |
        v                 v
   Answer Scoring    Follow-up Questions
        |                 |
        +--------+--------+
                 |
                 v
              Edge TTS
                 |
                 v
          Voice Response
                 |
                 v
             Candidate
```

## 📁 Project Structure

```text
AI_Interviewer/
│
├── app/
│   ├── API routes
│   ├── LangGraph workflow
│   ├── Services
│   └── Database
│
├── frontend/
│   └── Streamlit application
│
├── livekit_agent/
│   └── LiveKit voice agent
│
├── tests/
│   └── Automated tests
│
├── data/
│   └── Runtime database and audio files
│
├── .streamlit/
├── .env.example
├── .gitignore
├── requirements.txt
├── requirements-dev.txt
├── pytest.ini
├── TESTING_REPORT.md
└── README.md
```

## ⚙️ Installation and Setup

### Prerequisites

* Python 3.12
* Git
* Groq API Key
* LiveKit Cloud account and credentials

### 1\. Clone the Repository

```bash
git clone https://github.com/annand07/AI-Interviewer.git
cd AI-Interviewer
```

### 2\. Create Virtual Environment

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
```

### 3\. Install Dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4\. Configure Environment Variables

Create your environment file:

```powershell
Copy-Item .env.example .env
```

Open `.env` and configure your credentials:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=your_supported_groq_model

LIVEKIT_URL=your_livekit_url
LIVEKIT_API_KEY=your_livekit_api_key
LIVEKIT_API_SECRET=your_livekit_api_secret
```

Keep your API keys private. Never upload your `.env` file to GitHub.

## ▶️ Running the Application

Run the following services in three separate terminals.

### Terminal 1: FastAPI Backend

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Terminal 2: LiveKit Voice Agent

```powershell
python -m livekit_agent.agent dev
```

### Terminal 3: Streamlit Frontend

```powershell
python -m streamlit run frontend/app.py --server.address 127.0.0.1
```

Open the application:

**http://localhost:8501**

Configure your interview, allow microphone access, and start your voice interview.

## 🧪 Testing

Run automated tests using:

```powershell
python -m pytest
```

For additional testing information, see [TESTING_REPORT.md](TESTING_REPORT.md).

## 🔐 Security

* API credentials are stored in environment variables.
* `.env` is excluded from version control.
* Virtual environments and Python cache files are excluded.
* Runtime databases and generated audio recordings are excluded.

## 🔮 Future Improvements

* Advanced interview analytics and feedback.
* More interview categories and job roles.
* Improved speech recognition and response latency.
* Enhanced interview performance visualization.
* Deployment for public access.

## 👨‍💻 Author

**Anand Kumar**

Interested in Generative AI, Agentic AI, LLM Applications, RAG Systems, and AI-powered voice agents.

\---

⭐ If you find this project interesting, consider giving it a star!




