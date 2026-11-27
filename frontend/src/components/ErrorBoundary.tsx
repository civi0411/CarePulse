import { Component, type ErrorInfo, type ReactNode } from 'react'
import { AlertTriangle, RotateCcw } from 'lucide-react'
import { Button } from './ui/button'

type Props = { children: ReactNode }
type State = { error: Error | null }

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('UI Render ErrorBoundary:', error, info.componentStack)
  }

  render() {
    if (!this.state.error) return this.props.children
    return (
      <div className="mx-auto my-8 max-w-lg rounded-2xl border border-danger/30 bg-card p-6 text-center shadow-sm">
        <AlertTriangle className="mx-auto size-8 text-danger" aria-hidden />
        <h2 className="mt-3 text-[16px] font-bold text-ink">Giao diện gặp lỗi hiển thị tạm thời</h2>
        <p className="mt-1 text-[13px] text-muted">{this.state.error.message || 'Vui lòng tải lại phân khu này.'}</p>
        <Button className="mt-4" size="sm" onClick={() => this.setState({ error: null })}>
          <RotateCcw className="size-4" /> Thử lại
        </Button>
      </div>
    )
  }
}

