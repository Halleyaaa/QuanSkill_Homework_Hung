"""Vietnamese questions: turn them into the plain English the policy search already understands.

This is a word list with longest-match lookup, not a translation model: the result is a keyword-style sentence, for example
"Khách muốn trả áo, nhận 10 ngày trước" -> "customer wants return shirt , received 10 days ago".
The English search, conditions and safety rules then run unchanged. A word that is not in the list becomes a marker (zz...)
that matches nothing. Text without accents ("khach muon tra hang") is matched against the same list without accents.
"""
from __future__ import annotations

import re
import unicodedata

WORDS = """
khách hàng=customer|khách=customer|người mua=customer|tôi=customer|mình=customer|nhân viên=agent
muốn=wants|cần=wants|xin=asks|yêu cầu=asks|đòi=asks|hỏi=asks|đề nghị=asks|muốn biết=asks
có thể=can|có được=can|được không=can|được phép=allowed|có được phép=allowed
bao lâu=how long|mất bao lâu=how long|trong bao lâu=how long|mấy ngày=how long|bao nhiêu ngày=how long|mấy tháng=how long
khi nào=when|bao giờ=when|lúc nào=when|bao nhiêu tiền=how much|bao nhiêu=how much|mấy=how many|làm sao=how|làm thế nào=how|như thế nào=how|thế nào=how|cách=how
là gì=what|cái gì=what|gì=what|những gì=what|ở đâu=where|đâu=where|tại sao=why|vì sao=why|ai=who|nào=which|còn=what about
trả hàng=return item|trả lại hàng=return item|trả lại=return|hoàn trả=return|gửi trả=return|gửi lại=return|đổi trả=return|trả=return
trả góp=instalments|trả chậm=instalments|trả lời=reply|trả tiền=pay|trả trước=prepaid|trả phí=pay fee
hoàn tiền=refund|tiền hoàn=refund|hoàn lại tiền=refund|được hoàn=refund|thẻ=card|vào thẻ=card|ví điện tử=e-wallet|ví=e-wallet|tín dụng cửa hàng=store credit
đổi hàng=exchange item|đổi size=exchange size|đổi cỡ=exchange size|đổi màu=exchange colour|đổi sang=exchange|đổi lấy=exchange|đổi=exchange|size=size|cỡ=size|màu=colour|lớn hơn=bigger|nhỏ hơn=smaller|khác=another
thay đổi=change|đổi địa chỉ=change address|địa chỉ=address|đổi email=change email|đổi đơn=change order|sửa đơn=change order|đổi thành tiền mặt=convert cash|đổi ra tiền mặt=convert cash|tiền mặt=cash
hủy đơn hàng=cancel order|hủy đơn=cancel order|huỷ đơn=cancel order|hủy=cancel|huỷ=cancel|đơn hàng=order|đơn=order|đặt hàng=order|đặt đơn=order
chưa đóng gói=not packed|chưa được đóng gói=not packed|đã đóng gói=packed|đóng gói xong=packed|đang đóng gói=packing|đang giao=shipped|đã giao cho vận chuyển=shipped|đã gửi đi=shipped|đang vận chuyển=in transit
giao hàng=delivery|giao hàng nhanh=express delivery|giao nhanh=express delivery|hỏa tốc=express delivery|giao hàng tiêu chuẩn=standard delivery|giao tiêu chuẩn=standard delivery|vận chuyển=delivery|giao=delivery|phí giao hàng=shipping fee|phí vận chuyển=shipping fee|phí ship=shipping fee|phí=fee|miễn phí=free|tiêu chuẩn=standard|nhanh=express
giao hàng không thành công=failed delivery attempt|giao không thành công=failed delivery attempt|không có ai ở nhà=failed delivery attempt|bưu cục=depot|mã vận đơn=tracking number|theo dõi đơn=tracking number|trễ=late|muộn=late
nhận hàng=received|đã nhận=received|nhận được=received|nhận=received|được giao=delivered|đã mua=bought|mua=bought|mua hàng=bought
bảo hành=warranty|sửa chữa=repair|sửa=repair|lỗi=defective|bị lỗi=defective|hư=damaged|hỏng=damaged|bị hỏng=damaged|hư hỏng=damaged|vỡ=damaged|bị vỡ=damaged|bể=damaged|nứt=cracked|móp=damaged
rơi=dropped|làm rơi=dropped|rơi xuống nước=dropped water|vào nước=water|dính nước=water|ngấm nước=water|đổ nước=water|tai nạn=accident
chưa dùng=unused|chưa sử dụng=unused|chưa mặc=unused|chưa đi=unused|chưa mở=unopened|chưa mở hộp=unopened|chưa bóc=unopened|chưa khui=unopened|còn nguyên=unopened|còn nguyên seal=unopened|còn nguyên hộp=unopened|nguyên tem=unopened
đã dùng=used|đã sử dụng=used|đã qua sử dụng=used|đã mặc=worn|đã mở=opened|đã mở hộp=opened|đã bóc=opened|không còn mới=used
hàng xả kho=final sale|xả kho=final sale|xả hàng=final sale|giảm giá cuối cùng=final sale|hàng giảm giá cuối cùng=final sale|sale cuối cùng=final sale|final sale=final sale
thẻ quà tặng=gift card|thẻ quà=gift card|phiếu quà tặng=gift card|gift card=gift card|khắc tên=engraved|in tên=personalised|thêu tên=personalised|đặt làm riêng=custom made|làm theo yêu cầu=custom made|cá nhân hóa=personalised
hàng thường=regular item|sản phẩm thường=regular item|đồ thường=regular item|món thường=regular item|hàng bình thường=regular item|hàng nguyên giá=regular item|nguyên giá=full price
hàng=item|món hàng=item|món đồ=item|món=item|sản phẩm=item|đồ=item|kiện hàng=parcel|gói hàng=parcel|bưu kiện=parcel|thùng hàng=parcel
áo=shirt|quần=trousers|váy=dress|giày=shoes|đôi giày=shoes|dép=sandals|túi=bag|mũ=hat|đèn=lamp|sách=book
đồ điện tử=electronics|điện tử=electronics|điện thoại=phone|máy tính xách tay=laptop|laptop=laptop|tai nghe=headphones|máy ảnh=camera|máy tính bảng=tablet|tivi=tv
máy giặt=washing machine|tủ lạnh=fridge|lò nướng=oven|máy rửa bát=dishwasher|thiết bị gia dụng lớn=large appliance|đồ gia dụng lớn=large appliance|lắp đặt=installation|lắp=installation|treo tường=wall mounting|đồ cũ=old appliance
thiếu=missing|bị thiếu=missing|thiếu hàng=missing item|giao sai=wrong item|sai hàng=wrong item|nhầm hàng=wrong item|giao nhầm=wrong item|khiếu nại=case report|ảnh=photo
mã giảm giá=promo code|mã khuyến mãi=promo code|voucher=promo code|mã ưu đãi=promo code|điểm thưởng=loyalty points|tích điểm=loyalty points earn|điểm=points|hết hạn=expire|hạn sử dụng=valid|hạn dùng=valid|hiệu lực=valid|có hạn=valid|dùng được=used valid|dùng=used valid|sử dụng=used valid
thanh toán khi nhận hàng=cash on delivery|trả tiền khi nhận hàng=cash on delivery|cod=cash on delivery|thanh toán=payment|thanh toán thất bại=failed payment|thanh toán không thành công=failed payment|thanh toán lỗi=failed payment|tối đa=up to|giới hạn=limit up to
trừ tiền=charge|bị trừ tiền=charge|tính tiền=charge|bị tính tiền=charge|trừ tiền hai lần=double charge|trừ tiền 2 lần=double charge|bị trừ hai lần=double charge|bị trừ 2 lần=double charge|hai lần=twice|2 lần=twice|tạm giữ=authorisation hold|sao kê=statement|ngân hàng=bank
giảm giá=price lower|giá giảm=price dropped|giá vừa giảm=price dropped|vừa giảm giá=price dropped|hạ giá=price dropped|giá rẻ hơn=price cheaper|bù chênh lệch=price difference|bù chênh lệch giá=price difference|chênh lệch=price difference|chênh lệch giá=price difference|giá=price
mật khẩu=password|đặt lại mật khẩu=reset password|quên mật khẩu=forgot password reset|đổi mật khẩu=reset password|không đăng nhập được=cannot sign in reset password|đăng nhập=sign in|liên kết=link|tài khoản=account|xác minh=verify
hóa đơn=invoice|hoá đơn=invoice|hóa đơn vat=vat invoice|hoá đơn vat=vat invoice|hóa đơn đỏ=vat invoice|vat=vat|mã số thuế=tax code|công ty=company|xuất hóa đơn=vat invoice
hàng đặt trước=pre-order|đơn đặt trước=pre-order|đặt trước=pre-order|ngày phát hành=release date|dời ngày=date moves
xóa dữ liệu=delete personal data|xoá dữ liệu=delete personal data|dữ liệu cá nhân=personal data|dữ liệu=data|xóa tài khoản=delete account|xoá tài khoản=delete account|xóa=delete|xoá=delete
hà nội=hanoi|sài gòn=ho chi minh city|hồ chí minh=ho chi minh city|tỉnh=provinces|việt nam=vietnam|thành phố=city|cửa hàng khác=other shops|shop khác=other shops|cửa hàng=shopnova|shop=shopnova
chưa=not|không=not|chẳng=not|đừng=not|ngày làm việc=business days|ngày=days|tuần=weeks|tháng=months|giờ=hours|phút=minutes|hôm qua=yesterday|hôm nay=today|tuần trước=last week|tháng trước=last month|email=email|online=online|otp=otp|cvv=cvv|mã=code|số=number
"""
# words with no topic of their own
FILLER = """một|chiếc|cái|đôi|con|cuốn|bộ|cho|của|thì|là|và|hoặc|hay|với|về|ở|tại|trong|trên|dưới|từ|đến|tới|ra|vào|lên|xuống|sang|để|mà|nhưng|vì|do|nếu|khi|lúc|
đã|đang|sẽ|vừa|mới|rồi|giờ|bây giờ|nay|có|bị|được|này|kia|đó|ấy|các|những|mỗi|mọi|cũng|vẫn|chỉ|rất|quá|lại|ạ|nhé|nhỉ|à|ơi|vậy|thế|sao|nữa|xong|mất|qua|bằng|theo|ngay|luôn|em|anh|chị|bạn|hơn|sau|trước|đi""".replace("\n", "")
NUMBERS = {"một": 1, "hai": 2, "ba": 3, "bốn": 4, "năm": 5, "sáu": 6, "bảy": 7, "tám": 8, "chín": 9, "mười": 10}
UNITS = {"ngày": "days", "hôm": "days", "tuần": "weeks", "tháng": "months", "năm": "years"}
MARKED = re.compile(r"[ăâđêôơưàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ]", re.I)
# common Vietnamese syllables that are not English words; two of them mark a question typed without accents
PLAIN_HINTS = {"khach", "muon", "hang", "doi", "tra", "khong", "duoc", "bao", "lau", "giao", "huy", "don", "nhan", "ngay", "truoc",
               "hoan", "tien", "mat", "khau", "nhieu", "phi", "mua", "cua", "chua", "hoa", "sao", "lam", "dat", "lai", "ao"}


