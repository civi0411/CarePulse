// Lớp ẩn định danh 1 (trình duyệt). Lớp 2 chạy ở backend (core/governance/pii_redactor.py · scrub()).
// Hai lớp cùng luật: họ tên sau "bệnh nhân/ông/bà…", mã người bệnh, SĐT, CCCD, ngày sinh. Bản gốc không rời trình duyệt.
export const PLACEHOLDER = '[ĐÃ ẨN]'
const MARK = '\u0000'

const RULES: [RegExp, string, boolean][] = [
  // Danh xưng hay nhãn ô ("Bệnh nhân: …", "Họ và tên - …") rồi tên: chấp nhận dấu ":" hoặc "-" ở giữa
  [/(?:[Bb]ệnh nhân|[Nn]gười bệnh|BN|NB|[Ôô]ng|[Bb]à|[Aa]nh|[Cc]hị|[Cc]háu|[Cc]ụ|[Hh]ọ(?: và)? [Tt]ên|HỌ(?: VÀ)? TÊN)(?:\s*[:\-–]\s*|\s+)(\p{Lu}\p{Ll}+(?:\s+\p{Lu}\p{Ll}*){1,3})/gu, 'họ tên', true],
  [/(?:mã\s*(?:bn|nb|bệnh nhân|người bệnh|hồ sơ)|\bpid\b|số hồ sơ|số bệnh án)\s*[:#]?\s*[A-Za-z0-9-]+/giu, 'mã người bệnh', false],
  [/(?:sđt|điện thoại|đt)?\s*:?\s*\b0\d{9,10}\b/giu, 'số điện thoại', false],
  [/\b\d{12}\b/g, 'số CCCD', false],
  [/(?:sinh ngày|ngày sinh|dob|ns)\s*:?\s*\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}/giu, 'ngày sinh', false],
]

export function scrubPHI(text: string): { text: string; found: string[] } {
  const found: string[] = []
  let t = text
  for (const [re, label, groupOnly] of RULES) {
    t = t.replace(re, (m: string, g1: string) => {
      found.push(label)
      return groupOnly ? m.replace(g1, MARK) : ' ' + MARK
    })
  }
  // Gộp dấu cách thừa nhưng giữ xuống dòng: trợ lý dược sĩ tách y lệnh và câu hỏi theo dòng
  return { text: t.replaceAll(MARK, PLACEHOLDER).replace(/[^\S\n]{2,}/g, ' ').trim(), found: [...new Set(found)] }
}
