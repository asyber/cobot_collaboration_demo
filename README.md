# Cobot Collaboration Starter Package

A local demo package for a human–cobot collaboration assistant.

## What is included

* **Frontend:** React + Vite operator UI
* **Backend:** FastAPI explanation service
* **Mock robot-state endpoints:** switch between scenarios without a real cobot
* **Browser speech output:** the UI reads robot answers aloud

## Demo features

* Ask: **What will you do next?**
* Ask: **Why are you waiting?**
* Ask hypothetical questions such as **What happens if I enter the zone?**
* Load mock scenarios like **tool missing** or **fixture empty**
* See the current workcell state in the UI

## Folder structure

```text
cobot-starter-package/
├── backend/
│   ├── main.py
│   ├── requirements.txt
│   └── README.md
├── frontend/
│   ├── package.json
│   ├── vite.config.js
│   ├── index.html
│   ├── src/
│   │   ├── App.jsx
│   │   ├── CobotCollaborationFrontend.jsx
│   │   ├── main.jsx
│   │   └── styles.css
│   └── README.md
└── README.md
```

## 1\) Start the backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

On Windows PowerShell:

```powershell
cd backend
python -m venv .venv
.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Backend docs:

```text
http://127.0.0.1:8000/docs
```

## 2\) Start the frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Frontend URL:

```text
http://127.0.0.1:5173
```

## Available mock endpoints

* `GET /api/workcell/state`
* `POST /api/workcell/state`
* `POST /api/workcell/reset`
* `GET /api/mock/scenarios`
* `POST /api/mock/scenarios/{scenario\_name}`
* `POST /api/question/answer`
* `POST /api/voice/transcribe`
* `POST /api/speech/speak`

## Included scenarios

* `normal\_cycle`
* `operator\_enters\_zone`
* `fixture\_empty`
* `tool\_missing`
* `waiting\_confirmation`

## Safety note

This starter package is for **explanation and demo behavior**, not direct motion control. Keep any AI or conversational layer outside the robot safety chain.

