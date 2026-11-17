import { BookOpen, Book, ClipboardList, Database, FileText, Pill } from 'lucide-react'
import type { ComponentType } from 'react'
import { sourceById } from '../mock/sources'
import type { SourceKind } from '../types'
import { useSource } from './SourceContext'

const icons: Record<SourceKind, ComponentType<{ size?: number; strokeWidth?: number; 'aria-hidden'?: boolean }>> = {
  guideline: BookOpen,
  'drug-data': Pill,
  insurance: FileText,
  'nursing-taxonomy': ClipboardList,
  handbook: Book,
  record: Database,
}

export function EvidenceChip({ id }: { id: string }) {
  const { openSource } = useSource()
  const source = sourceById(id)
  if (!source) return null
  const Icon = icons[source.kind]
  return (
    <button
      type="button"
      onClick={() => openSource(id)}
      className="inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface px-2 py-1 text-[13px] font-medium text-ink hover:border-ink"
      aria-label={`Xem nguồn: ${source.title}`}
    >
      <Icon size={14} strokeWidth={1.75} aria-hidden />
      {source.short}
    </button>
  )
}

export function EvidenceList({ ids }: { ids: string[] }) {
  return (
    <ul className="flex flex-wrap gap-1.5" aria-label="Nguồn căn cứ">
      {ids.map((id) => (
        <li key={id}>
          <EvidenceChip id={id} />
        </li>
      ))}
    </ul>
  )
}
