"""Display language (English / Vietnamese). The service always works in English; this module only translates what is shown."""
from __future__ import annotations

import json
from pathlib import Path

from .policy_checks import FACT_LABEL, FACT_OPTIONS
from .schemas import clean_text
from .vietnamese import is_vietnamese, to_english

LANGUAGES = {"en": "English", "vi": "Tiếng Việt"}
VI_PATH = Path(__file__).resolve().parents[2] / "data" / "policies_vi.json"

UI = {  # key: (English, Vietnamese)
    "intro": ("Check what the policy allows **before** you reply to a customer.",
              "Kiểm tra chính sách cho phép gì **trước khi** trả lời khách hàng."),
    "unavailable": ("The Support Copilot is currently unavailable. Check the database and the config.",
                    "Support Copilot hiện không hoạt động. Hãy kiểm tra database và cấu hình."),
    "sign_in_title": ("Sign in", "Đăng nhập"), "sign_in_button": ("Sign in", "Đăng nhập"),
    "register_title": ("Create an account", "Tạo tài khoản"), "register_button": ("Create account", "Tạo tài khoản"),
    "forgot_title": ("Forgot password", "Quên mật khẩu"), "forgot_button": ("Set new password", "Đặt mật khẩu mới"),
    "forgot_help": ("Enter the recovery code you saved when you created the account. This app does not send email.",
                    "Nhập mã khôi phục bạn đã lưu khi tạo tài khoản. Ứng dụng này không gửi email."),
    "to_register": ("Create an account", "Tạo tài khoản"), "to_forgot": ("Forgot password?", "Quên mật khẩu?"),
    "to_sign_in": ("Back to sign in", "Quay lại đăng nhập"),
    "f_login": ("Username or email", "Tên đăng nhập hoặc email"), "f_password": ("Password", "Mật khẩu"),
    "f_full_name": ("Full name", "Họ và tên"), "f_username": ("Username", "Tên đăng nhập"), "f_email": ("Email", "Email"),
    "f_new_password": ("New password", "Mật khẩu mới"), "f_repeat": ("Repeat the password", "Nhập lại mật khẩu"),
    "f_code": ("Recovery code", "Mã khôi phục"),
    "help_username": ("3 to 30 characters: a-z, 0-9, dot, dash or underscore.", "3 đến 30 ký tự: a-z, 0-9, dấu chấm, gạch ngang hoặc gạch dưới."),
    "help_email": ("Only used to sign in. An invented address such as name@example.com is fine.",
                   "Chỉ dùng để đăng nhập. Có thể dùng địa chỉ giả như ten@example.com."),
    "help_password": ("At least 8 characters. Do not reuse a password from another site.", "Ít nhất 8 ký tự. Đừng dùng lại mật khẩu của trang khác."),
    "help_code": ("16 letters and numbers. Dashes are optional.", "16 chữ và số. Có thể bỏ dấu gạch ngang."),
    "code_title": ("Save your recovery code", "Lưu mã khôi phục"),
    "registered": ("Your account is ready.", "Tài khoản đã được tạo."),
    "was_reset": ("Your password was changed. The old recovery code no longer works.", "Đã đổi mật khẩu. Mã khôi phục cũ không còn dùng được."),
    "code_help": ("This is the only way to reset a forgotten password, and it is **shown only once**.",
                  "Đây là cách duy nhất để đặt lại mật khẩu khi quên, và mã **chỉ hiện một lần**."),
    "code_saved": ("I saved the code", "Tôi đã lưu mã"), "continue": ("Continue", "Tiếp tục"),
    "err_username": ("Choose a username of 3 to 30 characters: a-z, 0-9, dot, dash or underscore.",
                     "Tên đăng nhập cần 3 đến 30 ký tự: a-z, 0-9, dấu chấm, gạch ngang hoặc gạch dưới."),
    "err_name": ("Enter your name (up to 80 characters).", "Hãy nhập họ tên (tối đa 80 ký tự)."),
    "err_email": ("Enter a valid email address.", "Hãy nhập địa chỉ email hợp lệ."),
    "err_password": ("The password must have 8 to 128 characters.", "Mật khẩu cần từ 8 đến 128 ký tự."),
    "err_repeat": ("The two passwords are different.", "Hai mật khẩu không giống nhau."),
    "err_taken": ("This username or email is already used.", "Tên đăng nhập hoặc email này đã được dùng."),
    "err_sign_in": ("Wrong username or password.", "Sai tên đăng nhập hoặc mật khẩu."),
    "err_reset": ("Wrong username or recovery code.", "Sai tên đăng nhập hoặc mã khôi phục."),
    "err_locked": ("Too many wrong tries. Wait 15 minutes, then try again.", "Nhập sai quá nhiều lần. Hãy chờ 15 phút rồi thử lại."),
    "page_question": ("Question", "Câu hỏi"), "page_answer": ("Answer", "Trả lời"), "page_chat": ("Chatbot", "Chatbot"),
    "page_notes": ("Notes", "Ghi chú"),
    "no_answer": ("There is no answer yet for this ticket. Ask a question first.", "Ticket này chưa có câu trả lời nào. Hãy đặt câu hỏi trước."),
    "ask_new": ("Ask another question", "Đặt câu hỏi khác"), "go_ask": ("Go to Question", "Đến trang Câu hỏi"),
    "add_details": ("Add the missing details", "Bổ sung thông tin còn thiếu"),
    "chat_intro": ("Ask about a ShopNova policy. The replies come from the 20 policies, not from an AI model.",
                   "Hỏi về chính sách của ShopNova. Câu trả lời lấy từ 20 chính sách, không do mô hình AI viết."),
    "chat_ready": ("Ready-made questions", "Câu hỏi có sẵn"), "chat_topic": ("Topic", "Chủ đề"),
    "chat_input": ("Type a question, or the missing details", "Nhập câu hỏi hoặc thông tin còn thiếu"),
    "chat_details": ("Conditions, exceptions and source", "Điều kiện, ngoại lệ và nguồn"),
    "chat_fill": ("Type the details, for example \"10 days, unused, regular item\", or choose them here:",
                  "Nhập thông tin, ví dụ \"10 ngày, chưa dùng, hàng thường\", hoặc chọn ở đây:"),
    "chat_question": ("Your question", "Câu hỏi của bạn"), "chat_answer": ("Answer to this question", "Trả lời cho câu hỏi này"),
    "chat_send": ("Send details", "Gửi thông tin"),
    "sign_out": ("Sign out", "Đăng xuất"),
    "db_error": ("The database is not answering. Nothing was saved. Try again in a moment.",
                 "Database không phản hồi. Chưa có gì được lưu. Hãy thử lại sau giây lát."),
    "untested": ("Policies changed since the last test: {ids}. Check drafts with extra care.",
                 "Chính sách đã thay đổi so với lần kiểm tra gần nhất: {ids}. Hãy kiểm tra bản nháp thật kỹ."),
    "dark_mode": ("Dark mode", "Nền tối"),
    "display_language": ("Display language", "Ngôn ngữ hiển thị"),
    "question_language": ("Question language", "Ngôn ngữ câu hỏi"),
    "auto": ("Detect automatically", "Tự nhận diện"),
    "question_language_help": ("Which language to search in. Vietnamese works with or without accents.",
                               "Tìm theo ngôn ngữ nào. Tiếng Việt có dấu hoặc không dấu đều được."),
    "ticket": ("Ticket", "Ticket"),
    "clear": ("Clear this ticket's questions", "Xóa câu hỏi của ticket"),
    "version": ("Version {v} · {n} fictional policies", "Phiên bản {v} · {n} chính sách giả lập"),
    "help_title": ("New here? How it works", "Mới dùng lần đầu? Xem cách dùng"),
    "help_steps": ("1. Describe what the customer wants, in English or Vietnamese.\n"
                   "2. Add the details you know. Leave the rest empty.\n"
                   "3. The Answer page shows a draft, a question about what is missing, or a note that a person must decide.\n\n"
                   "The app never sends anything to the customer.",
                   "1. Mô tả khách muốn gì, bằng tiếng Việt hoặc tiếng Anh.\n"
                   "2. Điền những thông tin bạn biết. Chưa biết thì để trống.\n"
                   "3. Trang Trả lời hiện bản nháp, câu hỏi về thông tin còn thiếu, hoặc lời nhắc cần người quyết định.\n\n"
                   "Ứng dụng không bao giờ tự gửi gì cho khách."),
    "try": ("Try an example", "Thử một ví dụ"),
    "ex_30": ("Return on day 30", "Trả hàng ngày 30"),
    "ex_31": ("Return on day 31", "Trả hàng ngày 31"),
    "ex_missing": ("Details missing", "Thiếu thông tin"),
    "ex_none": ("No policy for it", "Ngoài chính sách"),
    "ex_sweater": ("Customer wants to return a sweater", "Khách muốn trả một chiếc áo"),
    "ex_instalments": ("Can the customer pay in monthly instalments?", "Khách có được mua trả góp không?"),
    "question": ("What does the customer want?", "Khách muốn gì?"),
    "question_example": ("Example: Customer wants to return a sweater", "Ví dụ: Khách muốn trả một chiếc áo"),
    "unknown": ("Unknown", "Chưa biết"),
    "help_delivery": ("Count from the day the parcel arrived, not the order date.", "Tính từ ngày khách nhận hàng, không phải ngày đặt."),
    "help_condition": ("Ask the customer if you are not sure.", "Hỏi lại khách nếu bạn chưa chắc."),
    "help_type": ("Choose Final sale if the item was sold as final sale, whatever the product is.",
                  "Nếu món hàng bán theo diện xả kho, hãy chọn Hàng xả kho, dù là sản phẩm gì."),
    "more": ("More details", "Thông tin khác"),
    "help_purchase": ("Used for price adjustments and VAT invoices.", "Dùng cho bù chênh lệch giá và hóa đơn VAT."),
    "help_order": ("Used for changing or cancelling an order.", "Dùng khi thay đổi hoặc hủy đơn."),
    "policy": ("Policy", "Chính sách"),
    "all_policies": ("All policies", "Tất cả chính sách"),
    "help_policy": ("Leave as All policies unless you know which one applies.", "Để Tất cả chính sách nếu bạn chưa rõ mục nào áp dụng."),
    "submit": ("Check policy", "Kiểm tra chính sách"),
    "checking": ("Checking the policy...", "Đang kiểm tra chính sách..."),
    "toast_sent": ("Question sent. The reply is ready.", "Đã gửi câu hỏi. Câu trả lời đã có."),
    "toast_not_sent": ("Question not sent. See the message on the page.", "Chưa gửi được câu hỏi. Xem thông báo trên trang."),
    "toast_error": ("Question sent, but no reply could be made.", "Đã gửi câu hỏi nhưng chưa tạo được câu trả lời."),
    "draft": ("**Draft ready.** Check it, then reply to the customer yourself.",
              "**Đã có bản nháp.** Hãy kiểm tra rồi tự trả lời khách."),
    "clarify": ("**Need more information.**", "**Cần thêm thông tin.**"),
    "decision": ("**Needs a person's decision.**", "**Cần người quyết định.**"),
    "abstain": ("**No matching policy.**", "**Không tìm thấy chính sách phù hợp.**"),
    "col_condition": ("Policy condition", "Điều kiện"),
    "col_case": ("This case", "Trường hợp này"),
    "col_result": ("Result", "Kết quả"),
    "ok": ("Met", "Đạt"), "failed": ("Not met", "Không đạt"), "missing": ("Unknown", "Chưa biết"), "conflict": ("Conflict", "Mâu thuẫn"),
    "not_given": ("not given", "chưa có"),
    "exceptions": ("Exceptions to check", "Ngoại lệ cần kiểm tra"),
    "source": ("Source", "Nguồn"),
    "open_policy": ("Open policy {p}", "Mở chính sách {p}"),
    "cited_here": ("cited in this result", "được trích dẫn trong kết quả này"),
    "paragraph": ("Paragraph {n}", "Đoạn {n}"),
    "report_wrong": ("Report a wrong draft", "Báo bản nháp sai"),
    "report_help": ("Use this if the draft should not have been given. A warning then appears for everyone who uses the app.",
                    "Bấm khi bản nháp này đáng lẽ không được đưa ra. App sẽ hiện cảnh báo cho mọi người dùng."),
    "toast_reported": ("Report saved. Do not send this draft.", "Đã ghi nhận. Đừng gửi bản nháp này."),
    "stop": ("**Do not send drafts for now.** A draft was reported as wrong and is waiting for review. Request ID: {ids}",
             "**Tạm thời không gửi bản nháp.** Có bản nháp bị báo sai và đang chờ kiểm tra. Mã yêu cầu: {ids}"),
    "followup": ("Read as a follow-up question about", "Hiểu là câu hỏi tiếp theo về"),
    "understood": ("Understood as", "Hiểu theo từ khóa tiếng Anh"),
    "technical": ("Technical details", "Chi tiết kỹ thuật"),
    "earlier": ("Earlier questions on this ticket ({n})", "Các câu hỏi trước của ticket này ({n})"),
    "request_id": ("Request ID", "Mã yêu cầu"),
    "notes": ("Saved notes ({n})", "Ghi chú đã lưu ({n})"),
    "notes_help": ("Notes can change the format of a draft or remind you of something. They are never used as policy.",
                   "Ghi chú có thể đổi cách trình bày bản nháp hoặc nhắc bạn một việc. Ghi chú không bao giờ được dùng làm chính sách."),
    "use_notes": ("Use saved notes", "Dùng ghi chú đã lưu"),
    "all_my_tickets": ("all my tickets", "mọi ticket của tôi"),
    "delete_sure": ("Delete this note? This cannot be undone.", "Xóa ghi chú này? Không thể hoàn tác."),
    "clear_sure": ("Delete the questions and answers of this ticket? This cannot be undone.", "Xóa câu hỏi và câu trả lời của ticket này? Không thể hoàn tác."),
    "delete_yes": ("Yes, delete", "Đồng ý xóa"),
    "err_empty": ("Please fill in every field.", "Vui lòng điền đủ các ô."),
    "delete": ("Delete", "Xóa"), "type": ("Type", "Loại"), "scope": ("Scope", "Phạm vi"),
    "scope_agent": ("Me (all my tickets)", "Tôi (mọi ticket)"), "scope_ticket": ("This ticket", "Ticket này"),
    "new_note": ("New note", "Ghi chú mới"),
    "note_example": ("e.g. Answer in bullet points / Customer already tried the reset link", "Ví dụ: Trả lời bằng gạch đầu dòng"),
    "temporary": ("Temporary: this conversation only", "Tạm thời: chỉ trong cuộc trò chuyện này"),
    "save_note": ("Save note", "Lưu ghi chú"),
    "note_length": ("A note must be 1–300 characters.", "Ghi chú phải dài từ 1 đến 300 ký tự."),
    "note_saved": ("Note saved.", "Đã lưu ghi chú."),
    "preference": ("Preference", "Cách trình bày"), "troubleshooting_attempt": ("Tried already", "Đã thử"),
    "user_claim": ("Customer claim", "Khách trình bày"), "decision_note": ("Decision", "Quyết định"),
}
FACT_VI = {"days_since_delivery": "Số ngày từ khi nhận", "days_since_purchase": "Số ngày từ khi mua",
           "item_condition": "Tình trạng hàng", "item_type": "Loại hàng", "order_status": "Trạng thái đơn"}
