# PRD – Trợ lý Y lệnh & Kế hoạch Điều dưỡng (CarePulse Clinical AI Co-Pilot)
**Nhóm CP04 · Vinmec AI Exploration Sprint (VinUni × Vinmec) · Vinmec Central Park, Khoa Nội**  
*Tài liệu gốc: 17/11/2026 · Cập nhật chuẩn hóa Kiến trúc Đích v4.1: 20/11/2026*

> [!NOTE]
> **PHỤ LỤC TIẾN HÓA & HIỆN THỰC HÓA KIẾN TRÚC ĐÍCH (v4.1 ADDENDUM)**  
> Tài liệu bên dưới lưu giữ trọn vẹn kết quả đo đạc thực địa và bài toán nghiệp vụ ban đầu (P0) tại Vinmec Central Park. Trong quá trình phát triển, hệ thống đã tiến hóa vượt bậc và hiện thực hóa trọn vẹn toàn bộ các tính năng "chưa chốt" (F1 đến F12) theo **Kiến trúc v4.1 (System of Intelligence Overlay)**:
> - **3 Vai trò Lâm sàng Bình đẳng:** Bác sĩ điều trị, Dược sĩ lâm sàng và Điều dưỡng viên hoạt động trên Giao diện Hợp nhất (`frontend/src/chat` & `ward`).
> - **5 Giai đoạn & 4 Human Gates:** Tiếp nhận $\rightarrow$ Chẩn đoán (`GATE_3`) $\rightarrow$ Kê đơn & Thẩm định (`GATE_4`) $\rightarrow$ Theo dõi & Xuống thang (`GATE_6`) $\rightarrow$ Tổng kết xuất viện (`GATE_5`).
> - **Lưới An toàn Tiền định F5 Hoàn chỉnh:** 100% code thuần tiền định tại `safety_grid.py`: DDI 2 tầng (QĐ 5948 633 cặp + DDInter 320k cặp), Thận 2 tầng (QĐ 2147 46 thuốc), Dị ứng theo chuỗi nhánh R1 (`allergy_taxonomy.yaml`), Tương kỵ IV Y-site (`iv_compatibility.yaml`), Thai kỳ/sữa mẹ PLLR/LactMed, BHYT Thông tư 20/2022.
> - **Thin AI Store & Quản trị Zero-PHI (F10/F11):** Không giữ bản sao EMR dài hạn; chỉ duy trì 4 bảng (`tenant_mappings`, `ai_proposals` TTL 24h + purge, `ai_audit_events` SHA-256 Zero-PHI, `ai_feedback_metrics`).
> - **8 Clinical Agents & Động cơ Lâm sàng:** `ClinicalOrchestrator`, `EncounterBlackboard`, `WISCAEngine` ($P(\text{cover}) = \sum_i p_i s_i$ + Wilson CI), `DailyOrderDiffEngine` (5 hành động QĐ 5631), `CareNoteDrafterAgent` (Mẫu số 09/BV-01) và `DischargeAgent` (Mẫu số 01/BV-BYT).
> - **Chi tiết kiến trúc hiện hành:** Xem tại [ARCHITECTURE.md](./ARCHITECTURE.md) và [AGENT_RULEBOOK.md](./AGENT_RULEBOOK.md).

---

