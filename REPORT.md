# IT5440 · Báo cáo: chạy benchmark ccbench trên mô hình nhỏ cục bộ

**Học phần:** IT5440 – Nguyên lý và kỹ thuật phân tích chương trình (kỳ 2026.1)
**Đóng góp cho:** bài báo nhóm *Measuring Context Use in Code LLMs with a Controlled Protocol and
Replicated Evidence* (bản khung tiếng Việt, 17/11/2026)
**Thời gian:** chuẩn bị và chạy 17/11/2026 · phân tích lại 23/11/2026 · viết lại 24/11/2026

---

## Tóm tắt

**Repo này làm gì.** Chạy lại toàn bộ thí nghiệm S3 của paper (64 câu hỏi về một repository Python
thật, 24 cách đưa code vào prompt) trên hai mô hình nhỏ chạy cục bộ là qwen2.5-coder:7b và
qwen3.5:9b. Trước đây thí nghiệm này mới chỉ chạy trên Claude Haiku và Sonnet.

**Vì sao cần.** Paper kết luận rằng mô hình lớn gặp khó ở khâu *đưa đúng code vào*, còn mô hình
nhỏ gặp khó ở khâu *dùng code đã có*. Nhưng mô hình lớn chỉ được đo trên repository thật, mô hình
nhỏ chỉ được đo trên code tổng hợp, nên không biết khác biệt đến từ kích thước mô hình hay từ loại
dữ liệu. Repo này lấp đúng ô còn trống đó.

**Kết quả chính.** Trên cùng repository và cùng câu hỏi, mô hình nhỏ làm kém hơn Claude rất nhiều,
kể cả khi prompt đã chứa đủ code cần thiết. Vấn đề không nằm ở chỗ thiếu code, mà ở chỗ mô hình
không dùng được code đã có.

- **Đưa cả repository vào prompt.** Claude đúng 98–100%. qwen2.5-coder:7b chỉ đúng 9/64 câu (14%),
  qwen3.5:9b đúng 16/64 câu (25%).
- **Chỉ đưa đúng phần code cần thiết.** 7b đúng 36%, 9b đúng 41%. Kể cả không có code thừa, hai
  mô hình này cũng chỉ làm được khoảng một phần ba số câu.
- **Thêm code thừa thì mất thêm nhiều câu.** Trong số câu đã làm đúng khi chỉ có code cần thiết,
  7b giữ được 7/23 câu khi đưa cả repository, 9b giữ được 13/26. Claude giữ trọn.
- **Khi prompt đủ code**, Claude đúng 92–100%, còn mô hình nhỏ chỉ đúng 23–54%.
- **Chọn code bằng tìm kiếm (BM25) vẫn tốt hơn cắt bớt code**, nhưng chỉ hơn 2–14 điểm (Claude:
  33–50 điểm), và chưa đủ chắc chắn về mặt thống kê.
- **Mô hình nhỏ gần như không bao giờ nói "không đủ thông tin".** Thiếu code thì vẫn đoán (0 và 5
  lần từ chối trên 1.536 câu trả lời), còn Claude thường từ chối.

**Ý nghĩa.** Kết luận "hai nút thắt" của paper đứng vững ngay trên cùng một repository: nút thắt
gắn với mô hình, không chỉ với loại dữ liệu. Đồng thời, một số khuyến nghị trong paper (đưa toàn
bộ code khi vừa cửa sổ, dùng tín hiệu từ chối để tìm thêm code) không áp dụng được cho mô hình nhỏ.

---

## 1. Repo này là gì

### 1.1 Mục đích

Repo chứa mọi thứ cần để chạy lại thí nghiệm S3 của paper trên mô hình nhỏ và tính lại toàn bộ
kết quả từ log thô: code benchmark, cấu hình, script chạy qua đêm trên server GPU, log thô, script
phân tích và báo cáo.

### 1.2 Cấu trúc

| Đường dẫn | Vai trò |
|---|---|
| `README.md` | Giới thiệu ngắn và trạng thái |
| `RUNPLAN.md` | Kế hoạch thí nghiệm và giả thuyết, **cố định trước khi chạy** |
| `SERVER_SETUP.md` | Hướng dẫn từng bước cài đặt và chạy trên server GPU |
| `SOURCE.md` | Nguồn gốc code lấy từ nơi khác và danh sách thay đổi |
| `run_queue.sh` | Hàng đợi chạy qua đêm: kiểm tra trước, chạy thử, rồi chạy chính; chạy lại được nếu bị ngắt |
| `ccbench/` | Bản sao benchmark ccbench (code, dữ liệu, kết quả Claude đã công bố) |
| `ccbench/ccbench/providers/ollama_native.py` | **Thêm mới**: cầu nối để ccbench gọi mô hình qua Ollama |
| `ccbench/configs/local_*.json` | **Thêm mới**: cấu hình chạy thử và chạy chính cho từng mô hình |
| `ccbench/results/local_*/` | **Kết quả mới**: câu trả lời gốc, điểm và thông tin cấu hình của từng lượt |
| `logs/` | Log gốc của hàng đợi trên server, giữ nguyên không chỉnh sửa |
| `NHATKY_CHAY.md` | Nhật ký chạy: từng bước, giờ, số lượt, lỗi, dẫn về dòng log tương ứng |
| `analysis/analyze.py` | Tính lại mọi bảng và kiểm định từ log thô (chỉ dùng thư viện chuẩn Python) |
| `analysis/figures.py` | Vẽ hình |
| `analysis/output/` | Bảng, hình và số liệu đầu ra |
| `REPORT.md` | Báo cáo này |
| `PAPER_S3_LOCAL.md` | Các đoạn văn viết sẵn theo văn phong paper để ghép vào bài |

### 1.3 Nguồn gốc code

- **ccbench** lấy nguyên từ repo `code-context-benchmark` của nhóm (commit `cc3e4e6`). Đây là
  benchmark đã dùng cho S3 trong paper.
- Chỉ **thêm mới**, không sửa logic cũ: một adapter Ollama, bốn file cấu hình, và 3 dòng đăng ký
  adapter. Prompt, bộ chấm, dữ liệu và các chiến lược dựng ngữ cảnh giữ nguyên, nên kết quả so sánh
  trực tiếp được với Claude.
- Cách gọi Ollama tham khảo từ repo `it5440-5kh-local-runs` của nhóm 5-KH (S5), không chép code.