OPTION_VI = {"unused": "Chưa dùng, nguyên bao bì", "opened": "Đã mở hoặc đã dùng", "defective": "Lỗi, không do tai nạn",
             "damaged": "Hư hỏng khi nhận", "accidental_damage": "Hư do tai nạn hoặc nước", "regular": "Hàng thường",
             "electronics": "Đồ điện tử", "large_appliance": "Thiết bị gia dụng lớn", "final_sale": "Hàng xả kho",
             "gift_card": "Thẻ quà tặng", "personalised": "Làm theo yêu cầu", "not_packed": "Chưa đóng gói",
             "packed": "Đang đóng gói hoặc sau đó"}
VALUE_VI = {en: OPTION_VI[k] for options in FACT_OPTIONS.values() for k, en in options.items()}
MESSAGE_VI = {
    "Please enter a question.": "Hãy nhập câu hỏi.",
    "The question is too long for this application.": "Câu hỏi quá dài.",
    "The selected article is not available.": "Chính sách đã chọn không có sẵn.",
    "Please remove the card number, password or one-time code. Agents must never collect them (KB-006, KB-007); the copilot does not "
    "process them.": "Hãy bỏ số thẻ, mật khẩu hoặc mã dùng một lần. Nhân viên không được thu thập các thông tin này (KB-006, KB-007) và "
                     "ứng dụng không xử lý chúng.",
    "This looks like a follow-up, but there is no earlier topic in this conversation. Please name the topic (e.g. refund, "
    "delivery).": "Đây có vẻ là câu hỏi tiếp theo nhưng chưa có chủ đề nào trước đó. Hãy nêu rõ chủ đề, ví dụ hoàn tiền hoặc giao hàng.",
    "I could not find enough evidence in the approved knowledge base. Please escalate or rephrase.":
        "Không đủ căn cứ trong các chính sách đã duyệt. Hãy chuyển cho người phụ trách hoặc diễn đạt lại câu hỏi.",
    "The copilot could not produce a validated result.": "Ứng dụng chưa tạo được kết quả hợp lệ.",
    "The copilot could not complete this request.": "Ứng dụng chưa xử lý được yêu cầu này.",
    "No explicit save action": "Chưa có thao tác lưu.",
    "Current conversation only; not persisted": "Chỉ dùng trong cuộc trò chuyện này, không lưu lại.",
    "Not saved: contains a payment card number": "Không lưu: có số thẻ thanh toán.",
    "Not saved: contains a email address": "Không lưu: có địa chỉ email.",
    "Not saved: contains a national ID number": "Không lưu: có số căn cước.",
    "Not saved: contains a phone number": "Không lưu: có số điện thoại.",
    "Not saved: contains a credential or one-time code": "Không lưu: có mật khẩu hoặc mã dùng một lần.",
}


