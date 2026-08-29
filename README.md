# Lab 27 — Churn Risk Agent with Human-in-the-Loop (HITL)

## Yêu cầu và cài đặt

- Python 3.10+.
- Không cần API key: lab dùng deterministic mock agent.

```powershell
pip install -r requirements.txt
```

## Chạy LangGraph workflow

Chạy một customer high-risk mẫu. Lệnh in `GraphState` đang pending để chứng minh state
được checkpoint trước `execute_high_risk_action`:

```powershell
python run_workflow.py
```

## Chạy Streamlit UI

```powershell
streamlit run app.py
```

Nhập Customer ID, TOI và churn probability, rồi chọn **Assess customer**. Với action
pending, nhập reviewer ID và chọn một trong ba quyết định:

- **Approve**: cập nhật `human_decision="approve"`, rồi thực thi action.
- **Reject**: cập nhật `human_decision="reject"`, rồi abort action.
- **Edit**: sửa action trước khi resume; action đã sửa được audit với decision `"edit"`.

## Workflow

`graph.py` contains `GraphState`, the agent nodes, routing, and compilation. `models.py`
contains `AuditEntry`; `app.py` contains the Streamlit approval and resume UI.

`evaluate_customer` mock-evaluates Total Operating Income (TOI) and churn probability,
then proposes either `send_email` or `increase_credit_limit`. `route_action` applies the
hard policy that `increase_credit_limit` always requires review; otherwise, only a
low-risk action with confidence of at least **0.85** is auto-executed.

- Safe, high-confidence actions are automatically executed.
- High-risk actions pause before `execute_high_risk_action`.
- The Streamlit reviewer can approve, reject, or edit the proposal, then resume the same
  LangGraph thread.
- Every completed action is appended to `audit_log.json` as an `AuditEntry`.

## Audit log

Audit trail được lưu cục bộ tại `audit_log.json`, dưới dạng JSON list. Mỗi entry có
`timestamp`, `agent_id`, `action`, `confidence`, `reviewer_id` và `decision`. Logic đọc
history hiện có, append `AuditEntry` mới, sau đó ghi lại list nên không làm mất audit cũ.

## Tự kiểm tra kết quả

Chạy bộ self-check:

```powershell
python -m unittest -v test_workflow.py
```

Các test kiểm tra state còn nguyên sau interrupt, output của agent có đủ action / confidence /
reasoning, hard rule ở confidence `0.99`, auto-execute ở `0.92`, escalation ở `0.82`, và
ba quyết định approve / reject / edit đều append vào audit log. Test sử dụng audit file tạm,
không thay đổi `audit_log.json` thật.

Để kiểm tra thủ công, chạy `streamlit run app.py`, chọn churn probability `0.90` để thấy
`increase_credit_limit` bị dừng chờ reviewer; chọn `0.20` để thấy `send_email` tự thực thi;
và chọn `0.50` để xem action confidence thấp được escalate. Sau mỗi review, mở
`audit_log.json` để xác nhận entry mới được append.

## Lỗi thường gặp

| Triệu chứng | Cách kiểm tra / khắc phục |
| --- | --- |
| Mất state sau interrupt | Compile bằng `checkpointer=MemorySaver()` và dùng đúng cùng `thread_id`. |
| High-risk action chạy trước review | Đảm bảo `interrupt_before=["execute_high_risk_action"]`. |
| Credit limit bị auto-execute | Trong `route_action`, kiểm tra mọi biến thể `increase_credit_limit` trước confidence threshold. |
| Bấm UI nhưng graph không tiếp tục | Gọi `graph.update_state(config, update)` rồi `graph.invoke(None, config=config)`. |
| Không lấy được pending state | Dùng `graph.get_state(config)` với config của lần invoke ban đầu. |
| Audit log bị mất lịch sử | Đọc JSON list hiện có, append `AuditEntry`, rồi ghi lại toàn bộ list; không ghi đè bằng một object. |

## Nộp bài

Repository GitHub đã cấu hình: [HoangKhoi1005/Day27-HITL](https://github.com/HoangKhoi1005/Day27-HITL).

Trước khi nộp, chạy self-check và kiểm tra `git status`. `.gitignore` loại trừ `.env` và
Python bytecode; không commit API key, access token, password hoặc private key.