def strip_accents(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))


PHRASES = dict(x.split("=", 1) for line in WORDS.strip().splitlines() for x in line.split("|"))
PHRASES.update({w.strip(): "" for w in FILLER.split("|") if w.strip() and w.strip() not in PHRASES})
PLAIN: dict[str, str] = {}
for _vi, _en in PHRASES.items():                       # the first meaning wins, so topic words beat filler words
    PLAIN.setdefault(strip_accents(_vi), _en)
LONGEST = max(len(p.split()) for p in PHRASES)
GARMENT = r"(áo|quần|váy|giày|dép|túi|mũ|đèn|sách)"


# "hơn 30 ngày", "1.005 ngày", "ba mươi lăm ngày", "4 tuần 5 ngày": the last number is not the whole answer, so no date is read
UNSURE = (r"(?:\d[.,]|\d\s+|\d\s*[-–—]\s*|[-–—]|\b(?:hơn|trên|quá|dưới|ít nhất|tối thiểu|chưa đến|đến|tới|không phải|hoặc|hay|mươi|mười|trăm|"
          r"lẻ|linh|tuần|tháng|năm)(?:\s+và)?\s+)$")


def is_vietnamese(text: str) -> bool:
    if MARKED.search(unicodedata.normalize("NFC", text)):
        return True
    words = re.findall(r"[a-z]+", text.lower())
    return sum(w in PLAIN_HINTS for w in words) >= 2 and sum(w in PLAIN_HINTS for w in words) * 2 >= len(words)