def question_for_search(question: str, language: str = "auto") -> str:
    """English keywords for the service. English text is passed on unchanged."""
    question = clean_text(question)
    use_vi = language == "vi" or (language == "auto" and is_vietnamese(question))
    return to_english(question) if use_vi and question.strip() else question


class Display:
    def __init__(self, language: str, translations: dict | None = None):
        if language not in LANGUAGES:
            raise ValueError("Unknown language")
        self.vi = language == "vi"
        """`translations` come from the database; without them the project file is used."""
        self.data = (translations or json.loads(VI_PATH.read_text(encoding="utf-8"))) if self.vi else None

    def __call__(self, key: str, **values) -> str:
        text = UI[key][1 if self.vi else 0]
        return text.format(**values) if values else text

    def fact(self, name: str) -> str:
        return FACT_VI[name] if self.vi else FACT_LABEL[name]

    def option(self, name: str, value: str) -> str:
        return OPTION_VI[value] if self.vi else FACT_OPTIONS[name][value]

    def title(self, title: str) -> str:
        return self.data["titles"].get(title, title) if self.vi else title

    def source(self, label: str) -> str:
        parts = label.split(" · ")
        parts[1:2] = [self.title(parts[1])]
        return " · ".join(parts)

    def policy_text(self, text: str) -> str:
        """Replace every policy sentence; longest first, so a sentence inside another one cannot break it."""
        if self.vi:
            for en in sorted(self.data["texts"], key=len, reverse=True):
                text = text.replace(en, self.data["texts"][en])
            text = (text.replace("**Customer-ready draft (review before sending):**", "**Bản nháp gửi khách (kiểm tra trước khi gửi):**")
                    .replace("Hello, thank you for contacting ShopNova.", "Xin chào, cảm ơn bạn đã liên hệ ShopNova.")
                    .replace("Kind regards, ShopNova Support", "Trân trọng, bộ phận hỗ trợ ShopNova"))
        return text

    def condition(self, text: str) -> str:
        return self.data["conditions"][text] if self.vi else text

    def value(self, value) -> str:
        if value is None:
            return self("not_given")
        text = str(value)
        if self.vi:
            text = VALUE_VI.get(text, text)
            if text.startswith("form: "):
                a, b = text[len("form: "):].split("; question: ")
                text = f"ô nhập: {VALUE_VI.get(a, a)}; câu hỏi: {VALUE_VI.get(b, b)}"
        return text

    def message(self, r) -> str:
        """The explanation next to a result. Review messages are rebuilt from the checks, never machine translated."""
        if not self.vi:
            return r.message or ""
        if r.status == "review":
            pid, action = r.sources[0].label.split(" · ")[0], self.data["actions"][r.trace["action"]]
            if r.review_kind == "clarify":
                need = ", ".join(self.fact(c["fact"]).lower() for c in r.checks if c["state"] == "missing")
                return f"Để soạn nháp {action} theo {pid}, hãy bổ sung: {need}."
            bad = "; ".join(f"{self.condition(c['text'])} ({self.fact(c['fact']).lower()}: {self.value(c['value'])})"
                            for c in r.checks if c["state"] in {"failed", "conflict"})
            return f"{pid} không cho phép rõ ràng việc {action} này nên cần người quyết định. Chưa đạt: {bad}."
        return self.text(r.message or "")

    def text(self, message: str) -> str:
        return MESSAGE_VI.get(message, message) if self.vi else message
