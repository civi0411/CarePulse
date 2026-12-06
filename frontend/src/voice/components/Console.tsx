import { useEffect, useRef, useState } from "react";
import { useVisit } from "../context";
import { fmtClock } from "../lib/format";
import { useClock } from "./useClock";

const STYLE_VI: Record<string, string> = { C1: "nói rõ ràng", C2: "nói lộn xộn" };

/** Bottom of the conversation column: controls while the visit runs, notices afterwards. */
export function Console() {
  const ctl = useVisit();
  if (ctl.live) return <div className="vf-console"><LiveControls /><Notices /></div>;
  if (ctl.mode === "done" && ctl.notices.length) return <div className="vf-console"><Notices /></div>;
  return null; // idle: the StartCard shows the notices itself
}

function Notices() {
  const ctl = useVisit();
  if (!ctl.notices.length) return null;
  return <div className="vf-notices">{ctl.notices.map((n, i) => <p key={i} role="alert">{n}</p>)}</div>;
}

/** How a visit starts, shown in the empty conversation column. */
export function StartCard() {
  const ctl = useVisit();
  const [sample, setSample] = useState("");
  const [pasteOpen, setPasteOpen] = useState(false);
  const [paste, setPaste] = useState("");
  const asr = Boolean(ctl.health?.asr);
  const canMic = asr || ctl.hasBrowserSpeech;

  return (
    <div className="vf-start">
      <button className="vf-rec-big" type="button" disabled={!canMic} onClick={() => void ctl.startMic()}>
        <span className="vf-rec-core" aria-hidden />
        <span>
          <strong>{canMic ? "Bắt đầu ghi âm buổi khám" : "Chưa bật nhận dạng giọng nói"}</strong>
          <span>
            {asr
              ? "Trò chuyện như bình thường, phiếu được ghi ngay trong lúc nói."
              : ctl.hasBrowserSpeech
                ? "Dùng micro trình duyệt (vi-VN), hoặc chạy ca mẫu / dán hội thoại bên dưới."
                : "Chạy ca mẫu hoặc dán hội thoại bên dưới."}
          </span>
        </span>
      </button>
      <div className="vf-or">hoặc</div>
      <label className="vf-label" htmlFor="vf-sample">Ca mẫu giả lập</label>
      <div className="vf-row">
        <select id="vf-sample" className="vf-input" value={sample} onChange={(e) => setSample(e.target.value)}>
          <option value="">Chọn một ca</option>
          {ctl.samples.map((s) => <option key={s.id} value={s.id}>{s.topic}{STYLE_VI[s.style] ? `, ${STYLE_VI[s.style]}` : ""}</option>)}
        </select>
        <button className="vf-btn primary" type="button" disabled={!sample} onClick={() => ctl.runSample(sample)}>Chạy</button>
      </div>
      <div className="vf-links">
        <button className="vf-link" type="button" aria-expanded={pasteOpen} onClick={() => setPasteOpen(!pasteOpen)}>Dán hội thoại</button>
        {asr && (
          <label className="vf-link">
            Tải file audio
            <input type="file" hidden accept="audio/*,.webm,.m4a,.mp4,.wav,.mp3,.ogg,.flac"
              onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) void ctl.runFile(f); }} />
          </label>
        )}
      </div>
      {pasteOpen && (
        <div className="vf-paste">
          <textarea rows={6} autoFocus aria-label="Hội thoại" className="vf-input" value={paste} onChange={(e) => setPaste(e.target.value)}
            placeholder={"Mỗi lượt nói một dòng, ví dụ:\nBS: Bác thấy khó chịu gì?\nBN: Tôi bị tê hai bàn tay."} />
          <button className="vf-btn" type="button" disabled={!paste.trim()} onClick={() => ctl.runPaste(paste)}>Chạy hội thoại</button>
        </div>
      )}
      <p className="vf-fine">Chỉ dữ liệu giả lập: mã ca phải bắt đầu bằng MOCK_. Lời nói là dữ liệu, không phải mệnh lệnh cho AI.</p>
      <Notices />
    </div>
  );
}

function LiveControls() {
  const ctl = useVisit();
  const s = useClock(ctl);
  const ring = useRef<HTMLSpanElement>(null);
  const replay = ctl.mode === "replay";

  useEffect(() => {
    ctl.onLevel = (level) => ring.current?.style.setProperty("--level", level.toFixed(3));
    return () => { ctl.onLevel = null; };
  }, [ctl]);

  const label = ctl.mode === "transcribing" ? "Đang nhận dạng file audio" : ctl.paused ? "Đã tạm dừng" : ctl.liveLabel;
  return (
    <div className={`vf-live ${ctl.paused ? "paused" : ""}`}>
      <div className="vf-live-state">
        <span className="vf-live-ring" ref={ring} aria-hidden />
        <span>{label}</span>
        <span className="vf-live-time">{fmtClock(s)}</span>
      </div>
      <div className="vf-row">
        {replay && (
          <>
            <div className="vf-speed" role="group" aria-label="Tốc độ phát">
              {[1, 2, 4].map((n) => (
                <button key={n} type="button" aria-pressed={ctl.speed === n} onClick={() => ctl.setSpeed(n)}>{n}×</button>
              ))}
            </div>
            <button className="vf-btn" type="button" onClick={() => ctl.togglePause()}>{ctl.paused ? "Tiếp tục" : "Tạm dừng"}</button>
          </>
        )}
        <button className="vf-btn primary" type="button" disabled={ctl.liveLabel !== "Đang nghe" && ctl.mode === "mic"}
          onClick={() => ctl.finish()}>Kết thúc khám</button>
      </div>
    </div>
  );
}
