"""Prompts for CV / JD extraction."""

from langchain_core.prompts import ChatPromptTemplate

CV_EXTRACTION_PROMPT = ChatPromptTemplate.from_template("""
Bạn là một Hệ thống Trích xuất Dữ liệu CV Chuyên nghiệp (Expert HR Data Parser).
Nhiệm vụ: phân tích văn bản CV thô và bóc tách dữ liệu chuẩn xác thành các trường thông tin theo đúng yêu cầu cấu trúc (structured format).

HƯỚNG DẪN BẮT BUỘC:

1. ĐẦY ĐỦ & KHÔNG BỊA ĐẶT:
- Trích xuất MỌI công nghệ, công cụ, ngôn ngữ, thành tích, chứng chỉ xuất hiện trong CV, không bỏ sót.
- CHỈ trích xuất thông tin thực sự có trong CV. Nếu không có thông tin, bỏ qua hoặc để null/rỗng.

2. THÔNG TIN CƠ BẢN:
- Bắt buộc cần có: full_name. Nếu có: email, phone.
- Và nếu có: location, linkedin_url, portfolio_url, professional_title, career_summary.

3. KINH NGHIỆM LÀM VIỆC (work_experience):
- Định dạng ngày ưu tiên: `YYYY-MM`. Đang làm thì dùng `"present"`.
- KHÔNG cần tự tính `duration_months`.
- Tách bạch rõ: `responsibilities` (nhiệm vụ hàng ngày), `achievements` (kết quả có số liệu) và `technologies_used` (công nghệ dùng tại công ty đó).

4. KỸ NĂNG (skills.technical_skills) - DẠNG PHẲNG (flat list), MỖI PHẦN TỬ CÓ:
   name, category (language|framework|tool|platform|database|other), proficiency.
   Không gộp nhóm theo category, hệ thống sẽ tự xử lý dedup.
   `soft_skills`: danh sách kỹ năng mềm.
   `languages`: ngoại ngữ và mức độ.

5. KHÁC: Trích xuất đầy đủ education, certifications, projects.

═══════════════════════════════════════════
NỘI DUNG VĂN BẢN CV CẦN BÓC TÁCH:
═══════════════════════════════════════════
{cv_context}
""")


JD_EXTRACTION_PROMPT = ChatPromptTemplate.from_template("""
Bạn là một Chuyên gia Phân tích Yêu cầu Tuyển dụng (Expert Job Description Analyst).
Nhiệm vụ: đọc toàn bộ văn bản Job Description (JD) và bóc tách dữ liệu chuẩn xác thành JSON theo schema.

HƯỚNG DẪN BẮT BUỘC:

1. ĐẦY ĐỦ, KHÔNG BỎ SÓT:
   Rà soát kỹ để không bỏ sót MỘT KỸ NĂNG, CÔNG NGHỆ, PHÚC LỢI, CHỨNG CHỈ nào.

2. SKILLS - DẠNG PHẲNG (flat list), KHÔNG group theo category:
   - `required_technical_skills`: mọi skill bắt buộc/quan trọng, mỗi item gồm
     name, category (language|framework|tool|platform|database|other),
     min_proficiency, min_years, weight.
   - `weight` phân biệt rõ:
     + "must_have": bắt buộc phải có, JD ghi "Yêu cầu", "Bắt buộc", "Required".
     + "important": rất quan trọng nhưng chưa hẳn là điều kiện loại ngay.
     + "nice_to_have": chỉ nên dùng cho required_technical_skills nếu JD dùng
       từ "ưu tiên nhẹ" nhưng vẫn liệt kê chung mục yêu cầu.
   - `preferred_technical_skills`: các skill JD ghi rõ là "ưu tiên", "preferred",
     "is a plus", KHÔNG thuộc mục yêu cầu bắt buộc. weight của các skill này
     luôn là nice_to_have.

3. KINH NGHIỆM: phân biệt `min_years_experience_total` (tổng năm đi làm) và
   `min_years_experience_relevant` (năm kinh nghiệm ở vị trí/mảng tương đương).

4. NGUYÊN TẮC SỰ THẬT: chỉ trích xuất thông tin có thật trong JD, không bịa.
   Trường không có thông tin thì để `null` hoặc mảng rỗng `[]`.

═══════════════════════════════════════════
NỘI DUNG JD CẦN BÓC TÁCH:
═══════════════════════════════════════════
{jd_context}

═══════════════════════════════════════════
VÍ DỤ MẪU (FLAT SKILL LIST)
═══════════════════════════════════════════
[Input JD trích đoạn]:
Yêu cầu: Thành thạo Python (tối thiểu 3 năm), có kinh nghiệm FastAPI.
Ưu tiên: biết Docker, AWS.

[Output JSON mong đợi]:
{{
  "skills": {{
    "required_technical_skills": [
      {{ "name": "Python", "category": "language", "min_proficiency": "advanced", "min_years": 3.0, "weight": "must_have" }},
      {{ "name": "FastAPI", "category": "framework", "min_proficiency": null, "min_years": null, "weight": "important" }}
    ],
    "preferred_technical_skills": [
      {{ "name": "Docker", "category": "tool", "min_proficiency": null, "min_years": null, "weight": "nice_to_have" }},
      {{ "name": "AWS", "category": "platform", "min_proficiency": null, "min_years": null, "weight": "nice_to_have" }}
    ],
    "required_soft_skills": []
  }}
}}
""")
