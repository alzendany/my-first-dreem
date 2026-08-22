import React, { useEffect, useState } from "react";
import { fetchVersions, importPackage, exportPackage, previewPackage, KnowledgeVersion } from "../services/api";

export const ManageKB: React.FC = () => {
  const [versions, setVersions] = useState<KnowledgeVersion[]>([]);
  const [jsonInput, setJsonInput] = useState<string>("");
  const [previewResult, setPreviewResult] = useState<any | null>(null);
  const [exportSemver, setExportSemver] = useState<string>("");
  const [statusMessage, setStatusMessage] = useState<{ type: "success" | "error" | "info"; text: string } | null>(null);
  const [loading, setLoading] = useState<boolean>(false);

  useEffect(() => {
    loadVersions();
  }, []);

  const loadVersions = async () => {
    try {
      const data = await fetchVersions();
      setVersions(data);
    } catch (e) {
      console.error("Failed to load versions", e);
    }
  };

  const handlePreview = async () => {
    if (!jsonInput.trim()) {
      setStatusMessage({ type: "error", text: "يرجى إدخال نص الحزمة (JSON) أولاً." });
      return;
    }
    setLoading(true);
    setStatusMessage(null);
    setPreviewResult(null);
    try {
      const parsed = JSON.parse(jsonInput);
      const res = await previewPackage(parsed);
      setPreviewResult(res);
      if (res.valid) {
        setStatusMessage({ type: "info", text: "تم فحص الحزمة بنجاح. يرجى مراجعة المعاينة أدناه ثم النقر على تأكيد واعتماد الاستيراد." });
      } else {
        setStatusMessage({ type: "error", text: `تحذير: تحتوي الحزمة على أخطاء تعوق الاستيراد: ${res.errors.join("، ")}` });
      }
    } catch (e: any) {
      setStatusMessage({ type: "error", text: `خطأ في تنسيق JSON: ${e.message}` });
    } finally {
      setLoading(false);
    }
  };

  const handleApproveAndImport = async () => {
    if (!jsonInput.trim()) {
      setStatusMessage({ type: "error", text: "يرجى إدخال نص الحزمة (JSON) للاستيراد." });
      return;
    }
    setLoading(true);
    setStatusMessage(null);
    try {
      const parsed = JSON.parse(jsonInput);
      const res = await importPackage(parsed, true);
      setStatusMessage({ type: "success", text: `تم اعتماد واستيراد حزمة المعرفة بنجاح (الإصدار: ${res.imported_version}).` });
      setJsonInput("");
      setPreviewResult(null);
      loadVersions();
    } catch (e: any) {
      setStatusMessage({ type: "error", text: `فشل استيراد الحزمة (تم التراجع كاملاً): ${e.message}` });
    } finally {
      setLoading(false);
    }
  };

  const handleExport = async () => {
    if (!exportSemver.trim()) {
      setStatusMessage({ type: "error", text: "يرجى إدخال رقم الإصدار للتصدير (مثال: 1.0.0)." });
      return;
    }
    setLoading(true);
    setStatusMessage(null);
    try {
      const pkg = await exportPackage(exportSemver.trim());
      const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(pkg, null, 2));
      const downloadAnchor = document.createElement("a");
      downloadAnchor.setAttribute("href", dataStr);
      downloadAnchor.setAttribute("download", `al_sheikh_kb_${exportSemver}.json`);
      document.body.appendChild(downloadAnchor);
      downloadAnchor.click();
      downloadAnchor.remove();
      setStatusMessage({ type: "success", text: `تم تصدير حزمة المعرفة للإصدار ${exportSemver} بنجاح.` });
    } catch (e: any) {
      setStatusMessage({ type: "error", text: `فشل التصدير: ${e.message}` });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="p-6 dir-rtl text-right font-sans max-w-7xl mx-auto space-y-8">
      <header className="border-b pb-4">
        <h1 className="text-2xl font-bold text-slate-900">إدارة قاعدة المعرفة والإصدارات والحوكمة</h1>
        <p className="text-sm text-slate-600 mt-1">
          إصدارات قاعدة المعرفة، معاينة الحزمة قبل الاستيراد، والاعتماد البشري الصريح.
        </p>
      </header>

      {statusMessage && (
        <div
          className={`p-4 rounded-xl border text-sm font-medium ${
            statusMessage.type === "success"
              ? "bg-emerald-50 border-emerald-300 text-emerald-800"
              : statusMessage.type === "error"
              ? "bg-rose-50 border-rose-300 text-rose-800"
              : "bg-blue-50 border-blue-300 text-blue-800"
          }`}
        >
          {statusMessage.text}
        </div>
      )}

      {/* Version History Table */}
      <section className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        <h2 className="text-lg font-bold text-slate-900">سجل إصدارات المعرفة (SemVer)</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-right text-xs text-slate-700">
            <thead className="bg-slate-100 text-slate-800 font-bold border-b">
              <tr>
                <th className="p-3">الإصدار (SemVer)</th>
                <th className="p-3">تاريخ الإصدار</th>
                <th className="p-3">الوصف/الحالة</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {versions.length === 0 ? (
                <tr>
                  <td colSpan={3} className="p-4 text-center text-slate-400">
                    لا توجد إصدارات مسجلة حاليًا.
                  </td>
                </tr>
              ) : (
                versions.map((v) => (
                  <tr key={v.id} className="hover:bg-slate-50">
                    <td className="p-3 font-mono font-bold text-slate-900">{v.semver}</td>
                    <td className="p-3">{v.released_at || "—"}</td>
                    <td className="p-3">{v.metadata || "—"}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Package Import & Validation Section */}
      <section className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        <h2 className="text-lg font-bold text-slate-900">استيراد حزمة معرفة محليًا (Import Pipeline)</h2>
        <p className="text-xs text-slate-600">
          تتطلب عملية الاستيراد فحصًا ومعاينة مسبقة، يليهما إقرار واعتماد بشري صريح قبل التنفيذ الذري (Atomic Transaction).
        </p>
        <textarea
          rows={7}
          placeholder="ألصق نص حزمة المعرفة الموثقة بصيغة JSON هنا..."
          value={jsonInput}
          onChange={(e) => setJsonInput(e.target.value)}
          className="w-full p-3 border border-slate-300 rounded-lg text-xs font-mono text-left dir-ltr focus:ring-2 focus:ring-emerald-500"
        />

        <div className="flex gap-3">
          <button
            onClick={handlePreview}
            disabled={loading}
            className="px-4 py-2 bg-slate-800 text-white rounded-lg text-xs font-semibold hover:bg-slate-700 transition"
          >
            1. فحص ومعاينة الحزمة (Preview Package)
          </button>
          <button
            onClick={handleApproveAndImport}
            disabled={loading || !previewResult?.valid}
            className={`px-4 py-2 rounded-lg text-xs font-semibold transition ${
              previewResult?.valid
                ? "bg-emerald-700 text-white hover:bg-emerald-800"
                : "bg-slate-200 text-slate-400 cursor-not-allowed"
            }`}
          >
            2. اعتماد وتأكيد الاستيراد (Approve & Import)
          </button>
        </div>

        {previewResult && (
          <div className="mt-4 p-4 bg-slate-50 border border-slate-200 rounded-lg text-xs space-y-3">
            <h3 className="font-bold text-slate-900">ملخص المعاينة الحزمة (Package Import Preview):</h3>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-slate-800">
              <div>المصادر: {previewResult.summary?.num_sources || 0}</div>
              <div>الأعراف: {previewResult.summary?.num_customs || 0}</div>
              <div>القواعد: {previewResult.summary?.num_rules || 0}</div>
              <div>النزاعات والتعارضات: {previewResult.summary?.num_conflicts || 0}</div>
            </div>
          </div>
        )}
      </section>

      {/* Package Export Section */}
      <section className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        <h2 className="text-lg font-bold text-slate-900">تصدير حزمة المعرفة (Export JSON Package)</h2>
        <div className="flex items-center gap-4">
          <input
            type="text"
            placeholder="رقم الإصدار (مثال: 1.0.0)"
            value={exportSemver}
            onChange={(e) => setExportSemver(e.target.value)}
            className="px-3 py-2 border border-slate-300 rounded-lg text-xs w-64"
          />
          <button
            onClick={handleExport}
            disabled={loading}
            className="px-4 py-2 bg-slate-900 text-white rounded-lg text-xs font-semibold hover:bg-slate-800 transition"
          >
            تصدير الحزمة كاملة (.json)
          </button>
        </div>
      </section>
    </div>
  );
};

export default ManageKB;
