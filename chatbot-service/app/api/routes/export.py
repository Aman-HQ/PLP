import traceback
from fastapi import APIRouter, Depends, HTTPException, Response
from app.api.routes.chat import get_current_user_optional
from app.schemas.export import CoursePdfExportRequest
from app.services.pdf_export_service import pdf_export_service

router = APIRouter(
    prefix="/export",
    tags=["Export"],
)


@router.post("/course-pdf")
async def export_course_pdf(
    request: CoursePdfExportRequest,
    current_user=Depends(get_current_user_optional),
):
    user_id = current_user.id if current_user else None

    try:
        pdf_bytes, filename = pdf_export_service.generate_course_pdf(
            user_id=user_id,
            subject_name=request.subject_name,
            scope=request.scope,
            topic_name=request.topic_name,
            unit_title=request.unit_title,
            syllabus_id=request.syllabus_id,
            conversation_id=request.conversation_id,
            student_name=request.student_name,
            college_name=request.college_name,
            semester=request.semester,
        )

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"PDF export failed: {str(e)}")
