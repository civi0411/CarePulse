import { useCallback, useState } from 'react'
import { Header } from './components/Header'
import { SourceContext } from './components/SourceContext'
import { SourceDrawer } from './components/SourceDrawer'
import { DemoPage } from './demo/DemoPage'
import { DemoCta } from './landing/DemoCta'
import { FlowScene } from './landing/FlowScene'
import { Handoff } from './landing/Handoff'
import { Hero } from './landing/Hero'
import { RoleScenes } from './landing/RoleScenes'

export default function App() {
  const [inDemo, setInDemo] = useState(true)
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
      <div className="min-h-screen bg-ground text-ink antialiased">
        {inDemo ? (
          <DemoPage onExit={() => setInDemo(false)} />
        ) : (
          <>
            <Header
              onDemo={() => setInDemo(true)}
              motion={motion}
              onToggleMotion={toggleMotion}
              inDemo={inDemo}
            />
            <main>
              <Hero />
              <FlowScene />
              <RoleScenes />
              <Handoff />
              <DemoCta onDemo={() => setInDemo(true)} />
            </main>
          </>
        )}

        <SourceDrawer sourceId={sourceId} onClose={closeSource} />
      </div>
    </SourceContext.Provider>
  )
}
