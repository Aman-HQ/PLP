from pydantic import BaseModel


class CoursePdfExportRequest(BaseModel):
    subject_name: str
    topic_name: str | None = None
    unit_title: str | None = None
    syllabus_id: str | None = None
    conversation_id: str | None = None
    scope: str = "full_subject"  # full_subject | single_unit | formula_sheet | exam_practice
    student_name: str | None = None
    college_name: str | None = None
    semester: int | None = None