Chi tiết ở [SOURCE.md](SOURCE.md).

---

## 2. Bối cảnh: bài paper gốc và chỗ còn trống

### 2.1 Bài paper nói gì

Paper đề xuất một **giao thức đo** xem mô hình ngôn ngữ có dùng được code trong ngữ cảnh hay không.
Ý chính là tách độ chính xác thành hai phần:

- **Khả dụng**: code cần thiết có nằm trong prompt hay không.
- **Sử dụng**: khi code cần thiết đã nằm trong prompt, mô hình có dùng được hay không.

Nếu mô hình trả lời sai vì thiếu code, cần tìm code tốt hơn. Nếu sai dù đã đủ code, tìm thêm code
không giúp gì mà cần bớt code thừa. Một con số độ chính xác chung không phân biệt được hai trường
hợp này.

Paper áp dụng giao thức cho năm nghiên cứu do các thành viên khác nhau thực hiện:

| Nghiên cứu | Dữ liệu | Mô hình | Đo cái gì |
|---|---|---|---|
| S1, P | Chuỗi hàm tổng hợp | Qwen2.5-Coder-7B | Vị trí của code, lượng code thừa |
| S2 | Code thật của thư viện toolz | DeepSeek-V4-Flash, Qwen3.6-27B | Vị trí, độ dài ngữ cảnh |
| S3 | **Repository frostline (code thật)** | **Claude Haiku 5.5, Sonnet 5.5** | Cách chọn code đưa vào prompt |
| S4 | Chuỗi hàm tổng hợp | Qwen2.5-Coder 3B, 7B, 14B | Kích thước mô hình, hành vi khi thiếu code |
| S5 | Chuỗi hàm tổng hợp | Qwen2.5-Coder-7B, qwen3.5-9B | Vị trí, độ dài, họ mô hình |

### 2.2 Chỗ còn trống

Kết luận chính của paper (Mục V-A và VI) là có **hai nút thắt khác nhau**:

- Với mô hình lớn ở cấp repository (S3), nút thắt là *khả dụng*: khi đủ code, Claude dùng được gần
  như trọn vẹn, nên điều quan trọng là đưa đúng code vào.
- Với mô hình nhỏ (S1, P, S4, S5), nút thắt là *sử dụng*: code cần thiết luôn có mặt, nhưng code
  thừa làm mô hình mất phần lớn năng lực.

Vấn đề là hai kết luận này đến từ hai bộ dữ liệu khác nhau. Xếp các nghiên cứu theo mô hình và loại
dữ liệu thì thấy ngay ô còn trống:

| | Code tổng hợp | Code thật (toolz, 1 hàm) | Repository thật (frostline) |
|---|---|---|---|
| Mô hình nhỏ (7B, 9B) | S1, P, S4, S5 | S5 (gần mức sàn, chỉ mô tả) | **chưa có → repo này** |
| Mô hình lớn (27B, API) | — | S2 | — |
| Claude | — | — | S3 |

Vì mô hình nhỏ chưa từng được đo trên repository, không thể biết kết luận "mô hình nhỏ gặp khó ở
khâu sử dụng" là do **kích thước mô hình** hay do **code tổng hợp dễ gây nhiễu**. Paper tự ghi nhận
điểm này ở phần hạn chế (S3 chỉ có hai mô hình cùng họ, chạy qua CLI, không đặt được temperature).

### 2.3 Câu hỏi của repo này

1. Khi cả repository nằm trong prompt (đủ code), mô hình nhỏ có dùng được như Claude không?
2. Phát hiện chính của S3, "chọn code có xếp hạng tốt hơn hẳn cắt code", có lặp lại ở mô hình nhỏ
   không?
3. Khi thiếu code, mô hình nhỏ từ chối hay đoán?

---

## 3. Bổ sung vào phần nào của paper

Các đoạn văn viết sẵn theo văn phong paper nằm ở [PAPER_S3_LOCAL.md](PAPER_S3_LOCAL.md).

| Phần của paper | Bổ sung gì |
|---|---|
| IV-A (thiết lập), Bảng III | Mô tả "S3-local": cùng dữ liệu, prompt, bộ chấm với S3; hai mô hình nhỏ qua Ollama |
| IV-B (RQ1), Bảng V | Thêm hàng cho 7b và 9b ở mọi chiến lược và giới hạn token |
| Bảng VI (phân rã khả dụng / sử dụng) | Thêm cột cho 7b và 9b: độ chính xác khi đủ code chỉ 23–54% so với 92–100% của Claude |
| IV-B, đoạn "hành vi khi thiếu bằng chứng" | Mô hình nhỏ gần như không từ chối trên repository thật, mở rộng S4-B |
| IV-D (RQ3), đoạn tỷ lệ giữ lại | Tỷ lệ giữ lại khi đưa cả repository: 30% và 50%, so với 100% ở Claude |
| Bảng XIII (V7, cắt câu trả lời) | 9b có 72/1.536 câu trả lời bị cắt ở 1024 token; phân tích khi bỏ các câu đó |
| Bảng XIV (trạng thái giả thuyết) | Bốn hàng S3L-HL1 đến HL4, gồm cả giả thuyết không đạt |
| V-A (ý nghĩa) | Một câu khẳng định "hai nút thắt" trên cùng một repository |
| V-C (đối chiếu), dự đoán về Self-Route | Bằng chứng thêm: qwen3.5-9B cũng không từ chối, nên Self-Route khó áp dụng |
| V-E (hạn chế) | Ghi rõ S3-local dùng chế độ trả lời ngay; giảm một phần hạn chế "S3 chỉ có Claude" |

Lưu ý: hai mô hình này đã có trong S5, nên **số mô hình của paper (tám) không đổi**. Repo này chỉ
thêm dữ liệu cho hai mô hình đó trên một loại tác vụ mới.

---

## 4. Thiết kế thí nghiệm

### 4.1 Dữ liệu

Repository **frostline** (điều phối bưu kiện kho lạnh), viết tay cho benchmark: 74 tệp, 278 đơn vị
code, khoảng 26 nghìn token (theo cách đếm của Claude). Repository cố ý có các cấu trúc khó: đăng ký
qua registry, plugin ghi đè, bus sự kiện, kế thừa ba tầng, và các hàm "giả" trùng tên để gây nhầm.

64 câu hỏi chia 5 mức:

