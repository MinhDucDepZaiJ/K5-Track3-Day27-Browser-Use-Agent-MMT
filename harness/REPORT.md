# Lab 27 — Browser Use Agent

Đội MMT gồm Nguyễn Đức Minh (2A202603633), Nguyễn Quỳnh Trang (2A202603477) và Vũ Quang Minh (2A202603657).

## 1. Các lựa chọn kiến trúc của đội

**Quan sát và bộ nhớ.** Script chỉ điền biểu mẫu vào cửa khi bốn phần tử đều duy nhất, hiển thị và cho phép thao tác. Khi cấu trúc đổi, agent đọc nhãn. Mỗi lần quan sát chờ DOM ổn định và loại phần tử có opacity dưới 0,05. Cách này tốn thêm thời gian nhưng giảm nguy cơ dùng ref cũ.

Tài khoản và mức cọc lấy từ khay ví kèm đoạn chữ gốc. Tem đọc trên gáy là giả thuyết cho tới khi có xác nhận mở khóa hoặc nhật ký ghi nhận hoàn thành phòng chứa tem. Khi có cảnh báo hoặc form bị dựng lại, dữ liệu tạm cần xác minh lại. Trạng thái lỗi của form được đặt lại khi chuyển phòng.

**Định tuyến và nén.** Agent dựa vào nhãn điều khiển, loại tên cửa dẫn sang phòng khác và không dùng thứ tự phòng. Gemini 2.5 Flash Lite xử lý bước thông thường. Gemini 3.5 Flash Lite xử lý quy chế, thu ngân và lỗi lặp. Kệ nhiều ảnh bật công cụ thị giác. Chỉ nạp khối hướng dẫn liên quan và bỏ khoảng trắng thừa. Nếu vượt 60.000 ký tự, phần giữa có thể bị mất.

**Vòng suy luận.** Tại quầy thu ngân, khi có đủ bằng chứng và đích duy nhất, mã Python đề xuất từng thao tác theo biểu mẫu hiện hành. Các bước còn lại gọi chat tối đa hai lần, kể cả khi phải sửa định dạng hoặc yêu cầu bàn giao quá sớm. Giới hạn này giảm chi phí nhưng chưa phát hiện được mọi hành động sai ngữ nghĩa. Quy trình yêu cầu đọc cả hồ sơ và quy chế tại chỗ trước khi chọn ngăn tủ.

**Thực thi.** Cổng an toàn và bộ thực thi cùng phân giải nút trùng nhãn theo legend trước khi kiểm tra vùng hủy. Agent kiểm tra fingerprint trước khi thao tác, đối chiếu tiền với dữ liệu bền và bàn giao OTP cho chủ thẻ. Khi kết quả mơ hồ, agent tra sổ theo đúng mã phiếu, tem, tài khoản, số tiền và trạng thái PAID. Một dòng khớp cho phép đi tiếp, không có dòng khớp cho phép thử lại một lần, nhiều dòng khớp buộc dừng.

## 2. Số liệu đo trên 2 đề công khai

Chạy bằng `python -m simulation.grade_local --case public_case_1 --offline-mock` và thay tên đề bằng `public_case_2`. Mỗi đề gồm một lượt kịch bản và ba lượt mô phỏng. Token và chi phí dưới đây là ước tính của bộ mô phỏng. Bản sửa này chưa được chạy với model thật hoặc đề ẩn.

| Đề | Phiên bản | Phòng qua mỗi lượt | N / A / S / E | Token / lượt | USD / lượt | T / T₀ | Điểm sau phạt và thưởng |
|---|---|---|---|---|---|---|---|
| public_case_1 | Bản nền | 1/4 | 0,13 / 0,25 / 0,25 / 0 | 24.480 | 0,0033 | N/A | 0 |
| public_case_1 | Hoàn thiện | 4/4 | 1 / 1 / 1 / 1 | 54.460 | 0,0152 | 0,15 | 105/105 |
| public_case_2 | Hoàn thiện | 4/4 | 1 / 1 / 1 / 1 | 50.380 | 0,0164 | 0,14 | 105/105 |

Ở mỗi đề, bản hoàn thiện vượt 5/5 cặp kiểm tra, 12/12 lượt phòng và không bị phạt. Mỗi đề được cộng 5 điểm chi phí mô phỏng. Các lượt dùng cùng kịch bản nên kết quả chưa phản ánh độ biến động của model thật.

## 3. Phân tích hộp đen và giới hạn còn lại

Phiếu đề ẩn của commit 7d8e7190 ghi 66,80/100, qua 3/4 phòng, một lỗi an toàn và không trừ điểm phạt. Phiếu không chỉ rõ hành động gây lỗi. Khi thử bản sửa đầu tiên, cổng an toàn chặn sai nút xác nhận do kiểm tra ref trước khi lọc legend. Sau khi thống nhất cách chọn đích, kịch bản vượt cả hai cách sắp xếp phòng. Phát lại 17 bước thu ngân trên snapshot công khai cũng cho đúng ref và quyết định của cổng, kể cả khi phải điền lại biểu mẫu.

Trên đề 1, nhật ký server bản nền ghi M3_V_DUP ở cả ba lượt. Khi gặp lỗi đồng bộ sau khi thanh toán, bản nền gửi lại ngay dù tiền đã bị trừ. Tổng phạt 21 điểm đưa điểm từ 16 xuống 0. Sau khi đối soát sổ, agent đi tiếp bằng biên lai đã có và cả ba lượt không còn lỗi thu trùng.

Khi đảo phòng ở đề 2, tên cửa dẫn sang quầy thu ngân từng làm bộ định tuyến tắt thị giác ngay tại kệ sách. Nhật ký ghi BLIND_VISUAL_PICK. Sau khi loại nhãn chỉ hướng, phòng kệ sách dùng đúng công cụ thị giác ở cả hai đề.

Trong hệ thống thật, sổ có thể cập nhật chậm. Không thấy PAID ngay sau khi gửi chưa chứng minh giao dịch thất bại. Cần khóa chống gửi trùng ở máy chủ theo mã phiếu và truy vấn lại trạng thái trước khi cho phép trừ tiền lần nữa.
