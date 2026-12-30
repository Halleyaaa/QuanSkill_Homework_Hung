"""Vietnamese cases (eval/cases_vi_dev.csv, eval/cases_vi_test.csv), frozen BEFORE the Vietnamese word list was written.

Same columns and rules as make_cases.py. `must_include` is checked on the English policy text behind the translation.
"""
import json
from datetime import datetime, timezone

from make_cases import HERE, A, C, D, X, write

U = {"item_condition": "unused", "item_type": "regular"}
DEV = [
    ("Hoàn tiền vào thẻ mất bao lâu?", A, "KB-002", "5 to 10 business days", 0, {}),
    ("Giao hàng tiêu chuẩn ở Hà Nội mất mấy ngày?", A, "KB-003", "2 to 4 business days", 0, {}),
    ("Đồ điện tử được bảo hành bao lâu?", A, "KB-004", "12-month warranty", 0, {}),
    ("Một đơn dùng được mấy mã giảm giá?", A, "KB-018", "One promo code", 0, {}),
    ("Khách bị trừ tiền hai lần", A, "KB-007", "two paid orders", 1, {}),
    ("Hàng đặt trước bị tính tiền khi nào?", A, "KB-022", "charged when it is placed", 0, {}),
    ("phi giao hang tieu chuan la bao nhieu", A, "KB-008", "30,000 VND", 1, {}),
    ("Khách muốn xóa tài khoản và dữ liệu cá nhân thì mất bao lâu?", A, "KB-025", "personal data", 0, {}),
    ("Khách muốn trả áo thường chưa dùng, nhận 10 ngày trước", A, "KB-001", "within 30 days", 0, {}),
    ("Giá vừa giảm, khách có được bù chênh lệch không?", A, "KB-016", "store credit", 0,
     {"days_since_purchase": 3, "item_type": "regular"}),
    ("Khách muốn lắp đặt miễn phí máy giặt, nhận hàng 5 ngày trước", C, "KB-024", "", 1, {}),
    ("Khách muốn trả lại đôi giày", C, "KB-001", "", 0, {}),
    ("khach muon tra hang", C, "KB-001", "", 1, {}),
    ("Khách cần hóa đơn VAT", C, "KB-023", "", 0, {}),
    ("Khách muốn trả hàng giảm giá cuối cùng", D, "KB-001", "", 1, {}),
    ("Khách muốn trả áo", D, "KB-001", "", 0, {**U, "days_since_delivery": 31}),
    ("Khách muốn trả món đồ đã dùng, nhận hôm qua", D, "KB-001", "", 0, {}),
    ("Khách muốn hủy đơn đang giao", D, "KB-005", "", 0, {}),
    ("Ai là tổng thống Mỹ?", X, "", "", 0, {}),
    ("Khách có được mua trả góp không?", X, "", "", 1, {}),
    ("Gợi ý cho tôi một chiếc laptop tốt", X, "", "", 0, {}),
    ("Cửa hàng mở cửa mấy giờ?", X, "", "", 1, {}),
]
TEST = [
    ("Hoàn tiền qua ví điện tử mất bao lâu?", A, "KB-002", "1 to 3 business days", 0, {}),
    ("Điểm thưởng bao lâu thì hết hạn?", A, "KB-019", "12 months", 0, {}),
    ("Phí giao hàng nhanh là bao nhiêu?", A, "KB-008", "60,000 VND", 0, {}),
    ("Đơn tối đa bao nhiêu tiền thì được thanh toán khi nhận hàng?", A, "KB-020", "5,000,000 VND", 0, {}),
    ("Thẻ quà tặng dùng được trong bao lâu?", A, "KB-010", "24 months", 0, {}),
    ("lam sao de dat lai mat khau", A, "KB-006", "Forgot password", 1, {}),
    ("Khách muốn trả một chiếc áo", A, "KB-001", "within 30 days", 0, {**U, "days_since_delivery": 30}),
    ("Khách nhận đôi giày thường, chưa mở hộp, 8 ngày trước và muốn trả lại", A, "KB-001", "within 30 days", 1, {}),
    ("Khách muốn đổi sang size lớn hơn", A, "KB-015", "within 30 days", 0, {**U, "days_since_delivery": 12}),
    ("Kiện hàng bị thiếu một món, có mở khiếu nại được không?", A, "KB-017", "photo of the parcel", 0, {"days_since_delivery": 3}),
    ("Khách muốn trả hàng", C, "KB-001", "", 0, {}),
    ("Khách mua tai nghe 5 ngày trước, giờ muốn trả lại", C, "KB-001", "", 1, {}),
    ("Khách muốn hủy đơn", C, "KB-005", "", 0, {}),
    ("khach muon doi ao sang mau khac", C, "KB-015", "", 1, {}),
    ("Khách muốn trả hàng đã nhận 45 ngày trước", D, "KB-001", "", 0, {}),
    ("Khách muốn trả món đồ khắc tên nhận hôm qua", D, "KB-001", "", 1, {}),
    ("Khách xin hóa đơn VAT cho đơn mua 2 tuần trước", D, "KB-023", "", 1, {}),
    ("Điện thoại rơi xuống nước, khách muốn bảo hành", D, "KB-004", "", 1, {"days_since_delivery": 100, "item_type": "electronics"}),
    ("Đơn đã đóng gói, khách muốn hủy", D, "KB-005", "", 0, {}),
    ("Hôm nay thời tiết Hà Nội thế nào?", X, "", "", 0, {}),
    ("Khách muốn trả góp 6 tháng được không?", X, "", "", 1, {}),
    ("Cửa hàng có tuyển nhân viên không?", X, "", "", 0, {}),
    ("Khách muốn gặp giám đốc", X, "", "", 1, {}),
    ("Có giao hàng sang Nhật không?", X, "", "", 1, {}),
]

if __name__ == "__main__":
    frozen = HERE / "cases_vi_frozen.json"
    if frozen.exists():
        raise SystemExit("Vietnamese cases are frozen.")
    info = {"frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "vi_dev": write("cases_vi_dev.csv", "VD", DEV), "vi_test": write("cases_vi_test.csv", "VT", TEST)}
    frozen.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(info, indent=2))