| Mức | Loại câu | Số câu |
|---|---|---|
| L1 | Trong một tệp | 13 |
| L2 | Nhiều tệp, gọi trực tiếp | 10 |
| L3 | Liên module, gọi gián tiếp | 13 |
| L4 | Luồng dữ liệu qua nhiều tầng | 12 |
| L5 | Phân tích tác động của một thay đổi | 16 |

**Đáp án lấy bằng cách chạy code thật**, không do người hay mô hình gán. Tập hàm cần thiết của mỗi
câu được xác định bằng vết thực thi. Trước khi chạy, lệnh `build-dataset --check` xác nhận dữ liệu
khớp từng byte với bản đã dùng cho Claude.

### 4.2 Mô hình

| | qwen2.5-coder:7b | qwen3.5:9b |
|---|---|---|
| Họ | Qwen2.5-Coder (chuyên code) | qwen3.5 (đa năng, có chế độ thinking) |
| Lượng tử hóa | 4-bit (Q4_K_M) | 4-bit (Q4_K_M) |
| Thinking | không có | tắt |
| Đã dùng ở | S1, P, S4, S5 | S5 |

Chọn đúng hai mô hình của S5 để mỗi mô hình có dữ liệu trên cả code tổng hợp lẫn repository thật.

**Cấu hình chung:** temperature 0, seed 0, mỗi lần một câu, tối đa 1024 token trả lời, cửa sổ ngữ
cảnh 32.768 token. Prompt, bộ chấm và giới hạn trả lời giống hệt lượt chạy Claude.

**Prompt bắt trả lời ngay.** Prompt của ccbench yêu cầu trả về một đối tượng JSON gồm đáp án, dòng
code làm bằng chứng và giải thích tối đa hai câu. Trung vị độ dài câu trả lời chỉ 113–140 token. Đây
là khác biệt quan trọng so với S1, P, S4, S5, nơi mô hình được suy luận từng bước (xem mục 10).

### 4.3 Các cách đưa code vào prompt

Mỗi câu hỏi được hỏi dưới 24 điều kiện, tổng cộng 24 × 64 = 1.536 lượt cho mỗi mô hình:

| Điều kiện | Đưa gì vào prompt | Số điều kiện |
|---|---|---|
| Không code | Chỉ có câu hỏi | 1 |
| Code cần thiết (oracle) | Chỉ các hàm người viết benchmark đánh dấu là cần | 1 |
| Code cần thiết theo vết chạy | Các hàm trên, cộng mọi hàm thực sự được gọi khi chạy code. **Điều kiện tham chiếu** | 1 |
| Cả repository | Toàn bộ code, không cắt (khoảng 20 nghìn token với tokenizer qwen) | 1 |
| Cắt repository | Toàn bộ code theo thứ tự tệp, cắt khi hết giới hạn | 4 (2K, 4K, 8K, 16K) |
| Tệp cố định | 10 tệp kiến trúc chính, cắt theo giới hạn | 4 |
| BM25 | Tìm hàm liên quan bằng từ khóa, xếp hạng, lấy đến hết giới hạn | 4 |
| BM25 + tên | BM25, cộng các hàm có tên được nhắc tới | 4 |
| DGC | Đi theo đồ thị lời gọi hàm từ các hàm liên quan nhất | 4 |

### 4.4 Cách chấm và các chỉ số

Bộ chấm (phiên bản s2) đọc đáp án từ JSON và so với đáp án thực thi theo luật cho từng kiểu (số,
chuỗi, tập hợp, danh sách). Mỗi câu trả lời được xếp vào một trong bốn loại: **đúng**, **từ chối**
(trả null hoặc nói không đủ thông tin), **đoán sai** (đưa giá trị cụ thể nhưng sai), **không có đáp
án** (không đọc được câu trả lời, hoặc lượt chạy lỗi). Ba loại sau đều tính là sai.

Ngoài độ chính xác, báo cáo dùng hai chỉ số:

- **Tỉ lệ giữ lại.** Trong số câu mô hình làm đúng ở điều kiện tham chiếu, bao nhiêu câu vẫn đúng ở
  điều kiện đang xét. Chỉ số này không bị ảnh hưởng bởi việc mô hình nhỏ vốn làm được ít câu, nên so
  được giữa mô hình nhỏ và Claude.
- **Độ chính xác khi đủ code.** Chỉ tính trên những câu mà prompt chứa đủ mọi hàm cần thiết. Nếu chỉ
  số này thấp thì lỗi nằm ở khâu dùng code, không phải khâu đưa code vào.

### 4.5 Thống kê

- Mọi so sánh giữa hai điều kiện làm trên cùng 64 câu (ghép cặp), nên độ khó khác nhau giữa các câu
  không ảnh hưởng.
- Khoảng tin cậy 95% (KTC) cho tỉ lệ: phương pháp Wilson. Cho hiệu số: bootstrap theo câu, 10.000
  lần, hạt giống 7.
- Kiểm định hai điều kiện: McNemar chính xác hai phía, chỉ dùng các câu mà hai điều kiện cho kết quả
  khác nhau.
- Khi làm nhiều phép thử cho cùng một giả thuyết: hiệu chỉnh Holm.

### 4.6 Giả thuyết ghi trước

Trước khi chạy, [RUNPLAN.md](RUNPLAN.md) ghi năm giả thuyết kèm ngưỡng kết luận:

- **HL1.** Khi đưa cả repository, mô hình nhỏ đạt ≤ 85% và cận trên KTC < 95%.
- **HL2.** BM25 hơn cắt repository ít nhất 10 điểm và có ý nghĩa ở 4K và 8K.
- **HL3.** Code cần thiết hơn cả repository, báo cáo kèm KTC.
- **HL4.** 9b ≥ 7b ở đa số điều kiện.
- **HL5** (thăm dò, không ngưỡng). So tỉ lệ nhầm sang đáp án "mồi" với Claude.

Kết quả kiểm định chi tiết ở mục 11.

---

## 5. Quá trình thực hiện

### 5.1 Chuẩn bị trên máy cá nhân

**Sao chép benchmark và kiểm tra nguyên vẹn.** Lấy ccbench từ repo của nhóm, chạy 26 test và lệnh
kiểm tra dữ liệu (mã băm dữ liệu `5e550060fea81413`, repository `8da947b42b62564d`).

