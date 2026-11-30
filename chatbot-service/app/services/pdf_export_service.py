import re
from datetime import datetime
from fpdf import FPDF
from app.db.supabase import get_supabase_admin_client


def _pdf_safe(text: str | None) -> str:
    """Normalize text for standard core PDF fonts (Latin-1 safe)."""
    if not text:
        return ""
    replacements = {
        "\u2014": "--",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u2192": "->",
        "\u2190": "<-",
        "\u2264": "<=",
        "\u2265": ">=",
        "\u2260": "!=",
        "\u00d7": "x",
        "\u221e": "infinity",
        "\u03b8": "Theta",
        "\u03a9": "Omega",
        "\u03bb": "lambda",
        "\u00b2": "^2",
        "\u00b3": "^3",
    }
    s = str(text)
    for k, v in replacements.items():
        s = s.replace(k, v)
    # Strip markdown bold/backtick clutter for clean print typography
    s = re.sub(r"\*\*(.*?)\*\*", r"\1", s)
    s = s.replace("`", "")
    return s.encode("latin-1", "replace").decode("latin-1")


class CourseBookletPDF(FPDF):
    def __init__(self, doc_title: str):
        super().__init__()
        self.doc_title = _pdf_safe(doc_title)
        self.set_auto_page_break(auto=True, margin=16)

    def header(self):
        if self.page_no() == 1:
            return
        self.set_x(self.l_margin)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(120, 120, 130)
        self.cell(self.epw, 8, f"AI Tutor Course Guide  |  {self.doc_title}", align="L", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(230, 230, 235)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(4)

    def footer(self):
        self.set_xy(self.l_margin, -13)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(130, 130, 140)
        self.cell(self.epw, 8, f"Page {self.page_no()} of {{nb}}", align="C")
        self.set_x(self.l_margin)


class PdfExportService:
    def generate_course_pdf(
        self,
        user_id: str | None,
        subject_name: str,
        scope: str = "full_subject",
        topic_name: str | None = None,
        unit_title: str | None = None,
        syllabus_id: str | None = None,
        conversation_id: str | None = None,
        student_name: str | None = None,
        college_name: str | None = None,
        semester: int | None = None,
    ) -> tuple[bytes, str]:
        db = get_supabase_admin_client()

        # 1. Fetch student profile if available
        if user_id and (not student_name or not college_name):
            try:
                prof = (
                    db.table("profiles")
                    .select("full_name, college_name, semester")
                    .eq("id", user_id)
                    .maybe_single()
                    .execute()
                )
                if prof.data:
                    student_name = student_name or prof.data.get("full_name")
                    college_name = college_name or prof.data.get("college_name")
                    semester = semester or prof.data.get("semester")
            except Exception as e:
                print(f"[PdfExportService] Profile lookup warning: {e}")

        # 2. Fetch syllabus units & topics if available
        units = []
        if user_id:
            try:
                q = db.table("custom_syllabi").select("id, subject_name, course_code").eq("user_id", user_id)
                if syllabus_id:
                    q = q.eq("id", syllabus_id)
                else:
                    q = q.ilike("subject_name", f"%{subject_name}%")
                syl_res = q.limit(1).execute()
                if syl_res.data:
                    sid = syl_res.data[0]["id"]
                    u_res = db.table("syllabus_units").select("*").eq("syllabus_id", sid).order("unit_number").execute()
                    t_res = db.table("syllabus_topics").select("*").eq("syllabus_id", sid).order("order_index").execute()
                    topics_by_unit = {}
                    for t in (t_res.data or []):
                        topics_by_unit.setdefault(t["unit_id"], []).append(t)
                    for u in (u_res.data or []):
                        units.append({**u, "topics": topics_by_unit.get(u["id"], [])})
            except Exception as e:
                print(f"[PdfExportService] Syllabus lookup warning: {e}")

        # 3. Fetch conversation messages, cards, and insights
        notes_messages = []
        formula_cards = []
        if user_id:
            try:
                conv_ids = []
                if conversation_id:
                    conv_ids = [conversation_id]
                else:
                    c_res = (
                        db.table("conversations")
                        .select("id")
                        .eq("user_id", user_id)
                        .ilike("subject", f"%{subject_name}%")
                        .order("updated_at", desc=True)
                        .limit(5)
                        .execute()
                    )
                    conv_ids = [c["id"] for c in (c_res.data or [])]

                if conv_ids:
                    m_res = (
                        db.table("messages")
                        .select("role, content, cards, key_insight, created_at")
                        .in_("conversation_id", conv_ids)
                        .eq("role", "assistant")
                        .order("created_at", desc=False)
                        .limit(20)
                        .execute()
                    )
                    for m in (m_res.data or []):
                        notes_messages.append(m)
                        for c in (m.get("cards") or []):
                            formula_cards.append(c)
            except Exception as e:
                print(f"[PdfExportService] Messages lookup warning: {e}")

        # 4. Fetch quiz attempts for practice questions
        quiz_questions = []
        if user_id:
            try:
                qz_res = (
                    db.table("quiz_attempts")
                    .select("topic_name, questions, score, total")
                    .eq("user_id", user_id)
                    .ilike("subject", f"%{subject_name}%")
                    .order("completed_at", desc=True)
                    .limit(3)
                    .execute()
                )
                for attempt in (qz_res.data or []):
                    for q in (attempt.get("questions") or []):
                        quiz_questions.append(q)
            except Exception as e:
                print(f"[PdfExportService] Quiz lookup warning: {e}")

        # Build PDF
        scope_titles = {
            "full_subject": "Full Subject Revision Guide",
            "single_unit": f"Topic / Unit Handout: {topic_name or unit_title or subject_name}",
            "formula_sheet": "Quick Formula & Theorem Cheat Sheet",
            "exam_practice": "Exam Practice Problem Set & Solutions",
        }
        subtitle = scope_titles.get(scope, "Course Study Guide")

        pdf = CourseBookletPDF(subject_name)
        pdf.alias_nb_pages()
        pdf.add_page()

        # Cover Banner
        pdf.set_fill_color(24, 24, 27)
        pdf.rect(10, 12, 190, 42, "F")
        pdf.set_xy(16, 18)
        pdf.set_font("Helvetica", "B", 18)
        pdf.set_text_color(255, 255, 255)
        pdf.multi_cell(178, 8, _pdf_safe(subject_name), wrapmode="CHAR")
        pdf.set_x(16)
        pdf.set_font("Helvetica", "", 11)
        pdf.set_text_color(210, 210, 220)
        pdf.cell(178, 7, _pdf_safe(subtitle), new_x="LMARGIN", new_y="NEXT")

        pdf.set_xy(10, 58)
        pdf.set_text_color(60, 60, 70)
        pdf.set_font("Helvetica", "", 9.5)
        meta_parts = []
        if student_name:
            meta_parts.append(f"Student: {student_name}")
        if college_name:
            meta_parts.append(f"Institute: {college_name}")
        if semester:
            meta_parts.append(f"Semester: {semester}")
        meta_parts.append(f"Generated: {datetime.now().strftime('%d %b %Y')}")
        pdf.multi_cell(pdf.epw, 5.5, _pdf_safe("   |   ".join(meta_parts)), wrapmode="CHAR")
        pdf.ln(4)

        def safe_multi(h: float, text: str, fill: bool = False):
            cleaned = _pdf_safe(text)
            if not cleaned:
                return
            pdf.set_x(pdf.l_margin)
            try:
                pdf.multi_cell(pdf.epw, h, cleaned, fill=fill, wrapmode="CHAR")
            except Exception:
                import textwrap
                for raw_line in cleaned.splitlines() or [""]:
                    for wrapped in textwrap.wrap(raw_line, width=90) or [""]:
                        pdf.set_x(pdf.l_margin)
                        pdf.cell(pdf.epw, h, wrapped, fill=fill, new_x="LMARGIN", new_y="NEXT")

        def section_heading(title: str):
            pdf.ln(3)
            pdf.set_x(pdf.l_margin)
            pdf.set_font("Helvetica", "B", 13)
            pdf.set_text_color(24, 24, 27)
            pdf.cell(pdf.epw, 8, _pdf_safe(title), new_x="LMARGIN", new_y="NEXT")
            pdf.set_draw_color(220, 220, 228)
            pdf.line(10, pdf.get_y(), 200, pdf.get_y())
            pdf.ln(3)

        # Section A: Syllabus Overview
        if scope in {"full_subject", "single_unit"} and units:
            section_heading("1. University Syllabus & Unit Breakdown")
            for u in units:
                if not isinstance(u, dict):
                    continue
                pdf.set_font("Helvetica", "B", 10.5)
                pdf.set_text_color(30, 30, 35)
                safe_multi(
                    6.5,
                    f"Unit {u.get('unit_number')}: {u.get('title')} "
                    f"(~{u.get('weightage_percent', 20)}% weightage, {u.get('hours_allocated', 10)} hrs)",
                )
                pdf.set_font("Helvetica", "", 9.5)
                pdf.set_text_color(75, 75, 85)
                for t in (u.get("topics") or []):
                    if not isinstance(t, dict):
                        continue
                    imp = str(t.get("importance_level", "medium")).upper()
                    safe_multi(5, f"  - {t.get('topic_name')} [{imp}]")
                pdf.ln(1.5)

        # Section B: Formula & Theorem Cheat Sheet
        if scope in {"full_subject", "single_unit", "formula_sheet"}:
            section_heading("2. Key Formulas, Theorems & Asymptotic Bounds")
            if formula_cards:
                for idx, card in enumerate(formula_cards, start=1):
                    if not isinstance(card, dict):
                        continue
                    pdf.set_font("Helvetica", "B", 10)
                    pdf.set_text_color(24, 24, 27)
                    safe_multi(6, f"{idx}. {card.get('title', 'Concept Formula')}")
                    formula_str = card.get("formula") or card.get("formulaText") or ""
                    if formula_str:
                        pdf.set_font("Courier", "B", 9.5)
                        pdf.set_fill_color(244, 244, 246)
                        safe_multi(5.5, f"  {formula_str}", fill=True)
                    if card.get("description"):
                        pdf.set_font("Helvetica", "", 9)
                        pdf.set_text_color(80, 80, 90)
                        safe_multi(5, str(card.get("description")))
                    pdf.ln(2)
            else:
                pdf.set_font("Helvetica", "I", 9.5)
                pdf.set_text_color(110, 110, 120)
                safe_multi(5.5, "Study this topic in the Topic Studio to automatically collect formula cards here.")

        # Section C: Core Conceptual Notes
        if scope in {"full_subject", "single_unit"}:
            section_heading("3. Core Conceptual Notes & Key Insights")
            if notes_messages:
                for idx, msg in enumerate(notes_messages[:8], start=1):
                    if not isinstance(msg, dict):
                        continue
                    pdf.set_font("Helvetica", "B", 10)
                    pdf.set_text_color(24, 24, 27)
                    safe_multi(6, f"Lesson Section {idx}")
                    pdf.set_font("Helvetica", "", 9.5)
                    pdf.set_text_color(55, 55, 65)
                    content_preview = str(msg.get("content") or "")[:1800]
                    safe_multi(5, content_preview)
                    if msg.get("key_insight"):
                        pdf.ln(1)
                        pdf.set_font("Helvetica", "B", 9)
                        pdf.set_text_color(30, 80, 55)
                        safe_multi(5, f"Key Insight: {msg.get('key_insight')}")
                    pdf.ln(3)
            else:
                pdf.set_font("Helvetica", "I", 9.5)
                pdf.set_text_color(110, 110, 120)
                safe_multi(5.5, "No study notes recorded yet for this subject. Start a lesson in Topic Studio to populate this section.")

        # Section D: Exam Practice Question Bank
        if scope in {"full_subject", "exam_practice"}:
            section_heading("4. Exam Practice Question Bank & Solutions")
            if quiz_questions:
                for idx, q in enumerate(quiz_questions[:15], start=1):
                    if not isinstance(q, dict):
                        continue
                    pdf.set_font("Helvetica", "B", 9.5)
                    pdf.set_text_color(24, 24, 27)
                    safe_multi(5.5, f"Q{idx}. {q.get('question')}")
                    pdf.set_font("Helvetica", "", 9)
                    pdf.set_text_color(45, 110, 70)
                    if q.get("correct_answer_display"):
                        safe_multi(5, f"  Answer: {q.get('correct_answer_display')}")
                    if q.get("explanation"):
                        pdf.set_text_color(80, 80, 90)
                        safe_multi(5, f"  Explanation: {q.get('explanation')}")
                    pdf.ln(2)
            else:
                pdf.set_font("Helvetica", "I", 9.5)
                pdf.set_text_color(110, 110, 120)
                safe_multi(5.5, "Complete an adaptive quiz on this subject to populate solved practice questions here.")

        raw_pdf = pdf.output()
        pdf_bytes = bytes(raw_pdf) if not isinstance(raw_pdf, bytes) else raw_pdf
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", subject_name).strip("_").lower() or "course_guide"
        filename = f"{slug}_{scope}.pdf"
        return pdf_bytes, filename


pdf_export_service = PdfExportService()