## 1. Tổng quan
Sản phẩm P0 là trợ lý hỏi đáp cho nhân viên khoa Nội: trả lời câu hỏi chuyên môn bằng truy xuất từ kho tri thức (RAG) và ghi nguồn mở xem được cho từng nhận định.
• Bài toán: dược sĩ và điều dưỡng khoa Nội mất nhiều thời gian tra cứu nhiều nguồn rồi đối chiếu với từng người bệnh (mục 2).
• P0: hỏi đáp, truy xuất thông tin từ RAG và ghi nguồn, cho hai vai: bác sĩ và điều dưỡng. Vai bác sĩ có hai công việc riêng: viết y lệnh và kiểm định thuốc.
• Định hướng sau P0 (chưa chốt): AI soạn y lệnh nháp, ba vai duyệt cùng lúc, rồi đề xuất đầu mục kế hoạch điều dưỡng theo NANDA-I, NOC, NIC (mục 5).
• Giai đoạn hiện tại: demo giao diện bằng dữ liệu hư cấu và bản thử kho tri thức riêng; chưa có RAG thật nối vào chatbox.
Bốn nguyên tắc không thay đổi:
1.  Mọi dòng AI tạo ra gắn nguồn mở xem được. Không có nguồn thì hệ thống trả lời "không tìm thấy nguồn", không tự suy ra.
2.  Người làm chuyên môn (bác sĩ, dược sĩ, điều dưỡng) quyết định cuối cùng; AI chỉ đề xuất.
3.  Chatbot không lưu thông tin người bệnh, kể cả thông tin có thể suy ngược ra người bệnh (mã người bệnh, mã visit, tuổi).
4.  Công cụ không can thiệp vào dữ liệu lõi của hệ thống bệnh viện.
2. Bối cảnh và vấn đề
Tại khoa Nội, Vinmec Central Park, dược sĩ thẩm định 30–40 y lệnh mỗi sáng và điều dưỡng lập 4–5 hồ sơ chăm sóc mỗi ngày; cả hai đều tốn thời gian ở bước tra cứu nhiều nguồn rồi đối chiếu với từng người bệnh.
Việc
Người làm
Số lượt mỗi ngày
Thời gian mỗi lượt
Nhóm đã đo
Thẩm định y lệnh thuốc
Dược sĩ
30–40 lượt mỗi sáng
5–7 phút; tổng 2–3 giờ mỗi sáng
2 lượt, văn phòng khoa Nội, buổi sáng
Lập hồ sơ, kế hoạch điều dưỡng
Điều dưỡng
4–5 ca
36 phút trung bình (19–54); riêng đánh hồ sơ 30 phút
3 lượt, lễ tân khoa Nội, 16h–17h
Tổng kết bệnh án (chưa đưa vào phiếu xác nhận)
Bác sĩ
1–2 ca
10–20 phút
1 lượt, lễ tân khoa Nội, 11h–12h
Nguyên nhân gốc, theo từng bên:
• Dược sĩ/Bác sĩ: mỗi y lệnh phải kiểm tra trên nhiều nguồn tách rời (thông tư BHYT, khuyến cáo IDSA, eviQ, UpToDate, phần mềm OH). Khuyến cáo dài, viết theo từng bệnh nên phải tự đọc và rút ý. Công cụ AI đang dùng (Gemini Notebook) chỉ trả lời trên tài liệu dược sĩ tự nạp và tự cập nhật.
• Điều dưỡng: phải tự soạn nội dung nhiều phiếu từ y lệnh và tình trạng người bệnh, vừa viết vừa tham khảo tài liệu. Cách viết phần thực hiện y lệnh chưa thống nhất và có chỗ khác sách hướng dẫn. Quy định bảo mật không cho dùng chatbot bên ngoài.
Hai vấn đề được gộp thành một bài toán vì chung đầu vào (y lệnh và tình trạng người bệnh), chung chỗ tốn thời gian (tra cứu) và chung nguyên tắc (người làm chuyên môn quyết định cuối).
Ghi chú số liệu: Phiếu xin xác nhận ngày 13/11 còn một chỗ ghi dược sĩ mất "30–60 phút" mỗi y lệnh, mâu thuẫn với số đo 5–7 phút; PRD dùng số đo 5–7 phút.
3. Người dùng và vai trò
Hai vai (bác sĩ, điều dưỡng) cùng làm việc trên một bản nháp y lệnh; không có vai dược sĩ. Vai bác sĩ có hai công việc tách riêng: viết y lệnh và kiểm định thuốc. Mỗi vai chỉ sửa phần của mình.
Vai / công việc
Giai đoạn 1: chốt y lệnh
Giai đoạn 2: kế hoạch điều dưỡng
Muốn biết
Bác sĩ: viết y lệnh
Sửa dòng y lệnh và xác nhận
Chỉ xem kế hoạch, có thể góp ý; nhận đề nghị chỉ định y khoa từ điều dưỡng
AI dựa vào đâu để đề xuất, nguồn ở đâu
Bác sĩ: kiểm định thuốc
Kiểm tra dòng thuốc (liều, tương tác, chức năng thận, bảo hiểm), góp ý và xác nhận
Không tham gia
AI đã soát những gì
Điều dưỡng
Góp ý về khả năng thực hiện (đường truyền, giờ dùng, theo dõi) và xác nhận
Chọn đầu mục, viết thêm, gửi đề nghị cho bác sĩ
Y lệnh này làm được không, kế hoạch gồm gì
AI
Soạn nháp, gắn nguồn, cảnh báo
Đề xuất danh sách đầu mục