def to_english(text: str) -> str:
    text = unicodedata.normalize("NFC", text).lower()
    accented = bool(MARKED.search(text))
    table = PHRASES if accented else PLAIN
    fold = (lambda s: s) if accented else strip_accents
    number = "|".join(fold(n) for n in NUMBERS)
    units = {fold(k): v for k, v in UNITS.items()}
    unit = "|".join(units)

    unsure = re.compile(fold(UNSURE))

    def ago(m):
        if unsure.search(m.string[:m.start("n")]):
            return m.group()
        raw = m.group("n")
        n = raw if raw.isdigit() else {fold(k): v for k, v in NUMBERS.items()}[raw]
        return f" ⟦{n} {units[m.group('u')]} ago⟧ "

    count = rf"(?P<n>\d{{1,4}}|{number})\s+(?P<u>{unit})"
    # "10 ngày trước", "cách đây 10 ngày", "được 10 ngày (rồi)"; "trong vòng 10 ngày" is a limit, not a date
    text = re.sub(rf"\b(?:{fold('cách đây')}|{fold('được')})\s+(?:{fold('khoảng')}\s+)?{count}(?:\s+(?:{fold('rồi')}|{fold('trước')}))?\b", ago, text)
    text = re.sub(rf"\b{count}\s+(?:{fold('trước')}|{fold('rồi')})\b", ago, text)
    text = re.sub(rf"\b{fold(GARMENT)}\s+{fold('thường')}\b(?!\s+(?:{fold('mất')}|{fold('bị')}|{fold('hay')}|{fold('xuyên')}))",
                  r"\1 ⟦regular⟧", text)
    text = re.sub(rf"\b{fold('không')}(?=\s*(?:{fold('ạ')}|{fold('nhỉ')}|{fold('vậy')})?\s*(?:[?.!,]|$))", " ", text)   # "... không?" is a question
    out = []
    for part in re.findall(r"⟦[^⟧]*⟧|[^⟦]+", text):
        if part.startswith("⟦"):
            out.append(part[1:-1])
            continue
        tokens = re.findall(r"[^\W_]+(?:[.,:]\d+)*(?:-[^\W_]+)*|[?.!,;]", part)
        i = 0
        while i < len(tokens):
            for size in range(min(LONGEST, len(tokens) - i), 0, -1):
                phrase = " ".join(tokens[i:i + size])
                if phrase in table:
                    out.append(table[phrase])
                    i += size
                    break
            else:
                t = tokens[i]
                out.append(t if t[0].isdigit() or not t[0].isalpha() else "zz" + strip_accents(t))
                i += 1
    return " ".join(x for x in out if x)
