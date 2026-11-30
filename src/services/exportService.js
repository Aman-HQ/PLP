import { supabase } from '../utils/supabase';

const API_BASE_URL = import.meta.env.VITE_CHATBOT_API_URL || '/api/v1';

export const exportService = {
  async downloadCoursePdf({
    subjectName,
    topicName = null,
    unitTitle = null,
    syllabusId = null,
    conversationId = null,
    scope = 'full_subject',
    studentName = null,
    collegeName = null,
    semester = null,
  }) {
    let token = null;
    try {
      const { data: { session } } = await supabase.auth.getSession();
      token = session?.access_token || null;
    } catch (err) {
      console.warn('Could not retrieve Supabase token for PDF export:', err);
    }

    const headers = { 'Content-Type': 'application/json' };
    if (token) headers['Authorization'] = `Bearer ${token}`;

    const res = await fetch(`${API_BASE_URL.replace(/\/+$/, '')}/export/course-pdf`, {
      method: 'POST',
      headers,
      body: JSON.stringify({
        subject_name: subjectName,
        topic_name: topicName,
        unit_title: unitTitle,
        syllabus_id: syllabusId,
        conversation_id: conversationId,
        scope,
        student_name: studentName,
        college_name: collegeName,
        semester,
      }),
      signal: AbortSignal.timeout(45000),
    });

    if (!res.ok) {
      const errText = await res.text().catch(() => '');
      throw new Error(errText || `PDF export failed (${res.status})`);
    }

    const blob = await res.blob();
    const disposition = res.headers.get('Content-Disposition') || '';
    const match = disposition.match(/filename="([^"]+)"/);
    const filename = match ? match[1] : `${subjectName.replace(/\s+/g, '_').toLowerCase()}_${scope}.pdf`;

    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);

    return filename;
  },
};

export default exportService;