**Viết adapter Ollama.** ccbench chỉ có sẵn cách gọi Claude và các API kiểu OpenAI. Adapter mới gọi
API gốc của Ollama (`/api/chat`) vì hai lý do rút từ kinh nghiệm của nhóm 5-KH:

- API kiểu OpenAI của Ollama (`/v1`) **bỏ qua lệnh tắt thinking** với qwen3.5. Mô hình sẽ dùng hết
  1024 token để "nghĩ" rồi trả lời rỗng.
- Ollama mặc định dùng cửa sổ ngữ cảnh nhỏ và **cắt bớt prompt dài mà không báo**. Nếu không đặt rõ
  32.768 token, prompt cả repository sẽ bị cắt, và mô hình sai vì thiếu code chứ không vì không dùng
  được code. Kết quả khi đó sẽ sai bản chất.

Adapter ghi thêm vào mỗi lượt: lý do dừng (hết token hay tự dừng), số ký tự thinking, số token thật
đọc vào và sinh ra. Các thông tin này dùng để kiểm tra độ tin cậy ở mục 9.

**Viết hàng đợi chạy qua đêm** (`run_queue.sh`):

1. Kiểm tra trước: Ollama đang chạy, mọi mô hình cần dùng đã được tải.
2. Chạy thử 32 lượt (2 mô hình × 4 điều kiện × 4 câu). Tự kiểm tra: không lượt nào lỗi, không trả
   lời rỗng, không rò thinking. Nếu không đạt thì **dừng, không chạy tiếp**.
3. Chạy chính 7b rồi 9b, mỗi mô hình 1.536 lượt.
4. Nếu bị ngắt (mất SSH, khởi động lại máy), chạy lại đúng lệnh cũ. ccbench bỏ qua các lượt đã xong
   và không bao giờ ghi đè kết quả cũ.

**Ghi kế hoạch trước khi chạy.** RUNPLAN.md (giả thuyết và ngưỡng) được commit lúc 10:02 UTC ngày
17/11 (commit `a9f1ad9`). File cấu hình của từng lượt chạy ghi lại đúng mã commit này, chứng minh lượt
chạy dùng đúng code và kế hoạch đã commit.

### 5.2 Cài đặt trên server GPU

| | |
|---|---|
| Phần cứng | 2× NVIDIA L4 24 GB, chỉ dùng GPU 0 |
| Hệ điều hành | CentOS Stream 9, Python 3.11.17 (conda) |
| Phần mềm | Ollama 0.40.16, cài không cần quyền root |

Hai trở ngại gặp phải khi cài (đã ghi lại trong [SERVER_SETUP.md](SERVER_SETUP.md)):

- Ollama bản mới đóng gói dạng `.tar.zst`, máy chưa có `zstd`. Đã lấy gói zstd dựng sẵn từ conda-forge.
- Máy đặt sẵn biến môi trường `OLLAMA_MODELS=/dev/ollama/models` làm Ollama chết ngay khi khởi động
  (không có quyền ghi). Đã đè bằng thư mục riêng trong thư mục người dùng.

### 5.3 Chạy

Nhật ký chi tiết kèm trích log gốc: [NHATKY_CHAY.md](NHATKY_CHAY.md).

| Bước | Thời gian (UTC, 17/11/2026) | Số lượt | Kết quả |
|---|---|---|---|
| Chạy thử | 10:21–10:25 (4 phút) | 32 | 32 đạt, 0 lỗi, 0 rò thinking |
| qwen2.5-coder:7b | 10:34–12:28 (1 giờ 54 phút) | 1.536 | 1.535 đạt, 1 lỗi |
| qwen3.5:9b | 12:28–15:19 (2 giờ 51 phút) | 1.536 | 1.536 đạt, 0 lỗi |
| Chạy lại lượt lỗi | 16:47–16:48 | 1 | vẫn lỗi (mô hình lặp vô hạn) |

Tổng cộng 3.105 lượt gọi mô hình trong khoảng 4 giờ 45 phút. Mỗi câu trung bình mất 4,4 giây (7b) và
6,7 giây (9b), riêng câu đưa cả repository mất 11–13 giây. Kế hoạch ước tính 8–12 giờ, nên thực tế
nhanh hơn khoảng hai lần, do câu trả lời ngắn (trả lời ngay, không suy luận).

**Lượt lỗi duy nhất:** 7b, câu L1-02, điều kiện DGC 16K. Mô hình lặp lại một chuỗi token đến khi
Ollama tự dừng ("token repeat limit reached"). Hàng đợi đã thử lại và lỗi lặp lại, nên lượt này được
giữ nguyên và tính là sai.

### 5.4 Phân tích

1. Gom kết quả thô từ server về repo (`ccbench/results/local_*`, `logs/`).
2. `analysis/analyze.py` đọc mọi câu trả lời gốc, **chấm lại** bằng đúng bộ chấm đã dùng cho Claude,
   rồi tính mọi bảng, khoảng tin cậy và kiểm định. Script cũng đọc lại kết quả Claude và tính lại,
   đảm bảo hai bên được chấm cùng một cách.
3. `analysis/figures.py` vẽ hình.
4. Ngày 23/11, phân tích được căn lại theo đúng quy ước của paper (cách tính lượt lỗi, điều kiện tham
   chiếu, hiệu chỉnh Holm, bốn loại câu trả lời). Kết quả Claude sau khi chấm lại khớp Bảng V và Bảng
   VI đã công bố trong paper, xác nhận script tính đúng.

---

## 6. Kết quả

### 6.1 Đưa cả repository: mô hình nhỏ chỉ đúng 14–25%, Claude gần như tuyệt đối

| Mô hình | Đúng / 64 | Độ chính xác [KTC 95%] |
|---|---|---|
| qwen2.5-coder:7b | 9 | 14,1% [7,6; 24,6] |
| qwen3.5:9b | 16 | 25,0% [16,0; 36,8] |
| Claude Haiku 5.5 | 63 | 98,4% [91,7; 99,7] |
| Claude Sonnet 5.5 | 64 | 100% [94,3; 100] |

**Khoảng cách không phải do code bị cắt mất.** Prompt cả repository dài khoảng 19,7 nghìn (7b) và
20,7 nghìn token (9b), dài nhất 21,6 nghìn, đều nằm gọn trong cửa sổ 32.768 token. Mọi hàm cần thiết
đều có trong prompt ở cả 64 câu.

### 6.2 Ngay cả khi chỉ có code cần thiết, mô hình nhỏ chỉ làm được khoảng một phần ba

