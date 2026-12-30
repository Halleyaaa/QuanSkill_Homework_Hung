"""Build data/policies_vi.json: a Vietnamese translation for every policy sentence, title, exception and condition.

The English text stays the official policy. Run after build_policies.py:  python data/build_policies_vi.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"])")
# kb_id: (title, sentences in policy order, exceptions in policy order)
VI = {
"KB-001": ("Chính sách trả hàng", [
    "Khách có thể trả hầu hết sản phẩm trong vòng 30 ngày kể từ khi nhận hàng.",
    "Sản phẩm phải chưa sử dụng và còn nguyên bao bì gốc.",
    "Hàng xả kho (final sale), thẻ quà tặng và sản phẩm làm theo yêu cầu riêng không được trả.",
    "Để trả hàng, khách mở trang đơn hàng, chọn \"Return item\" và in nhãn gửi hàng trả trước.",
    "Trả hàng miễn phí với đơn giao trong Việt Nam.",
    "Sau khi kiện hàng về đến kho, việc kiểm tra mất tối đa 3 ngày làm việc.",
    "Nếu hàng bị hư hỏng khi nhận, khách cần gửi ảnh trong vòng 48 giờ kể từ khi nhận để nhân viên tạo yêu cầu xử lý hàng hư hỏng thay vì trả hàng thông thường."],
   ["Hàng xả kho (final sale), thẻ quà tặng và sản phẩm làm theo yêu cầu riêng không được trả.",
    "Hàng hư hỏng khi nhận: cần có ảnh trong vòng 48 giờ kể từ khi nhận (yêu cầu xử lý hàng hư hỏng, không phải trả hàng)."]),
"KB-002": ("Thời gian hoàn tiền", [
    "Tiền được hoàn sau khi hàng trả lại qua bước kiểm tra.",
    "Hoàn tiền vào thẻ mất 5 đến 10 ngày làm việc, tùy ngân hàng.",
    "Hoàn tiền vào ví điện tử mất 1 đến 3 ngày làm việc.",
    "Hoàn tiền bằng tín dụng cửa hàng có hiệu lực ngay sau khi được duyệt.",
    "Nhân viên có thể xem trạng thái hoàn tiền trên trang đơn hàng.",
    "Nếu khoản hoàn tiền đã được duyệt hơn 10 ngày làm việc mà khách vẫn chưa nhận được, hãy chuyển cho bộ phận Finance Ops kèm mã đơn hàng.",
    "Nhân viên không bao giờ được hỏi khách thông tin thẻ đầy đủ."],
   ["Đã duyệt hơn 10 ngày làm việc mà chưa nhận được tiền: chuyển cho Finance Ops."]),
"KB-003": ("Thời gian giao hàng", [
    "Giao hàng tiêu chuẩn mất 2 đến 4 ngày làm việc ở Hà Nội và TP. Hồ Chí Minh, 3 đến 6 ngày làm việc ở các tỉnh khác.",
    "Giao hàng nhanh mất 1 đến 2 ngày làm việc ở các thành phố lớn.",
    "Đơn đặt sau 15:00 được xử lý vào ngày làm việc tiếp theo.",
    "Ngày lễ không tính là ngày làm việc.",
    "Mã vận đơn được gửi qua email khi kiện hàng rời kho.",
    "Nếu kiện hàng không di chuyển quá 3 ngày làm việc, nhân viên mở yêu cầu tra soát với đơn vị vận chuyển từ trang đơn hàng."],
   ["Đơn đặt sau 15:00 được xử lý vào ngày làm việc tiếp theo.",
    "Kiện hàng không di chuyển quá 3 ngày làm việc: mở yêu cầu tra soát với đơn vị vận chuyển."]),
"KB-004": ("Bảo hành", [
    "Đồ điện tử do ShopNova bán được bảo hành 12 tháng kể từ ngày giao hàng.",
    "Bảo hành áp dụng cho lỗi sản xuất.",
    "Bảo hành không áp dụng cho hư hỏng do tai nạn, do nước hoặc hao mòn thông thường.",
    "Để yêu cầu bảo hành, khách cung cấp mã đơn hàng, mô tả ngắn về lỗi và ảnh hoặc video.",
    "Nhân viên tạo hồ sơ bảo hành.",
    "Trung tâm sửa chữa trả lời trong vòng 5 ngày làm việc với quyết định sửa, đổi hoặc hoàn tiền."],
   ["Không bảo hành hư hỏng do tai nạn, do nước và hao mòn thông thường."]),
"KB-005": ("Thay đổi hoặc hủy đơn hàng", [
    "Đơn hàng có thể được thay đổi hoặc hủy miễn phí cho đến khi được đóng gói.",
    "Trang đơn hàng hiện trạng thái \"Packing\" khi không còn thay đổi hoặc hủy được nữa.",
    "Đổi địa chỉ sau khi đóng gói cần yêu cầu đơn vị vận chuyển chuyển hướng và không được đảm bảo.",
    "Nếu không hủy được đơn, khách có thể từ chối nhận hàng hoặc trả hàng theo quy trình thông thường sau khi nhận."],
   ["Sau khi đóng gói, việc đổi địa chỉ cần đơn vị vận chuyển chuyển hướng và không được đảm bảo."]),
"KB-006": ("Truy cập tài khoản và đặt lại mật khẩu", [
    "Khách đặt lại mật khẩu bằng liên kết \"Forgot password\" ở trang đăng nhập.",
    "Liên kết đặt lại có hiệu lực trong 30 phút.",
    "Nếu khách không còn truy cập được email đã đăng ký, nhân viên phải xác minh tài khoản bằng mã đơn hàng gần nhất và mã bưu chính giao hàng trước khi đổi email.",
    "Nhân viên không bao giờ gửi mật khẩu và không bao giờ hỏi mã dùng một lần (OTP)."],
   ["Không truy cập được email đã đăng ký: xác minh mã đơn hàng gần nhất và mã bưu chính trước."]),
"KB-007": ("Lỗi thanh toán và trừ tiền hai lần", [
    "Thanh toán thất bại không tạo ra đơn hàng.",
    "Sao kê của khách có thể hiện một khoản tạm giữ, ngân hàng sẽ nhả khoản này trong vòng 7 ngày làm việc.",
    "Nếu khách báo bị trừ tiền hai lần, nhân viên kiểm tra trên trang đơn hàng xem có hai đơn đã thanh toán không.",
    "Nếu chỉ có một đơn, khoản thứ hai là tiền tạm giữ.",
    "Nếu có hai đơn đã thanh toán, nhân viên hủy đơn trùng và áp dụng thời gian hoàn tiền trong KB-002.",
    "Không bao giờ yêu cầu khách gửi số thẻ qua chat hoặc email."],
   ["Có hai đơn đã thanh toán: hủy đơn trùng, sau đó áp dụng thời gian hoàn tiền trong KB-002."]),
"KB-008": ("Phí giao hàng", [
    "Giao hàng tiêu chuẩn miễn phí cho đơn trên 500.000 VND.",
    "Dưới mức đó, phí tiêu chuẩn là 30.000 VND.",
    "Giao hàng nhanh có phí 60.000 VND cho mọi đơn.",
    "Phí giao hàng chỉ được hoàn khi trả lại toàn bộ đơn do lỗi của ShopNova, ví dụ giao sai hoặc hàng hư hỏng."],
   ["Phí giao hàng chỉ được hoàn khi trả lại toàn bộ đơn do lỗi của ShopNova."]),
"KB-010": ("Thẻ quà tặng", [
    "Thẻ quà tặng có hạn 24 tháng kể từ ngày mua và dùng được cho mọi sản phẩm trên ShopNova.",
    "Thẻ không đổi được thành tiền mặt và không được trả lại.",
    "Nếu mất mã thẻ quà tặng, có thể gửi lại mã đến email người mua từ trang đơn hàng."],
   ["Thẻ không đổi được thành tiền mặt và không được trả lại."]),
"KB-015": ("Đổi size hoặc màu", [
    "Khách có thể đổi sang size hoặc màu khác trong vòng 30 ngày kể từ khi nhận hàng.",
    "Sản phẩm phải chưa sử dụng và còn nguyên bao bì gốc.",
    "Mỗi sản phẩm chỉ được đổi một lần.",
    "Hàng xả kho (final sale), thẻ quà tặng và sản phẩm làm theo yêu cầu riêng không được đổi.",
    "Nếu size hoặc màu mới đã hết hàng, nhân viên đề nghị trả hàng theo quy trình thông thường."],
   ["Hàng xả kho (final sale), thẻ quà tặng và sản phẩm làm theo yêu cầu riêng không được đổi.",
    "Hết hàng: đề nghị trả hàng theo quy trình thông thường."]),
"KB-016": ("Bù chênh lệch giá", [
    "Nếu ShopNova giảm giá sản phẩm trong vòng 7 ngày kể từ khi mua, khách có thể yêu cầu hoàn phần chênh lệch bằng tín dụng cửa hàng.",
    "Nhân viên so sánh giá đã trả với giá hiện tại trên trang sản phẩm.",
    "Hàng xả kho (final sale) và thẻ quà tặng không được bù chênh lệch giá.",
    "Không áp dụng theo giá của cửa hàng khác."],
   ["Hàng xả kho (final sale) và thẻ quà tặng không được áp dụng.", "Không áp dụng theo giá của cửa hàng khác."]),
"KB-017": ("Thiếu hàng hoặc giao sai hàng", [
    "Nếu kiện hàng bị thiếu hoặc giao sai sản phẩm, khách báo trong vòng 7 ngày kể từ khi nhận, kèm ảnh kiện hàng và phiếu đóng gói.",
    "Nhân viên mở hồ sơ thiếu hàng và ShopNova gửi đúng sản phẩm miễn phí.",
    "Báo sau 7 ngày cần trưởng nhóm quyết định.",
    "Khách giữ sản phẩm giao sai cho đến khi đơn vị vận chuyển đến lấy."],
   ["Báo sau 7 ngày cần trưởng nhóm quyết định."]),
"KB-018": ("Mã giảm giá", [
    "Mỗi đơn hàng dùng được một mã giảm giá.",
    "Mã được nhập ở bước thanh toán và không thể thêm sau khi đã đặt đơn.",
    "Mã giảm giá không áp dụng cho thẻ quà tặng hoặc hàng xả kho (final sale).",
    "Nhân viên không thể tạo hoặc phát mã giảm giá."],
   ["Không áp dụng cho thẻ quà tặng hoặc hàng xả kho (final sale).", "Nhân viên không thể tạo hoặc phát mã."]),
"KB-019": ("Điểm thưởng", [
    "Thành viên được 1 điểm thưởng cho mỗi 10.000 VND chi tiêu.",
    "Điểm được cộng sau khi giao hàng 7 ngày và hết hạn sau 12 tháng kể từ khi được cộng.",
    "Phí giao hàng và thẻ quà tặng không được tích điểm.",
    "Điểm không đổi được thành tiền mặt và không chuyển được sang tài khoản khác."],
   ["Phí giao hàng và thẻ quà tặng không được tích điểm.", "Điểm không đổi được thành tiền mặt và không chuyển nhượng được."]),
"KB-020": ("Thanh toán khi nhận hàng (COD)", [
    "Thanh toán khi nhận hàng áp dụng cho đơn đến 5.000.000 VND trong Việt Nam.",
    "Khách trả tiền mặt cho đơn vị vận chuyển khi kiện hàng đến.",
    "Thẻ quà tặng và sản phẩm làm theo yêu cầu riêng phải thanh toán trực tuyến.",
    "Sau hai lần từ chối nhận đơn COD, tài khoản chỉ được thanh toán trực tuyến."],
   ["Thẻ quà tặng và sản phẩm làm theo yêu cầu riêng phải thanh toán trực tuyến.",
    "Sau hai lần từ chối nhận hàng, tài khoản chỉ được thanh toán trực tuyến."]),
"KB-021": ("Giao hàng không thành công", [
    "Đơn vị vận chuyển thử giao kiện hàng 3 lần.",
    "Sau lần thứ ba không thành công, kiện hàng được giữ ở bưu cục địa phương 5 ngày làm việc để khách đến nhận.",
    "Nếu không ai đến nhận, kiện hàng quay về kho và đơn được hoàn tiền, trừ phí giao hàng."],
   ["Không đến nhận: đơn được hoàn tiền, trừ phí giao hàng."]),
"KB-022": ("Hàng đặt trước", [
    "Đơn đặt trước được tính tiền ngay khi đặt.",
    "Ngày phát hành trên trang sản phẩm chỉ là dự kiến và có thể thay đổi.",
    "Nếu ngày phát hành dời quá 14 ngày, khách có thể chọn chờ hoặc được hoàn tiền đầy đủ."],
   ["Ngày phát hành dời quá 14 ngày: khách có thể chờ hoặc được hoàn tiền đầy đủ."]),
"KB-023": ("Hóa đơn VAT", [
    "Khách có thể yêu cầu hóa đơn VAT trong vòng 7 ngày kể từ khi mua.",
    "Khách cung cấp tên công ty, mã số thuế và mã đơn hàng; hóa đơn được gửi qua email trong vòng 2 ngày làm việc.",
    "Hóa đơn đã xuất không thể thay đổi.",
    "Yêu cầu sau 7 ngày cần Finance Ops quyết định."],
   ["Hóa đơn đã xuất không thể thay đổi.", "Yêu cầu sau 7 ngày cần Finance Ops quyết định."]),
"KB-024": ("Lắp đặt thiết bị", [
    "Lắp đặt miễn phí cho thiết bị gia dụng lớn nếu khách đặt lịch trong vòng 14 ngày kể từ khi nhận hàng.",
    "Kỹ thuật viên gọi cho khách một ngày trước khi đến.",
    "Không bao gồm treo tường, đấu nối gas và mang thiết bị cũ đi."],
   ["Không bao gồm treo tường, đấu nối gas và mang thiết bị cũ đi."]),
"KB-025": ("Xóa dữ liệu cá nhân", [
    "Khách có thể yêu cầu ShopNova xóa tài khoản và dữ liệu cá nhân.",
    "Nhân viên xác minh tài khoản và chuyển yêu cầu cho Privacy Team, bộ phận này hoàn tất trong vòng 30 ngày.",
    "Tài khoản còn đơn chưa thanh toán hoặc hồ sơ bảo hành đang mở chỉ được xóa sau khi hồ sơ đó đóng.",
    "Hóa đơn được lưu trong thời gian pháp luật yêu cầu."],
   ["Còn đơn chưa thanh toán hoặc hồ sơ bảo hành đang mở: chỉ xóa sau khi hồ sơ đó đóng.",
    "Hóa đơn được lưu trong thời gian pháp luật yêu cầu."]),
}
CONDITIONS = {
    "reported within 48 hours of delivery": "báo trong vòng 48 giờ kể từ khi nhận hàng",
    "within 30 days of delivery": "trong vòng 30 ngày kể từ khi nhận hàng",
    "unused and in original packaging": "chưa sử dụng, còn nguyên bao bì gốc",
    "not final-sale, gift card or personalised": "không phải hàng xả kho, thẻ quà tặng hay hàng làm theo yêu cầu",
    "within 12 months of delivery": "trong vòng 12 tháng kể từ khi nhận hàng",
    "not accidental or water damage": "không hư hỏng do tai nạn hoặc do nước",
    "electronics": "là đồ điện tử", "order not packed yet": "đơn chưa đóng gói",
    "within 7 days of purchase": "trong vòng 7 ngày kể từ khi mua",
    "not final-sale or gift card": "không phải hàng xả kho hay thẻ quà tặng",
    "reported within 7 days of delivery": "báo trong vòng 7 ngày kể từ khi nhận hàng",
    "booked within 14 days of delivery": "đặt lịch trong vòng 14 ngày kể từ khi nhận hàng",
    "large appliance": "là thiết bị gia dụng lớn"}
ACTIONS = {"damage claim": "xử lý hàng hư hỏng", "return": "trả hàng", "warranty claim": "bảo hành",
           "change or cancellation": "thay đổi hoặc hủy đơn", "exchange": "đổi hàng", "price adjustment": "bù chênh lệch giá",
           "missing-item case": "xử lý thiếu hàng", "VAT invoice": "xuất hóa đơn VAT", "free installation": "lắp đặt miễn phí"}


def build():
    texts, titles = {}, {}
    for line in (ROOT / "data/knowledge_articles.jsonl").read_text(encoding="utf-8").splitlines():
        p = json.loads(line)
        title, sentences, exceptions = VI[p["kb_id"]]
        english = [s.strip() for para in p["body"].split("\n\n") for s in SPLIT.split(para.strip())]
        assert len(english) == len(sentences) and len(p["exceptions"]) == len(exceptions), p["kb_id"]
        titles[p["title"]] = title
        texts.update(zip(english, sentences))
        texts.update({e: v for e, v in zip(p["exceptions"], exceptions) if e not in texts})
        for d in p["decisions"]:
            assert d["action"] in ACTIONS and all(c["text"] in CONDITIONS for c in d["conditions"]), p["kb_id"]
    return {"titles": titles, "texts": texts, "conditions": CONDITIONS, "actions": ACTIONS}


if __name__ == "__main__":
    data = build()
    (ROOT / "data/policies_vi.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print({k: len(v) for k, v in data.items()})
