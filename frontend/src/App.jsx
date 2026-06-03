import { useState, useEffect, useRef } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { Activity, ShieldAlert, FileText, ChevronRight, RefreshCw, Upload, Loader } from 'lucide-react'
import './App.css'

function App() {
  const [patients, setPatients] = useState([])
  const [activePatient, setActivePatient] = useState(null)
  const [summaryData, setSummaryData] = useState({ summary: '', flags: '' })
  const [loading, setLoading] = useState(false)
  
  // Upload state
  const [isUploading, setIsUploading] = useState(false)
  const fileInputRef = useRef(null)

  const fetchPatients = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/patients')
      const data = await res.json()
      setPatients(data.patients || [])
    } catch (err) {
      console.error("Failed to fetch patients:", err)
    }
  }

  // Fetch patients on load
  useEffect(() => {
    fetchPatients()
  }, [])

  const loadSummary = async (patientId) => {
    setLoading(true)
    setActivePatient(patientId)
    try {
      const res = await fetch(`http://localhost:8000/api/summary/${patientId}`)
      const data = await res.json()
      
      const fullText = data.summary || ""
      const flagMarker = "🚨 SAFETY AUDITOR FLAGS"
      const flagIdx = fullText.indexOf(flagMarker)
      
      if (flagIdx !== -1) {
        setSummaryData({
          summary: fullText.substring(0, flagIdx).trim(),
          flags: fullText.substring(flagIdx + flagMarker.length).trim()
        })
      } else {
        setSummaryData({ summary: fullText, flags: '' })
      }
    } catch (err) {
      console.error("Failed to fetch summary:", err)
      setSummaryData({ summary: "Failed to load summary.", flags: '' })
    } finally {
      setLoading(false)
    }
  }

  const handleFileUpload = async (event) => {
    const file = event.target.files[0]
    if (!file) return

    if (!file.name.endsWith('.pdf')) {
      alert("Only PDF files are supported.")
      return
    }

    const formData = new FormData()
    formData.append("file", file)

    setIsUploading(true)
    try {
      // Send to backend which will synchronously process it
      const res = await fetch('http://localhost:8000/api/upload', {
        method: 'POST',
        body: formData,
      })
      
      const data = await res.json()
      if (res.ok) {
        // Refresh list and load new patient
        await fetchPatients()
        loadSummary(data.patient_id)
      } else {
        alert("Extraction failed: " + data.detail)
      }
    } catch (err) {
      console.error("Upload error:", err)
      alert("Network error during upload.")
    } finally {
      setIsUploading(false)
      // Reset input
      if (fileInputRef.current) fileInputRef.current.value = ""
    }
  }

  // Add custom drag resize state for Safety Auditor
  const [auditorWidth, setAuditorWidth] = useState(420)

  const handleResizeStart = (e) => {
    e.preventDefault()
    const startX = e.clientX
    const startWidth = auditorWidth

    const handleMouseMove = (moveEvent) => {
      // moving left increases width, moving right decreases width
      const deltaX = startX - moveEvent.clientX
      const maxAllowed = window.innerWidth * 0.40 // 40% of screen
      const newWidth = Math.min(Math.max(320, startWidth + deltaX), maxAllowed)
      setAuditorWidth(newWidth)
    }

    const handleMouseUp = () => {
      document.removeEventListener('mousemove', handleMouseMove)
      document.removeEventListener('mouseup', handleMouseUp)
    }

    document.addEventListener('mousemove', handleMouseMove)
    document.addEventListener('mouseup', handleMouseUp)
  }

  return (
    <div className="app-container">
      {/* Processing Overlay */}
      {isUploading && (
        <div className="upload-overlay">
          <div className="upload-modal glass-panel">
            <Loader className="loading-spinner" size={64} style={{ marginBottom: '1rem' }} />
            <h2 style={{ color: '#fff' }}>Agent is processing document...</h2>
            <p style={{ color: 'var(--text-muted)' }}>
              This may take 5-10 minutes due to API rate limits.<br/>
              Please do not close this window.
            </p>
          </div>
        </div>
      )}

      <header className="header">
        <h1 className="title-glow">Agentic AI for Discharge Summaries</h1>
        <p className="subtitle">Autonomous ReAct Agent & Safety Auditor</p>
      </header>

      <div className="dashboard">
        {/* Sidebar 1: Patient List & Tools */}
        <aside className="glass-panel" style={{ display: 'flex', flexDirection: 'column' }}>
          <h2 className="sidebar-title">
            <Activity size={18} color="var(--accent-primary)" />
            Processed Patients
          </h2>
          
          <div className="patient-list">
            {patients.length === 0 ? (
              <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>No patients found.</p>
            ) : (
              patients.map(p => (
                <div 
                  key={p.id}
                  className={`patient-card ${activePatient === p.id ? 'active' : ''}`}
                  onClick={() => loadSummary(p.id)}
                >
                  <div>
                    <div className="patient-name">{p.name}</div>
                    <div className="patient-id-badge">{p.id}</div>
                  </div>
                  <ChevronRight size={16} color="var(--text-muted)" />
                </div>
              ))
            )}
          </div>
          
          <div style={{ marginTop: 'auto', paddingTop: '1.5rem', display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <input 
              type="file" 
              accept=".pdf" 
              ref={fileInputRef} 
              style={{ display: 'none' }} 
              onChange={handleFileUpload}
            />
            <button 
              className="btn-primary" 
              style={{ justifyContent: 'center' }}
              onClick={() => fileInputRef.current?.click()}
            >
              <Upload size={16} /> Upload Patient PDF
            </button>
            
            <button 
              className="btn-secondary" 
              style={{ justifyContent: 'center' }}
              onClick={fetchPatients}
            >
              <RefreshCw size={14} /> Refresh List
            </button>
          </div>
        </aside>

        {/* Main Content: Discharge Summary */}
        <main className="main-content glass-panel">
          {!activePatient ? (
            <div className="empty-state">
              <FileText size={48} opacity={0.3} color="var(--accent-primary)" />
              <p>Select a patient record to view the agentic discharge summary.</p>
            </div>
          ) : loading ? (
            <div className="empty-state">
              <RefreshCw className="loading-spinner" size={32} />
              <p>Loading agent trace and summary...</p>
            </div>
          ) : (
            <div className="summary-panel markdown-content">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{summaryData.summary}</ReactMarkdown>
            </div>
          )}
        </main>
        
        {/* Sidebar 2: Safety Auditor */}
        <aside className="auditor-sidebar" style={{ width: auditorWidth }}>
          <div className="custom-resizer" onMouseDown={handleResizeStart}>
            <div className="resizer-knob" />
          </div>
          {(!activePatient || loading) ? (
            <div className="glass-panel empty-state" style={{ height: '100%', opacity: 0.5 }}>
              <ShieldAlert size={32} />
              <p style={{ textAlign: 'center', fontSize: '0.9rem' }}>Safety Auditor is standing by.</p>
            </div>
          ) : summaryData.flags ? (
            <div className="glass-panel auditor-panel">
              <div className="auditor-header">
                <ShieldAlert size={20} />
                SAFETY AUDITOR FLAGS
              </div>
              <div className="auditor-content markdown-content">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{summaryData.flags}</ReactMarkdown>
              </div>
            </div>
          ) : (
            <div className="glass-panel" style={{ height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: 'var(--accent-success)' }}>
              <ShieldAlert size={48} opacity={0.5} style={{ marginBottom: '1rem' }} />
              <h3 style={{ marginBottom: '0.5rem' }}>No Safety Flags</h3>
              <p style={{ textAlign: 'center', fontSize: '0.9rem', color: 'var(--text-muted)' }}>The auditor found no clinical inferences or undocumented anomalies.</p>
            </div>
          )}
        </aside>
      </div>
    </div>
  )
}

export default App