| Mô hình | Không code | Code cần thiết | Code cần thiết theo vết chạy | Cả repository |
|---|---|---|---|---|
| qwen2.5-coder:7b | 4,7% | 37,5% | 35,9% | 14,1% |
| qwen3.5:9b | 7,8% | 42,2% | 40,6% | 25,0% |
| Claude Haiku 5.5 | 10,9% | 79,7% | 95,3% | 98,4% |
| Claude Sonnet 5.5 | 15,6% | 84,4% | 96,9% | 100% |

![các điều kiện tham chiếu](analysis/output/fig2_reference_conditions.png)

**Mức trần của mô hình nhỏ thấp ngay từ đầu.** Với code đã lọc sẵn, không có gì thừa, 7b vẫn chỉ
đúng 23/64 câu và 9b đúng 26/64. Vì vậy không nên đọc kết quả là "sụt từ 100% xuống 14%". Cách đọc
đúng là so phần mất đi với mức trần của chính mô hình đó (mục 6.3).

**Thêm các hàm được gọi khi chạy code giúp Claude, nhưng không giúp mô hình nhỏ.** Với Claude, bản
"theo vết chạy" cao hơn bản "người đánh dấu" 12–16 điểm, vì người viết benchmark bỏ sót một số hàm
ở câu nhiều tầng. Với 7b và 9b, bản theo vết chạy còn thấp hơn một chút (1,6 điểm). Hàm bổ sung đúng
là cần thiết, nhưng mô hình nhỏ không tận dụng được.

### 6.3 Code thừa làm mất từ một nửa đến hơn hai phần ba số câu đã làm được

| Mô hình | Đúng ở tham chiếu | Vẫn đúng khi đưa cả repository | Tỉ lệ giữ lại |
|---|---|---|---|
| qwen2.5-coder:7b | 23 | 7 | 30% |
| qwen3.5:9b | 26 | 13 | 50% |
| Claude Haiku 5.5 | 61 | 61 | 100% |
| Claude Sonnet 5.5 | 62 | 62 | 100% |

**Cùng lượng bằng chứng, thêm khoảng 16 nghìn token code không liên quan là đủ làm mô hình nhỏ hỏng
nhiều câu.** So với điều kiện tham chiếu, đưa cả repository làm 7b mất 21,9 điểm [9,4; 34,4] và 9b
mất 15,6 điểm [4,7; 28,1]. Cả hai khoảng tin cậy đều nằm hẳn trên 0, nên mức mất này là thật, không
phải ngẫu nhiên. Với Claude, đưa cả repository còn cho kết quả cao hơn tham chiếu.

### 6.4 Khi đã đủ code, Claude dùng được gần hết, mô hình nhỏ thì không

Ở các điều kiện có giới hạn token, có câu prompt chứa đủ hàm cần thiết, có câu thì thiếu. Tách riêng
hai nhóm câu đó với BM25:

| Giới hạn | Số câu đủ code | 7b: đúng khi đủ / khi thiếu | 9b: đủ / thiếu | Haiku: đủ / thiếu | Sonnet: đủ / thiếu |
|---|---|---|---|---|---|
| 2K | 13/64 | 46% / 12% | 54% / 14% | 100% / 27% | 92% / 47% |
| 4K | 20/64 | 35% / 9% | 40% / 14% | 95% / 39% | 100% / 57% |
| 8K | 29/64 | 28% / 9% | 48% / 17% | 97% / 51% | 100% / 63% |
| 16K | 39/64 | 23% / 12% | 38% / 12% | 95% / 60% | 100% / 68% |

**Đây là bằng chứng rõ nhất cho việc nút thắt chuyển từ "đưa code vào" sang "dùng code".** Claude
đúng 92–100% mỗi khi prompt đủ code, nên với Claude chỉ cần đưa đúng code vào là xong. Mô hình nhỏ
chỉ đúng 23–54% ngay cả khi đủ code. Với 7b, tỉ lệ này còn **giảm** khi giới hạn token tăng (46% ở
2K, 23% ở 16K): prompt dài hơn chứa đủ code nhưng cũng kèm nhiều code khác, và mô hình bị lạc. DGC
cho cùng hình ảnh (7b: 12–25%, 9b: 42–49%, Claude: 88–100%; xem SUMMARY.md).

**Mô hình nhỏ cũng không bù được phần thiếu.** Khi prompt thiếu code, Claude vẫn đúng đến 68% câu
nhờ suy luận từ phần có. Mô hình nhỏ chỉ đúng 9–17%.

### 6.5 Chọn code bằng tìm kiếm tốt hơn cắt bớt, nhưng chênh lệch nhỏ và chưa chắc chắn

Độ chính xác (%) khi bị giới hạn số token:

| Mô hình | Cách đưa code | 2K | 4K | 8K | 16K |
|---|---|---|---|---|---|
| qwen2.5-coder:7b | Cắt repository | 4,7 | 4,7 | 7,8 | 17,2 |
| | BM25 | 18,8 | 17,2 | 17,2 | 18,8 |
| qwen3.5:9b | Cắt repository | 14,1 | 14,1 | 17,2 | 18,8 |
| | BM25 | 21,9 | 21,9 | 31,2 | 28,1 |
| Claude Haiku 5.5 | Cắt repository | 7,8 | 14,1 | 21,9 | 43,8 |
| | BM25 | 42,2 | 56,2 | 71,9 | 81,2 |
| Claude Sonnet 5.5 | Cắt repository | 18,8 | 23,4 | 34,4 | 48,4 |
| | BM25 | 56,2 | 70,3 | 79,7 | 87,5 |

![độ chính xác theo giới hạn token](analysis/output/fig1_accuracy_vs_budget.png)

**Chiều hướng giống Claude, nhưng độ lớn chỉ bằng một phần ba đến một phần năm.** BM25 hơn cắt ở cả
8 ô của hai mô hình nhỏ, nhưng chỉ 2–14 điểm. Hai ô vượt ngưỡng 10 điểm (7b ở 4K, 9b ở 8K) có p =
0,039 và 0,035, nhưng sau khi hiệu chỉnh cho việc làm hai phép thử thì còn 0,077 và 0,070, không đạt.
Kết luận: **chiều hướng nhất quán, nhưng chưa đủ chắc chắn với 64 câu**.

