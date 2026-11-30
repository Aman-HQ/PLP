import { useState } from 'react';
import { useAuth } from '../auth/AuthContext';
import exportService from '../../services/exportService';
import { X, Export, CircleNotch, Check, FileText } from '../icons';

const EXPORT_SCOPES = [
  {
    id: 'full_subject',
    title: 'Full Subject Revision Guide',
    desc: 'Syllabus units, conceptual notes, formula sheet, and solved practice questions.',
  },
  {
    id: 'single_unit',
    title: 'Single Topic / Unit Handout',
    desc: 'Focused notes, formulas, and key insights for the active topic.',
  },
  {
    id: 'formula_sheet',
    title: 'Quick Formula & Theorem Cheat Sheet',
    desc: 'Compact reference of equations, recurrences, and asymptotic bounds.',
  },
  {
    id: 'exam_practice',
    title: 'Exam Practice Problem Set',
    desc: 'Diagnostic questions and step-by-step solutions from your quizzes.',
  },
];

export const ExportPDFModal = ({ isOpen, onClose, exportContext }) => {
  const { userProfile } = useAuth();
  const [scope, setScope] = useState(exportContext?.topicName ? 'single_unit' : 'full_subject');
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState('');
  const [downloadedFile, setDownloadedFile] = useState('');

  if (!isOpen || !exportContext?.subjectName) return null;

  const handleExport = async () => {
    setExporting(true);
    setError('');
    setDownloadedFile('');
    try {
      const filename = await exportService.downloadCoursePdf({
        subjectName: exportContext.subjectName,
        topicName: exportContext.topicName || null,
        unitTitle: exportContext.unitTitle || null,
        syllabusId: exportContext.syllabusId || null,
        conversationId: exportContext.conversationId || null,
        scope,
        studentName: userProfile?.full_name || null,
        collegeName: userProfile?.college_name || null,
        semester: userProfile?.semester || null,
      });
      setDownloadedFile(filename);
    } catch (err) {
      setError(err.message || 'Could not generate Course PDF.');
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs select-none">
      <div className="relative w-full max-w-lg rounded-3xl bg-white p-6 shadow-2xl border border-zinc-200/90 text-left flex flex-col gap-5 animate-fadeIn">
        <div className="flex items-center justify-between pb-3 border-b border-zinc-100">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-zinc-900 text-white">
              <FileText size={18} weight="fill" />
            </span>
            <div>
              <div className="text-[10.5px] font-semibold text-zinc-500 uppercase tracking-wider">
                Course PDF Compiler
              </div>
              <h3 className="font-display font-bold text-base text-zinc-900">
                {exportContext.subjectName}
              </h3>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 items-center justify-center rounded-full text-zinc-400 hover:text-zinc-800 hover:bg-zinc-100 cursor-pointer"
          >
            <X size={18} weight="bold" />
          </button>
        </div>

        <div className="space-y-2.5">
          <label className="block text-xs font-bold text-zinc-700 uppercase tracking-wider">
            Select Export Format
          </label>
          {EXPORT_SCOPES.map((opt) => {
            const selected = scope === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                onClick={() => setScope(opt.id)}
                className={`w-full p-3.5 rounded-2xl border text-left transition-colors cursor-pointer flex items-start justify-between gap-3 ${
                  selected
                    ? 'border-zinc-900 bg-zinc-900 text-white'
                    : 'border-zinc-200 bg-zinc-50/70 text-zinc-700 hover:border-zinc-300'
                }`}
              >
                <div>
                  <div className="text-xs font-bold">{opt.title}</div>
                  <div className={`text-[11px] mt-0.5 ${selected ? 'text-zinc-300' : 'text-zinc-500'}`}>
                    {opt.desc}
                  </div>
                </div>
                {selected && <Check size={15} weight="bold" className="text-emerald-400 shrink-0 mt-0.5" />}
              </button>
            );
          })}
        </div>

        {error && (
          <div className="p-2.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs font-medium">
            {error}
          </div>
        )}

        {downloadedFile && (
          <div className="p-2.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium flex items-center gap-2">
            <Check size={14} weight="bold" />
            <span>Downloaded {downloadedFile}</span>
          </div>
        )}

        <div className="flex items-center justify-end gap-2 pt-2 border-t border-zinc-100">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-xl border border-zinc-200 hover:bg-zinc-50 text-zinc-700 text-xs font-semibold cursor-pointer"
          >
            Close
          </button>
          <button
            type="button"
            disabled={exporting}
            onClick={handleExport}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-zinc-900 hover:bg-black disabled:opacity-50 text-white text-xs font-semibold cursor-pointer"
          >
            {exporting ? (
              <>
                <CircleNotch size={14} className="animate-spin" />
                <span>Compiling PDF...</span>
              </>
            ) : (
              <>
                <Export size={14} weight="bold" />
                <span>Download PDF</span>
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};

export default ExportPDFModal;
