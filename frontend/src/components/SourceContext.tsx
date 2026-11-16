import { createContext, useContext } from 'react'

interface SourceCtx {
  openSource: (id: string) => void
}

export const SourceContext = createContext<SourceCtx>({ openSource: () => {} })

export const useSource = () => useContext(SourceContext)