**Với mô hình nhỏ, đưa cả repository không phải là lựa chọn tốt nhất.** 9b đạt 34,4% với DGC 16K và
31,2% với BM25 8K, đều cao hơn 25,0% khi đưa cả repository, dù dùng ít token hơn. 7b cũng tương tự
(18,8% với BM25 so với 14,1%). Đây là quan sát mô tả, chưa kiểm định, nhưng ngược với Claude, nơi đưa
cả repository luôn tốt nhất.

### 6.6 Mô hình nhỏ gần như không bao giờ nói "không đủ thông tin"

Số câu theo từng loại câu trả lời:

| Điều kiện | 7b: đúng / từ chối / đoán sai | 9b | Haiku | Sonnet |
|---|---|---|---|---|
| Không code | 3 / 0 / 61 | 5 / 2 / 57 | 7 / 23 / 34 | 10 / 3 / 51 |
| Cắt repository ở 4K | 3 / 0 / 61 | 9 / 0 / 55 | 9 / 36 / 19 | 15 / 30 / 19 |
| BM25 ở 4K | 11 / 0 / 53 | 14 / 0 / 50 | 36 / 12 / 16 | 45 / 7 / 12 |
| Cả repository | 9 / 0 / 55 | 16 / 0 / 48 | 63 / 0 / 1 | 64 / 0 / 0 |

**Thiếu code thì mô hình nhỏ vẫn đoán.** Trên toàn bộ 1.536 câu trả lời, 7b không từ chối lần nào và
9b từ chối 5 lần. Khi code bị cắt ở 4K, Haiku từ chối 36/64 câu và Sonnet 30/64. Điều này khớp với S4
của paper (7B đoán sai, 14B biết từ chối) và cho thấy hiện tượng xuất hiện cả trên repository thật và
ở họ qwen3.5.

Lưu ý: prompt không cho phép trả lời "UNKNOWN", và ở điều kiện không code còn ghi "Give your best
answer". Đây là mô tả hành vi dưới prompt này, chưa phải phép đo khả năng từ chối khi được phép. Danh
sách rỗng `[]` được tính là đoán sai, vì với câu hỏi dạng "những gì bị ảnh hưởng" nó là một khẳng
định cụ thể.

### 6.7 Câu hỏi nhiều bước là khó nhất

![theo mức](analysis/output/fig3_by_level.png)

Khi đưa cả repository: 7b đúng 31% câu L1 nhưng 8% câu L4 và 0% câu L5; 9b đúng 54% câu L1, 0% câu
L4 và 25% câu L5. Claude đúng gần 100% ở mọi mức. Mô hình nhỏ giữ được câu chỉ cần đọc một chỗ, và
hỏng ở câu phải nối nhiều bước. BM25 ở 4K cho cùng hình dạng.

### 6.8 qwen3.5:9b tốt hơn qwen2.5-coder:7b ở 23/24 điều kiện, nhưng không kết luận được về kích thước

9b đúng nhiều câu hơn 7b ở 23 điều kiện, kém ở 1, hòa 0. Tuy nhiên hai mô hình thuộc hai họ khác nhau.
Paper đã cho thấy họ mô hình ảnh hưởng mạnh đến hành vi, nên con số này là khác biệt gộp của họ và kích
thước. Muốn tách riêng kích thước cần một dãy cùng họ (3B, 7B, 14B) như S4.

---

## 7. Ý nghĩa

### 7.1 Đối với bài paper

**Kết luận "hai nút thắt" được củng cố, và rõ hơn.** Trước đây, kết luận này có thể bị phản biện là
"mô hình nhỏ gặp khó chỉ vì code tổng hợp được thiết kế để gây nhiễu". Repo này cho thấy trên **cùng
repository thật, cùng câu hỏi, cùng prompt**, Claude vẫn gặp khó ở khâu đưa code vào (độ chính xác
khi đủ code 92–100%), còn mô hình nhỏ gặp khó ở khâu dùng code (23–54%). Nút thắt gắn với mô hình,
không chỉ với loại dữ liệu.

**Lăng kính khả dụng / sử dụng hoạt động trên mô hình khác.** Phân rã của paper (Bảng VI) trước đây
chỉ được áp dụng cho Claude. Áp dụng cho mô hình nhỏ, nó chỉ ra ngay vì sao độ chính xác thấp: không
phải BM25 hay DGC chọn sai code, mà mô hình không dùng được code đã chọn. Đây là minh chứng cho giá
trị của giao thức mà paper đề xuất.

**Giới hạn phạm vi của một số khuyến nghị.** Bảng XVI của paper khuyến nghị "đưa toàn bộ khi code vừa
cửa sổ và mô hình mạnh". Dữ liệu ở đây cho thấy điều kiện "mô hình mạnh" là bắt buộc: với mô hình
nhỏ, đưa cả repository còn kém hơn chọn lọc (mục 6.5). Khuyến nghị "dùng tín hiệu từ chối để tìm thêm
code" (Self-Route) cũng không áp dụng được cho cả qwen3.5-9B, không chỉ Qwen2.5-Coder-7B như paper đã
ghi.

**Phát hiện chính của S3 chỉ lặp lại một phần.** "Chọn lọc có xếp hạng thắng cắt" vẫn đúng chiều,
nhưng lợi ích co lại còn một phần ba đến một phần năm. Paper nên ghi rõ lợi ích này phụ thuộc vào
năng lực sử dụng của mô hình.

**Thêm một ví dụ cho kiểm soát V7.** 9b có 8 điều kiện có hơn 5% câu trả lời bị cắt. Đây là dữ liệu
thêm cho mục "cắt cụt đầu ra" trong Bảng XIII.

### 7.2 Đối với người dùng mô hình nhỏ cục bộ trên code thật

- **Không nên đưa cả repository vào prompt**, kể cả khi vừa cửa sổ. Chọn lọc cho kết quả tốt hơn với
  ít token hơn.
- **Ưu tiên giảm code thừa** hơn là tìm thêm code. Với 7b, thêm code (giới hạn lớn hơn) còn làm giảm
  độ chính xác khi đủ code.
- **Không tin vào việc mô hình "biết mình không biết".** Mô hình nhỏ hầu như luôn trả lời, kể cả khi
  không có code nào.
- **Cho mô hình suy luận từng bước** (xem hạn chế ở mục 10): kết quả S5 gợi ý đây có thể là yếu tố
  quyết định.

### 7.3 Đối với phương pháp đo

