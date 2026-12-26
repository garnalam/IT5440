# Nhật ký chạy ccbench trên mô hình cục bộ (17/11/2026)

Nhật ký này được **tổng hợp lại ngày 26/12/2026 từ log do máy tự ghi trong lúc chạy**, không phải
ghi tay tại thời điểm chạy. Mọi mốc giờ và số lượt lấy từ `logs/` và
`ccbench/results/local_*/results.jsonl`. Giờ trong log là UTC; giờ Việt Nam = UTC + 7.

## 1. Môi trường

| | |
|---|---|
| Máy | Server 2× NVIDIA L4 24 GB (chỉ dùng GPU 0), CentOS Stream 9, Python 3.11.17 |
| Phần mềm | Ollama 0.40.16, API gốc `/api/chat` |
| Mô hình | qwen2.5-coder:7b, qwen3.5:9b (Q4_K_M; qwen3.5 tắt thinking) |
| Tham số | temperature 0, seed 0, cửa sổ 32.768 token, tối đa 1.024 token trả lời, mỗi lần một câu |
| Phiên bản code | commit `a9f1ad9`, được ghi tự động trong `config.json` của cả ba lượt |
| Dữ liệu | frostline v1, 64 câu, SHA `5e550060fea81413` |

## 2. Diễn biến

| Giờ UTC | Giờ VN | Việc | Kết quả | Log gốc |
|---|---|---|---|---|
| 10:02 | 17:02 | Commit kế hoạch và code (`a9f1ad9`) | Giả thuyết cố định trước khi chạy | lịch sử git |
| 10:21:04 – 10:25:21 | 17:21 – 17:25 | Chạy thử 32 lượt (2 mô hình × 4 điều kiện × 4 câu) | 32 đạt, 0 lỗi | `logs/local_smoke.log` |
| 10:34:33 | 17:34 | Khởi động hàng đợi chính; kiểm tra lại lượt chạy thử | preflight OK; 0 lượt hỏng, 0 lượt rò thinking | `logs/queue.out` |
| 10:34:33 – 12:28:42 | 17:34 – 19:28 | qwen2.5-coder:7b, 1.536 lượt | 1.535 đạt, 1 lỗi | `logs/local_qwen7b.log` |
| 12:28:42 – 15:19:33 | 19:28 – 22:19 | qwen3.5:9b, 1.536 lượt | 1.536 đạt, 0 lỗi | `logs/local_qwen9b.log` |
| 15:19:33 | 22:19 | Hàng đợi kết thúc | `queue done` | `logs/queue.out` |
| 16:47:07 – 16:48:41 | 23:47 – 23:48 | Chạy lại lượt lỗi của 7b | Vẫn lỗi như cũ | `logs/local_qwen7b.log` |

Hàng đợi chính chạy 4 giờ 45 phút.

## 3. Trích log gốc

```
=== local_smoke start Tue Nov 17 10:21:04 AM UTC 2026 ===
[local_smoke-20261117-102105] 32 jobs total, 0 already done, 32 to run
  32/32 done (0 errors), 0.12 jobs/s
=== local_smoke exit=0 Tue Nov 17 10:25:21 AM UTC 2026 ===

preflight OK: Tue Nov 17 10:34:33 AM UTC 2026
smoke: 32 records, 0 bad, 0 with thinking leaked

=== local_qwen7b start Tue Nov 17 10:34:33 AM UTC 2026 ===
[local_qwen7b-20261117-103433] 1536 jobs total, 0 already done, 1536 to run
  1536/1536 done (1 errors), 0.22 jobs/s
=== local_qwen7b exit=0 Tue Nov 17 12:28:42 PM UTC 2026 ===

=== local_qwen9b start Tue Nov 17 12:28:42 PM UTC 2026 ===
[local_qwen9b-20261117-122842] 1536 jobs total, 0 already done, 1536 to run
  1536/1536 done (0 errors), 0.15 jobs/s
=== local_qwen9b exit=0 Tue Nov 17 03:19:33 PM UTC 2026 ===
queue done Tue Nov 17 03:19:33 PM UTC 2026
```

Đoạn trên đã lược bớt các dòng tiến độ (mỗi 25 lượt một dòng). Bản đủ nằm trong `logs/`.

## 4. Sự cố

**Một lượt lỗi:** qwen2.5-coder:7b, câu L1-02, điều kiện DGC 16K, ghi lúc 10:36:07 UTC.

- Thông báo: `prediction aborted, token repeat limit reached` (mô hình lặp token, Ollama tự dừng).
- ccbench đã thử 5 lần trong lượt chính và 5 lần nữa khi chạy lại lúc 16:47, đều cùng lỗi.
- Xử lý: giữ nguyên bản ghi và tính là trả lời sai. Vì chạy lại nên `results.jsonl` của 7b có 1.537
  dòng cho 1.536 lượt; khi phân tích chỉ lấy bản ghi sau cùng.

## 5. Các tệp để đối chiếu

| Tệp | Nội dung |
|---|---|
| [logs/queue.out](logs/queue.out) | Toàn bộ đầu ra của hàng đợi chính |
| [logs/local_smoke.log](logs/local_smoke.log) | Chạy thử |
| [logs/local_qwen7b.log](logs/local_qwen7b.log) | 7b, gồm cả lần chạy lại |
| [logs/local_qwen9b.log](logs/local_qwen9b.log) | 9b |
| `ccbench/results/local_*/results.jsonl` | Từng lượt gọi: giờ, câu hỏi, điều kiện, câu trả lời gốc, số token, thời gian, điểm |
| `ccbench/results/local_*/config.json` | Cấu hình, mã commit, mã băm dữ liệu |