Người xác nhận bài toán phía khoa: Điều dưỡng trưởng khoa Nội (vấn đề kế hoạch điều dưỡng) và Dược sĩ phụ trách thẩm định y lệnh (vấn đề thẩm định y lệnh thuốc).
Vai dùng P0 (đã chốt): bác sĩ và điều dưỡng; không có vai dược sĩ. Vai bác sĩ gồm hai công việc tách riêng: viết y lệnh và kiểm định thuốc. Luồng duyệt y lệnh chỉ là định hướng sau P0 (mục 5).
Câu hỏi dự kiến mỗi vai gửi cho trợ lý trong P0 (ví dụ, chưa được khoa xác nhận):
Vai / công việc
Loại câu hỏi
Ví dụ
Bác sĩ: viết y lệnh
Căn cứ khuyến cáo, lý do chọn thuốc và kháng sinh, nguồn
Vì sao chọn ceftriaxone và azithromycin cho viêm phổi cộng đồng nội trú?
Bác sĩ: kiểm định thuốc
Tương tác thuốc, chỉnh liều theo chức năng thận, bảo hiểm
Azithromycin tương tác với warfarin thế nào; eGFR 48 có cần chỉnh liều không?
Điều dưỡng
Theo dõi sau dùng thuốc, can thiệp, cách viết kế hoạch
Kế hoạch điều dưỡng cho viêm phổi nên gồm gì; NANDA, NIC, NOC khác nhau thế nào?
4. Phạm vi
P0 chỉ gồm hỏi đáp, truy xuất thông tin từ RAG và ghi nguồn cho hai vai bác sĩ (viết y lệnh, kiểm định thuốc) và điều dưỡng; các tính năng khác chưa chốt.
Trong phạm vi (P0)
• Chatbox hỏi đáp, theo từng visit hoặc kiến thức chung.
• Truy xuất từ kho tri thức (RAG) trên nguồn công khai, mỗi đoạn kèm link và metadata.
• Ghi nguồn cho mọi câu trả lời; không có nguồn thì trả "không tìm thấy nguồn".
• Vai sử dụng: bác sĩ (viết y lệnh, kiểm định thuốc) và điều dưỡng.
Chưa chốt (có trong demo hoặc định hướng)
• AI soạn y lệnh nháp và duyệt ba vai (xác nhận từng dòng, đặt lại xác nhận khi bác sĩ sửa).
• Đề xuất đầu mục kế hoạch điều dưỡng theo NANDA-I, NOC, NIC.
• Hồ sơ bệnh án quản lý theo visit.
• Soát an toàn thuốc bằng luật cố định.
Ngoài phạm vi (giai đoạn này)
• Kết nối OH, EMR hay ghi vào hệ thống bệnh viện.
• Dữ liệu thật của người bệnh; mọi ca trong demo là hư cấu.
• Phiếu chăm sóc và đánh giá sau thực hiện (hiện dừng ở bước lập kế hoạch).
• Hỗ trợ bác sĩ tổng kết bệnh án (vấn đề 3, chưa được xác nhận).
• Tự chẩn đoán, tự đề xuất phác đồ không có nguồn, thay quyết định chuyên môn.
• Backend đa người dùng, phân quyền thật, nhật ký kiểm toán (làm sau bằng Java Spring Boot).
5. Định hướng sau P0: luồng y lệnh đến kế hoạch điều dưỡng (chưa chốt)
Hai giai đoạn nối tiếp; giai đoạn 2 chỉ bắt đầu khi giai đoạn 1 xong.
Lưu ý: luồng dưới đây là định hướng đầy đủ. Phạm vi P0 chỉ gồm hỏi đáp, RAG và ghi nguồn; các bước còn lại chưa chốt.
Giai đoạn 1. Chốt y lệnh
1.  Đầu vào: hồ sơ visit, phiếu xét nghiệm, chẩn đoán lâm sàng, kho tri thức.
2.  AI soạn y lệnh nháp. Mỗi dòng có lý do, dữ liệu AI đã đọc, cảnh báo (nếu có), nguồn và ghi chú "AI soát về thực hiện" cho điều dưỡng.
3.  Bác sĩ, dược sĩ, điều dưỡng duyệt cùng lúc, sửa hoặc góp ý, rồi xác nhận từng dòng.
4.  Y lệnh chính thức khi mọi dòng có đủ ba xác nhận.
Giai đoạn 2. Lập kế hoạch điều dưỡng
1.  AI đề xuất danh sách đầu mục từ y lệnh chính thức theo NANDA-I (chẩn đoán), NOC (kết quả mong đợi), NIC (can thiệp) và Sổ tay Hướng dẫn Can thiệp Chăm sóc Điều dưỡng tập 1 và 2.
2.  Điều dưỡng tích chọn đầu mục đưa vào kế hoạch hoặc viết thêm.
3.  Thực hiện, ghi phiếu chăm sóc, đánh giá (ngoài phạm vi giai đoạn này).
Quy tắc đã chốt
• Chỉ bác sĩ sửa dòng y lệnh; dược sĩ và điều dưỡng chỉ góp ý.
• Khi bác sĩ sửa một dòng, xác nhận của dược sĩ và điều dưỡng trên dòng đó bị đặt lại; xác nhận của bác sĩ giữ nguyên (tự xác nhận khi lưu sửa). Dòng gắn nhãn "Bác sĩ đã sửa" và ghi lại lý do.
• Dược sĩ và điều dưỡng gửi góp ý thì đồng thời xác nhận dòng đó. Mỗi lần gửi tạo một phiên bản góp ý mới, lưu lịch sử, điều chỉnh không giới hạn số lần.
• Đầu mục cần chỉ định y khoa (thuốc, truyền dịch, chế độ ăn, xét nghiệm) không nằm trong kế hoạch điều dưỡng; chuyển thành đề nghị gửi bác sĩ theo luồng y lệnh.
• Nếu sau khi chốt có dòng bị sửa, y lệnh không còn đủ ba xác nhận và giai đoạn 2 khóa lại.
• Kế hoạch điều dưỡng do điều dưỡng tự lập; AI chỉ đề xuất danh sách.
Giả định tạm, chưa được khoa Nội xác nhận: bác sĩ chỉ xem kế hoạch điều dưỡng và có thể góp ý, không sửa; kế hoạch không cần điều dưỡng trưởng hay bác sĩ xác nhận; khi dược sĩ hoặc điều dưỡng sửa góp ý, xác nhận của vai khác không bị đặt lại.
6. Yêu cầu chức năng
P0 chỉ gồm F1, F8, F9 (hỏi đáp, RAG, ghi nguồn); các chức năng còn lại chưa chốt. Vai dùng P0: bác sĩ (viết y lệnh, kiểm định thuốc) và điều dưỡng.
Mã
Chức năng
Mô tả
Ưu tiên
Hiện trạng
F1
Chatbox hỏi đáp có nguồn
Hỏi theo visit hoặc kiến thức chung; mỗi câu trả lời có chip nguồn và nút nhảy tới phần liên quan
P0
Demo, kịch bản mẫu
F8
Kho tri thức có trích nguồn (RAG)
Truy xuất lai (dense và sparse) + xếp hạng lại; trả lời đánh số nguồn; nguồn không tồn tại hoặc không có trích dẫn thì bỏ câu trả lời
P0
Thử riêng (rag_test), dữ liệu giả
F9
Ngăn xem nguồn minh chứng
Tên ngắn, tên đầy đủ, phần liên quan, tóm tắt, link
P0
Demo, 13 nguồn mẫu
F2
Hồ sơ bệnh án theo visit
Một người bệnh có một PID, nhiều visit; tìm theo mã visit, PID, tên, chẩn đoán
Chưa chốt
Demo, dữ liệu mẫu
F3
AI soạn y lệnh nháp
Mỗi dòng có lý do, dữ liệu đã đọc, cảnh báo, nguồn, ghi chú thực hiện
Chưa chốt
Demo, nội dung mẫu; AI thật chưa nối
F4
Duyệt y lệnh ba vai
Xác nhận từng dòng; bác sĩ sửa; dược sĩ, điều dưỡng góp ý; đặt lại xác nhận; lịch sử phiên bản góp ý
Chưa chốt
Demo
F5
Soát an toàn thuốc bằng luật cố định
Dị ứng, tương tác thuốc, chỉnh liều theo eGFR, điều kiện BHYT; không dùng LLM để quyết định
Chưa chốt
Chưa làm
F6
Đề xuất đầu mục kế hoạch điều dưỡng
Theo NANDA-I, NOC, NIC từ y lệnh chính thức; đầu mục cần chỉ định y khoa chuyển thành đề nghị gửi bác sĩ
Chưa chốt
Demo
F7
Điều dưỡng chọn và viết thêm đầu mục
Tích chọn đưa vào kế hoạch; đầu mục tự viết có từ khóa y khoa bị chuyển thành đề nghị
Chưa chốt
Demo
F10
Nhật ký hoạt động
Ghi cả hành động xác nhận; lưu trạng thái qua lần tải lại
Chưa chốt
Chưa làm
F11
Phân quyền theo vai, nhật ký kiểm toán
Backend Spring Boot
Chưa chốt
Chưa làm
F12
Phiếu chăm sóc và đánh giá
Hỗ trợ sau bước lập kế hoạch
Chưa chốt
Chưa làm
Tiêu chí nghiệm thu P0
• Người dùng chọn visit hoặc kiến thức chung, gõ câu hỏi tiếng Việt và nhận câu trả lời ngắn, mỗi nhận định có số nguồn [n].
• Nguồn mở được, đúng trang và mục; hiển thị tên tài liệu, mục, ngày lấy, link, giấy phép.
• Nếu trích dẫn trỏ tới nguồn không tồn tại hoặc câu trả lời không có trích dẫn, hệ thống bỏ câu trả lời và báo "không tìm thấy nguồn".
• Không có kết quả truy xuất đủ gần thì không gọi mô hình.
• Truy xuất nhận ra tên biệt dược, tiếng Việt và quy về đúng hoạt chất; chỉ dùng đoạn đang còn hiệu lực.
• Không lưu hội thoại; câu hỏi được che định danh trước khi gọi mô hình.
7. Yêu cầu phi chức năng
Bảo mật và truy vết nguồn quan trọng hơn tốc độ phát triển tính năng.
• Bảo mật: chatbot không lưu thông tin người bệnh hay thông tin có thể suy ngược ra người bệnh (mã người bệnh, mã visit, tuổi). Không lưu hội thoại. Che định danh (mã visit, PID, số dài, "N tuổi") trước mọi lần gọi mô hình ngôn ngữ. Log chỉ ghi thông tin kỹ thuật, không ghi nội dung.
• Dữ liệu thử nghiệm: chỉ dùng dữ liệu hư cấu hoặc đã bỏ định danh cho đến khi Vinmec đồng ý bằng văn bản; kho Qdrant chỉ chứa tri thức mở, không chứa dữ liệu người bệnh.
• Truy vết nguồn: mỗi nhận định có số nguồn; nguồn mở được, có link, mục và ngày lấy. Không có kết quả truy xuất thì không gọi mô hình và trả "không tìm thấy nguồn".
• An toàn thuốc: kiểm tra dị ứng, tương tác, chỉnh liều theo eGFR bằng luật cố định; mô hình ngôn ngữ chỉ diễn đạt, không phải nguồn quyết định duy nhất. Nội dung lâm sàng mẫu cần dược sĩ lâm sàng rà trước khi trình bày.
• Bản quyền: không trích nguyên văn UpToDate, eviQ, OH hay điều khoản pháp lý vào giao diện; chỉ hiển thị tên tài liệu, phần liên quan và tóm tắt ngắn do nhóm viết.
• Giao diện: tiếng Việt, thuật ngữ chuyên môn chuẩn; màu chỉ mang nghĩa trạng thái và luôn kèm chữ, biểu tượng; mọi chỉ số có đơn vị và khoảng tham chiếu; nhãn "Dữ liệu minh họa" luôn hiện ở đầu màn hình.
8. Kho tri thức và nguồn dữ liệu
Kho tri thức chỉ nạp nguồn mở hoặc có giấy phép rõ; nguồn bị hạn chế bản quyền chỉ hiện tên để dược sĩ tự đối chiếu.
Nguồn
Dùng cho
Cách dùng
Giấy phép, ghi chú
openFDA, DailyMed
Nhãn thuốc: liều, chống chỉ định, cảnh báo, tương tác
Nạp vào Qdrant
openFDA là CC0; nhãn Mỹ khác thực hành Việt Nam; mẫu link DailyMed chưa kiểm
DDInter 2.0
Tương tác thuốc
Bảng tra, không nằm trong vector
CC BY-NC-SA, chỉ phi thương mại
LiverTox, LactMed
Gan do thuốc; thuốc và cho con bú
Nạp vào Qdrant
LiverTox không bản quyền; LactMed cần xem giấy phép trên trang
IDSA/ATS 2019
Viêm phổi mắc phải cộng đồng
Nạp vào Qdrant
Nguồn mở
QĐ 4815/QĐ-BYT, QĐ 5631/QĐ-BYT (2020)
Hướng dẫn viêm phổi; quản lý sử dụng kháng sinh
Nạp vào Qdrant
Văn bản công khai
TT 20/2022, TT 37/2024/TT-BYT; TT 28/2024/TT-BYT
Danh mục thuốc BHYT; thuốc thiết yếu
Bảng tra BHYT
Cần xác nhận bản đang áp dụng (TT 37/2024 có thay TT 20/2022 hay không chưa chốt)
NANDA-I, NIC, NOC, Sổ tay can thiệp 1 và 2
Kế hoạch điều dưỡng
Tóm tắt do nhóm viết
Cần kiểm tra bản quyền
UpToDate, eviQ, OH
Khuyến cáo, liều, dữ liệu thuốc nội viện
Chỉ hiện tên ("kiểm tra thêm tại"), không nạp nội dung
Quyền dùng chưa được xác nhận
Nguồn theo từng vai (dự kiến, chưa được khoa xác nhận; một nguồn có thể phục vụ nhiều vai):
Vai / công việc
Nguồn nạp vào kho
Chỉ hiện tên, người dùng tự đối chiếu
Dùng để trả lời
Bác sĩ: viết y lệnh
IDSA/ATS 2019; QĐ 4815, QĐ 5631 (2020); openFDA, DailyMed
UpToDate, eviQ
Căn cứ khuyến cáo, lý do chọn thuốc và kháng sinh, liều, chống chỉ định
Bác sĩ: kiểm định thuốc
openFDA, DailyMed; DDInter 2.0 (bảng tra); LiverTox, LactMed; TT 20/2022, TT 37/2024, TT 28/2024 (bảng tra BHYT); QĐ 5631
UpToDate, eviQ, OH
Tương tác thuốc, chỉnh liều theo chức năng thận, gan, cho con bú, điều kiện BHYT
Điều dưỡng
NANDA-I, NIC, NOC, Sổ tay can thiệp 1 và 2 (tóm tắt do nhóm viết); openFDA, DailyMed (phần theo dõi, tác dụng không mong muốn); IDSA/ATS 2019, QĐ 4815 (phần theo dõi, chăm sóc)
OH
Chẩn đoán, kết quả mong đợi, can thiệp điều dưỡng; theo dõi sau dùng thuốc
NANDA-I, NIC, NOC và Sổ tay còn chờ kiểm tra bản quyền; UpToDate, eviQ, OH chưa được xác nhận quyền dùng nên chỉ hiện tên.
Thiết kế nạp dữ liệu:
• Dữ liệu chia ba tầng: gốc (Bronze), đã phân tích (Silver), đoạn đã nạp (Gold). Tài liệu bị gỡ thì xóa đoạn và vector tương ứng.
• Chia đoạn theo mục và tiểu mục, 200–500 token, chồng lấn 10–20%. Khóa đoạn = băm(nội dung + bản chia đoạn + bản mô hình embedding); đổi mô hình thì embed lại toàn bộ.
• Văn bản đem embed có dạng "thuốc | mục | nội dung"; link và metadata nằm trong payload (nguồn, tên tài liệu, mục, loại mục, thuốc, bệnh, ngôn ngữ, url, ngày lấy, giấy phép, trạng thái, bản mô hình).
• Danh mục thuốc bệnh viện đang giả lập từ danh mục Bộ Y tế (giả định bệnh viện có đủ thuốc), không phải danh mục thật của Vinmec.