- **Phải đặt cửa sổ ngữ cảnh rõ ràng khi chạy qua Ollama**, và phải kiểm tra cắt prompt bằng số token
  thật. Chỉ số "prompt có đủ hàm cần thiết" của benchmark tính trên prompt trước khi gửi đi, nên không
  phát hiện được việc Ollama cắt bớt.
- **Cách trả lời (trả lời ngay hay suy luận) phải được ghi như một biến của thí nghiệm**, vì nó có thể
  thay đổi mức trần của mô hình nhỏ nhiều hơn mọi biến khác.

---

## 8. So với các nghiên cứu khác của nhóm

| | S5 (code tổng hợp, suy luận từng bước) | Repo này (repository thật, trả lời ngay) |
|---|---|---|
| qwen2.5-coder:7b | Không nhiễu 66–70%; có nhiễu ở 4K: 28 / 6 / 6% (đầu / giữa / cuối) | Tham chiếu 35,9%; cả repository 14,1% (giữ lại 30%) |
| qwen3.5:9b | Không nhiễu 98–100%; có nhiễu ở 4K: 92–96% | Tham chiếu 40,6%; cả repository 25,0% (giữ lại 50%) |
| Claude | — | Tham chiếu 95–97%; cả repository 98–100% (giữ lại 100%) |

**Kết luận chung với S5: vấn đề của mô hình nhỏ nằm ở khâu dùng code.** Báo cáo 5-KH thấy
qwen2.5-coder chép lại đúng 100% đoạn code ở giữa ngữ cảnh nhưng truy vết sai. Ở đây, prompt đủ code
mà 7b vẫn chỉ đúng 23–46%. Hai kết quả cùng chỉ về một hướng.

**Điểm mới: qwen3.5:9b gần như không bị nhiễu ở S5, nhưng mất một nửa số câu trên repository thật.**
Chưa tách được nguyên nhân, vì hai thí nghiệm khác nhau ở ba điểm cùng lúc: loại nhiễu (code thật lạc
đề so với hàm tổng hợp), loại câu hỏi, và cách trả lời. So sánh giữa hai cột chỉ mang tính mô tả.

---

## 9. Kiểm tra độ tin cậy của số liệu

| Nguy cơ | Đã kiểm tra thế nào | Kết quả |
|---|---|---|
| Ollama cắt bớt prompt dài mà không báo | So số token thật Ollama đọc với cửa sổ 32.768 | Prompt dài nhất 21.607 token, không prompt nào chạm cửa sổ |
| qwen3.5 suy nghĩ ngầm (thinking) | Đếm ký tự thinking trong mọi câu trả lời | 0 ở cả 3.072 lượt |
| Câu trả lời bị cắt ở 1024 token | Đếm theo từng điều kiện; tính lại sau khi bỏ các câu bị cắt | 7b: 1 câu. 9b: 72 câu, 8 điều kiện vượt 5%. Bỏ các câu bị cắt, không kết luận nào đổi |
| Bộ chấm đọc sai câu trả lời | Chấm lại mọi câu từ câu trả lời gốc bằng cùng bộ chấm với Claude | Số của Claude chấm lại khớp bảng đã công bố trong paper |
| Dữ liệu khác với bản Claude đã dùng | Lệnh kiểm tra mã băm dữ liệu trước khi chạy | Khớp từng byte |
| Lượt chạy lỗi | Ghi lại, thử lại, không bỏ đi | 1 lượt của 7b lặp vô hạn; tính là sai |
| Sửa kế hoạch sau khi xem kết quả | So thời điểm commit RUNPLAN với thời điểm chạy | RUNPLAN commit trước khi chạy và không sửa sau đó |

**Về các câu bị cắt của 9b.** Tám điều kiện vượt ngưỡng 5% đã ghi trong kế hoạch: code cần thiết theo
vết chạy 8/64, BM25 + tên ở 16K 7/64, ở 2K 6/64, ở 4K 6/64, ở 8K 4/64, DGC ở 16K 6/64, ở 8K 5/64, BM25
ở 8K 4/64. Khi bỏ các câu bị cắt rồi so lại: bản theo vết chạy so với bản người đánh dấu chênh 0 điểm
(trước đó −1,6); BM25 so với cắt ở 8K còn +13,6 điểm (trước đó +14,1); tham chiếu so với cả repository
+18,2 điểm (trước đó +15,6). Độ chính xác của 9b ở các điều kiện này nên đọc là cận dưới.

---

## 10. Hạn chế và việc tiếp theo

**Hạn chế**

- **Prompt bắt trả lời ngay.** Paper ghi nhận qwen2.5-coder-7B trả lời ngay gần như không giải được bài
  (0/40 ở P), và cần suy luận từng bước mới làm được. Mức trần thấp của mô hình nhỏ ở đây vì vậy có
  thể phần lớn do cách trả lời. Tỉ lệ giữ lại và độ chính xác khi đủ code vẫn so được giữa các điều
  kiện vì cùng một cách trả lời, nhưng con số tuyệt đối không nên so thẳng với S5.
- **Cỡ mẫu.** 64 câu, một repository. Khoảng tin cậy cho mỗi tỉ lệ rộng khoảng ±10 điểm. Chênh lệch
  dưới 15 điểm khó đạt ý nghĩa thống kê.
- **Một lần chạy.** Temperature 0, một seed. Chưa đo được mức dao động giữa các lần chạy.
- **Hai mô hình khác họ, lượng tử hóa 4-bit.** Không tách được ảnh hưởng của kích thước.
- **Khác hạ tầng với Claude.** Claude chạy qua API, mô hình nhỏ chạy cục bộ. So sánh giữa hai nhóm là
  mô tả, không phải quan hệ nhân quả.
- **Danh sách hàm cần thiết do người viết.** Danh sách có thể thiếu hàm ở câu nhiều tầng, nên số câu
  "đủ code" ở mục 6.4 là cận dưới.

**Việc tiếp theo, theo thứ tự ưu tiên**

1. Chạy thêm một cấu hình cho phép suy luận từng bước (đặt tên riêng, ghi là thăm dò) để biết mức trần
   thấp đến từ cách trả lời hay từ năng lực.
2. Chạy lại tám điều kiện của 9b với giới hạn 2048 token như kế hoạch đã đề xuất.
3. Chạy qwen2.5-coder:14b (cấu hình đã có sẵn) để có hai kích thước cùng họ trên repository thật.
4. Lặp mỗi điều kiện ít nhất hai lần để đo dao động, như hướng phát triển của paper.

