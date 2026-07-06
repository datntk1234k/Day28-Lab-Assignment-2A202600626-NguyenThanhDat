# Lab 28 — Câu Hỏi Nộp Bài (Submission Questions)

**Họ tên:** Nguyễn Thành Đạt
**MSSV:** 2A202600626

Dưới đây là phần trả lời cho 5 câu hỏi yêu cầu trong file `SUBMISSION.md`, dựa trên kiến trúc đã được triển khai và tối ưu trong quá trình làm lab:

### 1. Phân tích các trade-offs trong thiết kế kiến trúc AI platform của bạn. Bạn đã cân bằng giữa performance, reliability, và maintainability như thế nào?
- **Performance vs. Cost**: Kiến trúc sử dụng mô hình Hybrid (Local + Kaggle GPU). Thay vì thuê cloud GPU đắt đỏ, hệ thống dùng Kaggle T4 GPU miễn phí để host vLLM thông qua ngrok tunnel. *Trade-off*: Chịu thêm network latency từ ngrok (~500-800ms) đổi lại chi phí host LLM bằng $0.
- **Reliability vs. Complexity**: Đã implement các cơ chế fallback (như sinh random embeddings khi mất kết nối Kaggle) và xử lý lỗi tại API Gateway. *Trade-off*: Code logic dài hơn một chút (ví dụ thêm Pydantic, try-except) nhưng tránh được việc sập toàn bộ hệ thống (Cascading Failures).
- **Maintainability**: Các components được tách bạch rõ ràng thông qua Docker Compose (9 microservices độc lập). Dễ dàng update từng phần mà không ảnh hưởng toàn hệ thống.

### 2. Trong kiến trúc hybrid (Local + Kaggle), bạn xử lý ngắt kết nối giữa local và Kaggle như thế nào? Có cơ chế fallback không?
Hệ thống **CÓ** cơ chế fallback mạnh mẽ, được code trực tiếp trong API Gateway (`main.py`) và Embed script (`05_embed_to_qdrant.py`):
- **Đối với LLM (vLLM)**: API Gateway bọc lệnh gọi `httpx.AsyncClient` trong khối `try...except` với `timeout=30`. Nếu Kaggle ngắt kết nối hoặc `VLLM_URL` chưa cấu hình, API trả về response fallback gracefully (vd: `[Fallback] vLLM not configured...`) với mã `model: "fallback-local"` thay vì báo lỗi HTTP 500.
- **Đối với Embeddings**: Hàm `get_embeddings()` gọi Kaggle API với `timeout=10`. Nếu fail, hệ thống tự động fallback sang sinh ra danh sách *random vectors* `[random.uniform(-1, 1)]` để pipeline dữ liệu vẫn có thể tiếp tục chạy nội bộ.

### 3. Giải thích cách event-driven architecture với Kafka giúp decouple các components trong AI platform của bạn.
Kafka đóng vai trò làm trung tâm Message Broker, giúp hệ thống lỏng lẻo (decoupled):
- **Producer (Data Ingestion)**: Script `01_ingest_to_kafka.py` chỉ cần đẩy raw data vào topic `data.raw`. Nó không cần biết data sẽ được lưu ở đâu hay xử lý ra sao.
- **Consumer (Prefect Flow)**: Pipeline Prefect sẽ kéo (pull) data từ Kafka lưu vào Delta Lake theo batch.
- **Lợi ích**: Nếu Prefect/Delta Lake bị down, data không bị mất mà vẫn nằm an toàn trên Kafka. Đồng thời, hệ thống có thể chịu được lượng tải đột biến (load spikes) do Kafka đóng vai trò như một bộ đệm (buffer) cực lớn.

### 4. Bạn đã implement observability như thế nào? Logs, metrics, và traces được thu thập và visualized ra sao?
- **Metrics (Prometheus & Grafana)**: API Gateway được gắn `prometheus-fastapi-instrumentator`. Prometheus (port 9090) scrape các metrics như lượng requests (throughput), error rates, và latency. Grafana (port 3000) lấy data từ Prometheus để visualize thành các biểu đồ trực quan.
- **Traces (LangSmith)**: Các module LangChain được tự động tracing qua biến môi trường `LANGCHAIN_API_KEY` và `LANGCHAIN_PROJECT`. Traces ghi lại cụ thể input/output của từng bước LLM chain, số lượng tokens tiêu thụ, và độ trễ của mỗi node.
- **Health Checks**: Script `production_readiness_check.py` query trực tiếp các `/health` endpoints của mọi dịch vụ.

### 5. Nếu một service trong stack (ví dụ: Qdrant hoặc Kafka) bị crash, hệ thống của bạn sẽ xử lý như thế nào? Có graceful degradation không?
Hệ thống có cấu hình **Graceful Degradation** (suy thoái nhẹ):
- **Vector Store (Qdrant) crash**: Trong API Gateway, bước gọi vector search được đưa vào `try...except`. Nếu Qdrant sập, biến `context` được gán bằng `[]` (rỗng). LLM vẫn tiếp tục trả lời câu hỏi của user dựa trên kiến thức gốc của model thay vì văng lỗi toàn bộ luồng chat.
- **Container crash tự động phục hồi**: Trong `docker-compose.yml`, các service quan trọng như `prefect-worker` được cấu hình `restart: on-failure`. Nếu có lỗi race condition lúc startup (như Prefect Orion chưa kịp lên), worker sẽ tự động restart và kết nối lại sau `sleep 15`.
