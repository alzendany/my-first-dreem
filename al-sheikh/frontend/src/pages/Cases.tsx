import React, { useState, useEffect } from "react";
import { api, ConsultationState } from "../services/api";
import { consultationStore } from "../services/store";

export const Cases: React.FC = () => {
  const [cases, setCases] = useState<ConsultationState[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchCases = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.listConsultations();
      setCases(data);
    } catch (err: any) {
      setError(err.message || "حدث خطأ أثناء تحميل سجل القضايا.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCases();
  }, []);

  const handleResumeCase = async (id: number) => {
    try {
      await consultationStore.loadConsultation(id);
      // Let the page router or tab transition handle navigation
      alert(`تم تحميل جلسة الاستشارة #${id} بنجاح. يرجى التوجه لعلامة تبويب المستشار للاستمرار.`);
    } catch (err: any) {
      alert(`فشل استئناف الاستشارة: ${err.message}`);
    }
  };

  return (
    <div dir="rtl" className="min-h-screen bg-slate-50 text-slate-900 font-sans p-4 md:p-8 flex justify-center items-start">
      <div className="w-full max-w-4xl bg-white rounded-2xl shadow-xl border border-slate-100 overflow-hidden flex flex-col">
        {/* Header Branding */}
        <header className="bg-slate-900 text-white p-6 md:p-8 text-right flex flex-col items-start space-y-2 border-b border-slate-800">
          <div className="flex items-center space-x-2 space-x-reverse">
            <span className="text-2xl md:text-3xl font-extrabold text-emerald-400">سجل الاستشارات والقضايا</span>
            <span className="bg-emerald-500/20 text-emerald-400 text-xs px-2.5 py-1 rounded-full font-mono">النسخة المحلية</span>
          </div>
          <p className="text-slate-400 text-sm md:text-base">استعراض وإدارة جميع جلسات الاستشارات والخلافات المسجلة محلياً على هذا النظام</p>
        </header>

        <main className="p-6 md:p-8 flex-grow text-right">
          {loading && (
            <div className="flex flex-col items-center justify-center py-12 space-y-3">
              <div className="w-12 h-12 border-4 border-emerald-600 border-t-transparent rounded-full animate-spin"></div>
              <p className="text-slate-500 font-medium">جاري تحميل سجل الاستشارات من قاعدة البيانات المحلية...</p>
            </div>
          )}

          {error && (
            <div className="bg-rose-50 border border-rose-200 text-rose-800 p-4 rounded-xl mb-6 flex flex-col space-y-2">
              <span className="font-bold">خطأ في الاتصال بالخادم المحلي:</span>
              <p className="text-sm leading-relaxed">{error}</p>
              <button
                onClick={fetchCases}
                className="bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold px-4 py-2 rounded-lg self-start transition mt-2"
              >
                إعادة المحاولة
              </button>
            </div>
          )}

          {!loading && !error && cases.length === 0 && (
            <div className="text-center py-12 max-w-md mx-auto flex flex-col items-center space-y-4">
              <div className="w-16 h-16 bg-slate-100 rounded-full flex items-center justify-center text-slate-400 text-3xl">📂</div>
              <h3 className="text-lg font-bold text-slate-800">لا توجد أي جلسات مسجلة</h3>
              <p className="text-slate-400 text-sm leading-relaxed">
                لم يتم بدء أي جلسات استشارات أو وساطة على هذا النظام الخبير بعد. يرجى التوجه لصفحة المستشار لبدء أول جلسة.
              </p>
            </div>
          )}

          {!loading && !error && cases.length > 0 && (
            <div className="space-y-4">
              <div className="flex justify-between items-center pb-2 border-b border-slate-100">
                <span className="text-xs text-slate-400">إجمالي الحالات: {cases.length} قضية</span>
                <button
                  onClick={fetchCases}
                  className="text-xs text-emerald-600 font-semibold hover:underline"
                >
                  🔄 تحديث القائمة
                </button>
              </div>

              <div className="grid grid-cols-1 gap-4">
                {cases.map((c) => (
                  <div key={c.id} className="bg-slate-50 border border-slate-100 rounded-xl p-4 md:p-6 shadow-sm hover:shadow-md hover:border-slate-200 transition flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
                    <div className="space-y-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="bg-slate-200 text-slate-700 font-bold text-xs px-2.5 py-1 rounded">رقم: #{c.id}</span>
                        <span className="text-slate-700 font-bold text-base">{c.case_context.case_type}</span>
                        <span className="text-slate-300">|</span>
                        <span className="text-slate-500 text-xs">قاعدة المعرفة: {c.knowledge_version}</span>
                      </div>

                      <div className="grid grid-cols-2 sm:grid-cols-3 gap-x-4 gap-y-1 text-xs text-slate-500">
                        <div>النطاق الجغرافي: {c.case_context.geographic_scope}</div>
                        <div>المجتمع: {c.case_context.community}</div>
                        <div>الخطورة: {c.case_context.severity}</div>
                        <div>الاستعجال: {c.case_context.urgency}</div>
                        <div className="col-span-2">الإجابات المقدمة: {Object.keys(c.answers).length} إجابة</div>
                      </div>

                      {c.case_context.location_desc && (
                        <p className="text-slate-500 text-xs italic bg-white p-2 rounded border border-slate-100/50 mt-1 max-w-2xl">
                          وصف الحالة: {c.case_context.location_desc}
                        </p>
                      )}
                    </div>

                    <div className="flex flex-row md:flex-col items-end gap-3 w-full md:w-auto border-t md:border-t-0 pt-3 md:pt-0 justify-between md:justify-center">
                      <div className="text-right">
                        <span className="text-[10px] text-slate-400 block mb-0.5">الحالة الأمنية والاستدلالية</span>
                        <span className={`px-2.5 py-1 rounded-full text-xs font-bold ${
                          c.safety_status === "CRITICAL"
                            ? "bg-rose-100 text-rose-800"
                            : c.safety_status === "RISK"
                            ? "bg-amber-100 text-amber-800"
                            : c.inference_status.startsWith("BLOCKED")
                            ? "bg-blue-100 text-blue-800"
                            : "bg-emerald-100 text-emerald-800"
                        }`}>
                          {c.safety_status === "CRITICAL"
                            ? "حظر أمني (HALTED)"
                            : c.safety_status === "RISK"
                            ? "تنبيه خطورة (RISK)"
                            : c.inference_status.startsWith("BLOCKED")
                            ? "غير مكتملة (PENDING)"
                            : "مستكشفة (SUCCESS)"}
                        </span>
                      </div>

                      <button
                        onClick={() => handleResumeCase(c.id)}
                        className="bg-slate-800 hover:bg-slate-700 text-white font-semibold text-xs px-4 py-2.5 rounded-lg transition"
                      >
                        استئناف / عرض التفاصيل
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
};
export default Cases;