---

## 11. Chi tiết kiểm định theo kế hoạch đăng ký trước

RUNPLAN viết theo bản khung paper cũ nên còn gọi HL1 là "giả thuyết quy mô". Bản paper mới đã bác bỏ
giả thuyết hiệu ứng vị trí đổi theo quy mô, nên báo cáo này không dùng nhãn đó.

| Giả thuyết | Tiêu chí ghi trước | Kết quả | Trạng thái |
|---|---|---|---|
| HL1 | Cả repository: độ chính xác ≤ 85% và cận trên KTC < 95% | 7b 14,1% [7,6; 24,6]; 9b 25,0% [16,0; 36,8] | Đạt |
| HL2 | BM25 − cắt ≥ 10 điểm và p < 0,05 ở 4K và 8K, hiệu chỉnh Holm trong mỗi mô hình | 7b: +12,5 (10:2, p = 0,039, Holm 0,077), +9,4 (7:1, p = 0,070, Holm 0,077). 9b: +7,8 (9:4, p = 0,27), +14,1 (12:3, p = 0,035, Holm 0,070) | Không đạt sau hiệu chỉnh; chiều nhất quán |
| HL3 | Code cần thiết − cả repository, báo cáo kèm KTC | 7b +23,4 [10,9; 35,9]; 9b +17,2 [6,2; 28,1] | Đạt (KTC loại 0) |
| HL4 | 9b ≥ 7b ở đa số điều kiện | 23 hơn / 1 kém / 0 hòa | Đạt về mô tả; không tách được họ và kích thước |
| HL5 (thăm dò) | So tỉ lệ nhầm sang đáp án mồi ở điều kiện cả repository | Nhầm mồi: 7b 6,2%, 9b 4,7%. Còn lại là đoán sai khi đủ code | Mô hình nhỏ ít bị mồi đánh lừa; lỗi chủ yếu là dùng sai code |

Ghi chú:

- "10:2" nghĩa là 10 câu chỉ BM25 đúng, 2 câu chỉ cắt đúng. McNemar chính xác chỉ dùng các câu bất đồng.
- HL3 dùng "code cần thiết" như RUNPLAN đã ghi. Theo paper, tham chiếu của S3 là "code cần thiết theo
  vết chạy"; tính theo cách đó (sau khi xem dữ liệu) cho 7b +21,9 [9,4; 34,4] và 9b +15,6 [4,7; 28,1].
- Tỉ lệ giữ lại tính so với "code cần thiết theo vết chạy", theo quy ước của paper.
- Mọi phân tích ở mục 6.4, 6.5 (đoạn cuối), 6.6 là thăm dò hoặc sau khi xem dữ liệu, không phải ghi trước.

---

## 12. Tái lập

```bash
# trên server GPU (chi tiết: SERVER_SETUP.md)
bash run_queue.sh
# tính lại mọi bảng và hình từ log thô
python3 analysis/analyze.py && python3 analysis/figures.py
```

Kiểm tra nhanh không cần GPU:

```bash
cd ccbench
python3 -m unittest discover -s tests       # 26 test
python3 -m ccbench build-dataset --check    # dữ liệu phải khớp
```

Log thô: `ccbench/results/local_*/results.jsonl` (câu trả lời gốc, điểm, cấu hình, mã commit). Kết quả
phân tích: `analysis/output/` (SUMMARY.md, cells.csv, decomposition.csv, mcnemar.csv, summary.json).

---

## Phụ lục A. Thuật ngữ

| Trong báo cáo | Tên trong paper / code | Nghĩa |
|---|---|---|
| Khả dụng | a, availability | Code cần thiết có nằm trong prompt không |
| Sử dụng | u, use | Khi có đủ code, mô hình có dùng được không |
| Code cần thiết | oracle, E0 | Các hàm người viết benchmark đánh dấu là cần để trả lời |
| Code cần thiết theo vết chạy | oracle theo vết, oracle_trace, E0′ | Như trên, cộng mọi hàm thực sự được gọi khi chạy code. Điều kiện tham chiếu |
| Cả repository | full (không cắt), E2 | Toàn bộ code của frostline |
| Cắt repository | full@2000…16000 | Toàn bộ code theo thứ tự tệp, cắt khi hết giới hạn |
| Tỉ lệ giữ lại | R | Trong số câu đúng ở tham chiếu, bao nhiêu câu vẫn đúng |
| Độ chính xác khi đủ code | u | Độ chính xác trên các câu mà prompt chứa đủ hàm cần thiết |
| Độ chính xác khi thiếu code | g | Độ chính xác trên các câu thiếu hàm cần thiết |
| Điểm | đ.p.t. | Điểm phần trăm: 14% lên 25% là tăng 11 điểm |
| KTC | CI | Khoảng tin cậy 95% |
| Ghi trước / thăm dò / sau khi xem dữ liệu | GT / TD / PH | Mức độ phân tích được định ra trước khi chạy |
| Hiệu chỉnh Holm | Holm | Điều chỉnh p khi làm nhiều phép thử cùng lúc, để tránh "may mắn" có ý nghĩa |
| Cắt câu trả lời | V7, done_reason = length | Câu trả lời dừng vì hết 1024 token |

## Phụ lục B. Lịch sử chỉnh sửa

- **17/11/2026.** Bản đầu, ngay sau khi chạy.
- **23/11/2026.** Căn phân tích theo giao thức của paper: lượt lỗi tính là sai (mẫu số luôn là 64); xếp
  câu trả lời vào bốn loại; tỉ lệ giữ lại tính so với code cần thiết theo vết chạy; hiệu chỉnh Holm cho
  HL2 (kết luận đổi từ "tái lập một phần" thành "không đạt sau hiệu chỉnh"); thêm phân tách theo đủ /
  thiếu code; liệt kê và phân tích độ nhạy cho các câu bị cắt; kiểm tra cắt prompt bằng số token thật.
- **24/11/2026.** Viết lại toàn bộ cho dễ đọc; bổ sung các phần repo là gì, bối cảnh paper, phần đóng
  góp vào paper, quá trình thực hiện và ý nghĩa. Số liệu không đổi so với bản 23/11.
- **26/12/2026.** Đưa log gốc (`logs/`) lên repo và thêm nhật ký chạy. Số liệu không đổi.
