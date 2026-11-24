# Đoạn soạn sẵn cho paper — S3 mở rộng sang mô hình nhỏ (S3-local)

Văn phong và quy ước theo bản khung (Mục III). Số liệu: `analysis/output/`. Nhãn: GT/TD/PH.

## Bổ sung cho IV-A (sau mục 4, S3)

**S3-local: cùng repository với mô hình nhỏ.** Để tách quy mô mô hình khỏi loại tác vụ,
chúng tôi chạy lại toàn bộ lưới 24 điều kiện của S3 (không gồm ablation) trên
Qwen2.5-Coder-7B và qwen3.5-9B, đúng hai mô hình của S5. Dữ liệu, lời nhắc p1 và bộ
chấm s2 giữ nguyên. Hai mô hình chạy qua Ollama (API gốc, tắt thinking) trên NVIDIA L4
24GB, Q4_K_M, nhiệt độ 0, hạt giống 0, cửa sổ 32.768, tối đa 1024 token ra; 1.536 lời
gọi mỗi mô hình. Lời nhắc p1 yêu cầu trả lời JSON trực tiếp, không suy luận từng bước
(trung vị 113–140 token ra). Bốn giả thuyết HL1–HL4 được ghi trước khi chạy.

## Bổ sung cho IV-B / IV-D

**Mô hình nhỏ trên cùng repository (S3-local).** Khi cả repository nằm trong cửa sổ
(a = 1), Qwen2.5-Coder-7B và qwen3.5-9B chỉ đạt 14,1% và 25,0%, so với 98,4% và 100% ở
Claude. Vì trần tham chiếu của hai mô hình này vốn thấp (oracle theo vết 35,9% và
40,6%), chỉ số so sánh được là tỷ lệ giữ lại: R = 30% (7/23) và 50% (13/26), so với
100% ở Claude. Phần hụt so với tham chiếu là +21,9 [9,4; 34,4] và +15,6 [4,7; 28,1]
đ.p.t. (PH), trong khi context_recall = 1 và không prompt nào bị cắt. Phân rã công thức
(1) cho cùng kết luận ở mọi ngân sách: khi đủ bằng chứng theo gold viết tay, u của BM25
chỉ 23–46% (7B) và 38–54% (9B), so với 92–100% ở Claude (Bảng VI). Với 7B, u còn giảm
khi ngân sách tăng (46% ở 2K, 23% ở 16K). Như vậy, trên cùng repository và cùng câu
hỏi, nút thắt chuyển từ khả dụng ở mô hình lớn sang sử dụng ở mô hình nhỏ.

Chọn lọc vẫn hơn cắt ở cả 8 ô (+1,6 đến +14,1 đ.p.t.), nhưng nhỏ hơn 3–5 lần so với
Claude, và hai so sánh ghi trước đạt p < 0,05 trước hiệu chỉnh (7B ở 4K, 9B ở 8K) đều
không đạt sau Holm (0,077 và 0,070). Khác với Claude, oracle theo vết không cao hơn
oracle gold ở mô hình nhỏ (35,9 so với 37,5%; 40,6 so với 42,2%): các đơn vị bổ sung
bù chỗ thiếu của gold cho mô hình lớn nhưng không giúp mô hình nhỏ.

**Hành vi khi thiếu bằng chứng.** Hai mô hình nhỏ gần như không từ chối: 0/1.536 và
5/1.536 phản hồi, kể cả khi không có mã. Trong cùng điều kiện cắt ở 4K, Haiku từ chối
ở 36/64 câu. Kết quả này mở rộng quan sát ở S4-B (7B đoán sai, 14B từ chối) sang
repository thật và sang họ qwen3.5 (TD; p1 không mời trả UNKNOWN).

## Hàng thêm cho Bảng XIV

| Giả thuyết | Kết quả | Trạng thái |
|---|---|---|
| S3L-HL1 (GT) Acc cả repo ≤ 85% và cận trên CI < 95% | 7B 14,1% [7,6; 24,6]; 9B 25,0% [16,0; 36,8] | Ủng hộ |
| S3L-HL2 (GT) BM25 − cắt ≥ 10 đ.p.t. ở 4K, 8K (Holm) | 7B +12,5 (Holm 0,077), +9,4; 9B +7,8, +14,1 (Holm 0,070) | Không đạt sau hiệu chỉnh; chiều nhất quán |
| S3L-HL3 (GT) oracle − cả repo > 0 | 7B +23,4 [10,9; 35,9]; 9B +17,2 [6,2; 28,1] | Ủng hộ |
| S3L-HL4 (GT) 9B ≥ 7B ở đa số ô | 23 thắng / 1 thua / 0 hoà | Ủng hộ về mô tả; khác họ nên không tách được quy mô |

## Thêm vào Bảng XIII (V7) và V-E

- V7, S3-local: 9B có 72/1.536 phản hồi chạm 1024 token; 8 ô vượt 5% (lớn nhất là oracle
  theo vết, 8/64). Bỏ các mục bị cắt, không kết luận nào đổi (oracle theo vết − oracle
  0,0 đ.p.t.; BM25 − cắt ở 8K +13,6, p = 0,057).
- Hiệu lực bên trong: S3-local dùng trả lời trực tiếp, trong khi P cho thấy 7B trả lời
  trực tiếp gần như không giải được bài. Mức tuyệt đối của S3-local vì vậy không so được
  với S5; R và u so trong cùng chế độ trả lời.

## Câu đề xuất cho V-A

"S3-local cho thấy hai nút thắt không chỉ gắn với bối cảnh mà còn gắn với mô hình: trên
cùng repository frostline, Claude dùng được gần như trọn vẹn bằng chứng (R = 100%), còn
Qwen2.5-Coder-7B và qwen3.5-9B chỉ giữ lại 30% và 50% dù a = 1."
