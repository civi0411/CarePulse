export interface BrowserSpeechCallbacks {
  elapsed: () => number
  isMicActive: () => boolean
  onInterim: (text: string, t: number) => void
  onFinal: (text: string, t: number, confidence: number | null) => void
  onNotice: (msg: string) => void
  onEnded: () => void
}

type SpeechCtor = new () => {
  lang: string
  continuous: boolean
  interimResults: boolean
  onresult: ((ev: unknown) => void) | null
  onerror: ((ev: unknown) => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
  abort: () => void
}

/**
 * Infrastructure Audio Adapter: wraps browser Web Speech API (vi-VN) cleanly
 * so VisitController does not manage browser-specific SpeechRecognition internals.
 */
export class WebSpeechAdapter {
  private rec: InstanceType<SpeechCtor> | null = null

  static isSupported(): boolean {
    const w = window as unknown as { SpeechRecognition?: unknown; webkitSpeechRecognition?: unknown }
    return Boolean(w.SpeechRecognition || w.webkitSpeechRecognition)
  }

  start(cb: BrowserSpeechCallbacks): boolean {
    const w = window as unknown as { SpeechRecognition?: SpeechCtor; webkitSpeechRecognition?: SpeechCtor }
    const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition
    if (!Ctor) {
      cb.onNotice('Trình duyệt chưa hỗ trợ nhận dạng giọng nói.')
      return false
    }
    const rec = new Ctor()
    rec.lang = 'vi-VN'
    rec.continuous = true
    rec.interimResults = true
    rec.onresult = (rawEv: unknown) => {
      if (!cb.isMicActive()) return
      const ev = rawEv as { resultIndex: number; results: ArrayLike<{ isFinal: boolean; [idx: number]: { transcript?: string; confidence?: number } }> }
      for (let i = ev.resultIndex; i < ev.results.length; i += 1) {
        const res = ev.results[i]
        const txt = String(res[0]?.transcript || '').trim()
        if (!txt) continue
        if (res.isFinal) {
          cb.onFinal(txt, cb.elapsed(), res[0]?.confidence ?? null)
        } else {
          cb.onInterim(txt, cb.elapsed())
        }
      }
    }
    rec.onerror = (rawEv: unknown) => {
      const ev = rawEv as { error?: string }
      if (cb.isMicActive() && ev?.error !== 'no-speech' && ev?.error !== 'aborted') {
        cb.onNotice(`Lỗi micro trình duyệt (${ev.error}).`)
      }
    }
    rec.onend = () => {
      if (this.rec === rec) {
        this.rec = null
        if (cb.isMicActive()) cb.onEnded()
      }
    }
    this.rec = rec
    try {
      rec.start()
      return true
    } catch (e) {
      this.rec = null
      cb.onNotice(`Không bật được micro trình duyệt (${(e as Error).message}).`)
      return false
    }
  }

  stop(discard = false): void {
    const rec = this.rec
    if (!rec) return
    this.rec = null
    try {
      if (discard) rec.abort()
      else rec.stop()
    } catch {
      /* noop */
    }
  }

  get active(): boolean {
    return this.rec !== null
  }
}
