import { useCallback, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppShell } from './components/clinical/AppShell'
import { Header } from './components/Header'
import { SourceContext } from './components/SourceContext'
import { SourceDrawer } from './components/SourceDrawer'
import { DemoCta } from './landing/DemoCta'
import { FlowScene } from './landing/FlowScene'
import { Handoff } from './landing/Handoff'
import { Hero } from './landing/Hero'
import { RoleScenes } from './landing/RoleScenes'
import { AuditLogView } from './views/AuditLogView'
import { EncounterView } from './views/EncounterView'
import { InboxView } from './views/InboxView'
import { NewPatientAdmissionView } from './views/NewPatientAdmissionView'
import { WorklistView } from './views/WorklistView'

function LandingPage({
  motion,
  onToggleMotion,
}: {
  motion: 'on' | 'off'
  onToggleMotion: () => void
}) {
  return (
    <div className="min-h-screen bg-ground text-ink antialiased">
      <Header motion={motion} onToggleMotion={onToggleMotion} />
      <main>
        <Hero />
        <FlowScene />
        <RoleScenes />
        <Handoff />
        <DemoCta />
      </main>
    </div>
  )
}

export default function App() {
  const [motion, setMotion] = useState<'on' | 'off'>('on')
  const [sourceId, setSourceId] = useState<string | null>(null)

  const openSource = useCallback((id: string) => setSourceId(id), [])
  const closeSource = useCallback(() => setSourceId(null), [])

  const toggleMotion = () => {
    setMotion((m) => (m === 'on' ? 'off' : 'on'))
    document.documentElement.dataset.motion = motion === 'on' ? 'off' : 'on'
  }

  return (
    <SourceContext.Provider value={{ openSource }}>
      <BrowserRouter>
        <Routes>
          {/* Landing / Marketing View */}
          <Route
            path="/"
            element={<LandingPage motion={motion} onToggleMotion={toggleMotion} />}
          />

          {/* Hospital OS Routes */}
          <Route path="/app" element={<Navigate to="/app/worklist" replace />} />

          <Route
            path="/app/worklist"
            element={
              <AppShell>
                <WorklistView />
              </AppShell>
            }
          />

          <Route
            path="/app/patients/new"
            element={
              <AppShell>
                <NewPatientAdmissionView />
              </AppShell>
            }
          />

          <Route
            path="/app/enc/:encId"
            element={
              <AppShell>
                <EncounterView />
              </AppShell>
            }
          />

          <Route
            path="/app/inbox"
            element={
              <AppShell>
                <InboxView />
              </AppShell>
            }
          />

          <Route
            path="/app/audit"
            element={
              <AppShell>
                <AuditLogView />
              </AppShell>
            }
          />

          {/* Fallback */}
          <Route path="*" element={<Navigate to="/app/worklist" replace />} />
        </Routes>
      </BrowserRouter>

      <SourceDrawer sourceId={sourceId} onClose={closeSource} />
    </SourceContext.Provider>
  )
}
