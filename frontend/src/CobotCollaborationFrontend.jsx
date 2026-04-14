import { useEffect, useMemo, useState } from 'react'

const API_BASE = 'http://127.0.0.1:8000'

const presetQuestions = [
  'What will you do next?',
  'What if I pick the part first?',
  'Why are you waiting?',
  'What happens if I enter the zone?'
]

const stateFieldLabels = {
  task_step: 'Task step',
  next_waypoint: 'Next waypoint',
  human_zone: 'Human zone',
  part_present: 'Part status',
  fixture_loaded: 'Fixture',
  safety_mode: 'Safety mode'
}

function prettyValue(key, value) {
  if (key === 'part_present') return value ? 'Present' : 'Missing'
  if (key === 'fixture_loaded') return value ? 'Loaded' : 'Empty'
  return String(value).replaceAll('_', ' ')
}

export default function CobotCollaborationFrontend() {
  const [question, setQuestion] = useState('What will you do next?')
  const [isListening, setIsListening] = useState(false)
  const [isSpeaking, setIsSpeaking] = useState(false)
  const [loading, setLoading] = useState(false)
  const [scenarios, setScenarios] = useState([])
  const [selectedScenario, setSelectedScenario] = useState('normal_cycle')
  const [state, setState] = useState(null)
  const [messages, setMessages] = useState([
    {
      role: 'robot',
      text: 'Hello. I can explain my next action, why I am waiting, and how I will react to common operator actions.',
      ts: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    }
  ])

  useEffect(() => {
    loadState()
    loadScenarios()
  }, [])

  async function loadState() {
    try {
      const res = await fetch(`${API_BASE}/api/workcell/state`)
      const data = await res.json()
      setState(data)
    } catch {
      pushRobotMessage('I could not load the workcell state from the backend.')
    }
  }

  async function loadScenarios() {
    try {
      const res = await fetch(`${API_BASE}/api/mock/scenarios`)
      const data = await res.json()
      setScenarios(data.scenarios || [])
    } catch {
      setScenarios(['normal_cycle'])
    }
  }

  function timestamp() {
    return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }

  function pushHumanMessage(text) {
    setMessages((prev) => [...prev, { role: 'human', text, ts: timestamp() }])
  }

  function pushRobotMessage(text) {
    setMessages((prev) => [...prev, { role: 'robot', text, ts: timestamp() }])
  }

  async function speakText(text) {
    try {
      setIsSpeaking(true)
      await fetch(`${API_BASE}/api/speech/speak`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text })
      })

      if ('speechSynthesis' in window) {
        const utterance = new SpeechSynthesisUtterance(text)
        utterance.rate = 1
        utterance.pitch = 1
        utterance.onend = () => setIsSpeaking(false)
        window.speechSynthesis.cancel()
        window.speechSynthesis.speak(utterance)
      } else {
        window.setTimeout(() => setIsSpeaking(false), 1500)
      }
    } catch {
      setIsSpeaking(false)
    }
  }

  async function askRobot(overrideQuestion = null) {
    const finalQuestion = (overrideQuestion ?? question).trim()
    if (!finalQuestion || !state) return

    setLoading(true)
    pushHumanMessage(finalQuestion)

    try {
      const res = await fetch(`${API_BASE}/api/question/answer`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: finalQuestion, state })
      })
      const data = await res.json()
      pushRobotMessage(data.answer_text)
      await speakText(data.speak_text)
    } catch {
      pushRobotMessage('I could not reach the explanation service.')
    } finally {
      setLoading(false)
    }
  }

  async function startMockVoiceInput() {
    setIsListening(true)
    try {
      const res = await fetch(`${API_BASE}/api/voice/transcribe`, { method: 'POST' })
      const data = await res.json()
      setQuestion(data.text)
    } catch {
      setQuestion('What will you do next?')
    } finally {
      setIsListening(false)
    }
  }

  async function applyScenario(name) {
    setSelectedScenario(name)
    try {
      const res = await fetch(`${API_BASE}/api/mock/scenarios/${name}`, { method: 'POST' })
      const data = await res.json()
      setState(data)
      pushRobotMessage(`Loaded scenario: ${name.replaceAll('_', ' ')}.`)
    } catch {
      pushRobotMessage('I could not load the selected scenario.')
    }
  }

  async function resetState() {
    try {
      const res = await fetch(`${API_BASE}/api/workcell/reset`, { method: 'POST' })
      const data = await res.json()
      setState(data)
      setSelectedScenario('normal_cycle')
      pushRobotMessage('Workcell state reset to the normal cycle.')
    } catch {
      pushRobotMessage('I could not reset the workcell state.')
    }
  }

  const contextCards = useMemo(() => {
    if (!state) return []
    return Object.entries(stateFieldLabels).map(([key, label]) => ({ label, value: prettyValue(key, state[key]) }))
  }, [state])

  return (
    <div className="page-shell">
      <div className="hero-bar">
        <div>
          <div className="eyebrow">Shared Workcell Assistant</div>
          <h1>Collaboration Demo</h1>
          <p>
            Ask what the cobot will do next, why it is waiting, or how it will react if you the situation.
          </p>
        </div>
        <div className="status-panel">
          <div className="status-title">Robot state</div>
          <div className="status-row">
            <span className={`status-dot ${state?.safety_mode === 'stopped' ? 'danger' : 'ok'}`} />
            <span>{state?.safety_mode === 'stopped' ? 'Stopped' : 'Ready for collaborative cycle'}</span>
          </div>
          <div className="status-subtle">Current task: {state?.current_task ?? 'Loading...'}</div>
          <div className="status-subtle">Robot: {state?.robot_name ?? 'Loading...'}</div>
        </div>
      </div>

      <div className="layout-grid">
        <section className="card stack-gap">
          <div className="section-head">
            <div>
              <h2>Ask the robot</h2>
              <p>Type a question or use the voice-input button.</p>
            </div>
            <button className="ghost-button" onClick={startMockVoiceInput}>
              {isListening ? 'Listening...' : 'Start voice input'}
            </button>
          </div>

          <div className="ask-row">
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Example: What will you do next?"
            />
            <button className="primary-button" onClick={() => askRobot()} disabled={loading || !state}>
              {loading ? 'Asking...' : 'Ask robot'}
            </button>
          </div>

          <div className="preset-grid">
            {presetQuestions.map((preset) => (
              <button key={preset} className="preset-chip" onClick={() => setQuestion(preset)}>
                {preset}
              </button>
            ))}
          </div>
        </section>

        <section className="card stack-gap tall-card">
          <div className="section-head">
            <div>
              <h2>Robot voice & explanation</h2>
              <p>Every answer appears as readable text is automatically spoken aloud by the browser.</p>
            </div>
            <div className={`speech-badge ${isSpeaking ? 'active' : ''}`}>{isSpeaking ? 'Speaking' : 'Idle'}</div>
          </div>

          <div className="messages-panel">
            {messages.map((message, index) => (
              <div key={`${message.role}-${index}`} className={`message ${message.role}`}>
                <div className="message-meta">
                  <span>{message.role === 'robot' ? 'Robot' : 'Operator'}</span>
                  <span>{message.ts}</span>
                </div>
                <div>{message.text}</div>
              </div>
            ))}
          </div>
        </section>

        <section className="card stack-gap">
          <div className="section-head">
            <div>
              <h2>Mock robot-state scenarios</h2>
              <p>Change the backend state to test different explanations without a real cobot.</p>
            </div>
            <button className="subtle-button" onClick={resetState}>Reset state</button>
          </div>

          <div className="scenario-row">
            <select value={selectedScenario} onChange={(e) => setSelectedScenario(e.target.value)}>
              {scenarios.map((scenario) => (
                <option key={scenario} value={scenario}>
                  {scenario.replaceAll('_', ' ')}
                </option>
              ))}
            </select>
            <button className="secondary-button" onClick={() => applyScenario(selectedScenario)}>
              Load scenario
            </button>
          </div>

          <div className="scenario-buttons">
            {scenarios.map((scenario) => (
              <button key={scenario} className="scenario-pill" onClick={() => applyScenario(scenario)}>
                {scenario.replaceAll('_', ' ')}
              </button>
            ))}
          </div>
        </section>

       <section className="card stack-gap">
  <div className="section-head compact">
    <div>
      <h2>Digital twin</h2>
      <p>A real-time view of the cobot twin can be embedded here later.</p>
    </div>
  </div>

  <div
    style={{
      minHeight: '260px',
      border: '1px dashed rgba(125, 211, 252, 0.35)',
      borderRadius: '20px',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      background: 'rgba(2, 6, 23, 0.35)'
    }}
  >
    <div style={{ textAlign: 'center', color: '#94a3b8' }}>
      <div style={{ fontSize: '0.8rem', textTransform: 'uppercase', letterSpacing: '0.18em' }}>
        Placeholder
      </div>
      <div style={{ marginTop: '10px', fontSize: '1.1rem', fontWeight: 600, color: '#e2e8f0' }}>
        Cobot twin placeholder
      </div>
      <div style={{ marginTop: '8px', fontSize: '0.95rem' }}>
        Future embedded digital twin / real-time visualization
      </div>
    </div>
  </div>
</section>

<section className="card stack-gap">
  <div className="section-head compact">
    <div>
      <h2>Live workcell context</h2>
      <p>These values come from the backend mock state.</p>
    </div>
  </div>

  <div className="context-grid">
    {contextCards.map((item) => (
      <div className="context-card" key={item.label}>
        <div className="context-label">{item.label}</div>
        <div className="context-value">{item.value}</div>
      </div>
    ))}
  </div>
</section>
      </div>
    </div>
  )
}
