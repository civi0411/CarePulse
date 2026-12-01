import { createContext, useContext, useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { VisitController } from "./lib/visit";

const VisitContext = createContext<VisitController | null>(null);

/** The visit controller, re-rendering the caller on every change (useSyncExternalStore on a version counter). */
export function useVisit(): VisitController {
  const ctl = useContext(VisitContext);
  if (!ctl) throw new Error("useVisit outside <VisitProvider>");
  useSyncExternalStore(ctl.subscribe, ctl.getSnapshot);
  return ctl;
}

/** One live visit: loads the VoiceForm configuration and owns the audio element used to replay source segments. */
export function VisitProvider({ children, onError }: { children: ReactNode; onError: (msg: string) => void }) {
  const [ctl] = useState(() => new VisitController());
  const player = useRef<HTMLAudioElement>(null);

  useEffect(() => {
    ctl.player = player.current;
    ctl.load().catch((e: Error) => onError(`Không kết nối được khối thu nhận giọng nói (VoiceForm): ${e.message}`));
    return () => ctl.reset();
  }, [ctl, onError]);

  return (
    <VisitContext.Provider value={ctl}>
      {children}
      <audio
        ref={player}
        preload="auto"
        hidden
        onTimeUpdate={(e) => {
          if (ctl.playing && e.currentTarget.currentTime >= ctl.playing.stopAt) {
            e.currentTarget.pause();
            ctl.playing = null;
          }
        }}
      />
    </VisitContext.Provider>
  );
}
