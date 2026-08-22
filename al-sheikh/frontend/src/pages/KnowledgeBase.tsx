import React, { useEffect, useState } from "react";
import { fetchCustoms, CustomKnowledge } from "../services/api";

export const KnowledgeBase: React.FC = () => {
  const [customs, setCustoms] = useState<CustomKnowledge[]>([]);
  const [filterEvidence, setFilterEvidence] = useState<string>("");
  const [filterGeo, setFilterGeo] = useState<string>("");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(true);
  const [selectedCustom, setSelectedCustom] = useState<CustomKnowledge | null>(null);

  useEffect(() => {
    loadCustoms();
  }, [filterEvidence, filterGeo]);

  const loadCustoms = async () => {
    setLoading(true);
    try {
      const data = await fetchCustoms(filterEvidence || undefined, filterGeo || undefined);
      setCustoms(data);
    } catch (e) {
      console.error("Failed to load customs", e);
    } finally {
      setLoading(false);
    }
  };

  const filteredCustoms = customs.filter((c) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      (c.reference_name && c.reference_name.toLowerCase().includes(q)) ||
      (c.description && c.description.toLowerCase().includes(q)) ||
      (c.geographic_scope && c.geographic_scope.toLowerCase().includes(q))
    );
  });

  const getEvidenceBadgeClass = (level: string) => {
    switch (level) {
      case "VERIFIED":
        return "bg-emerald-100 text-emerald-800 border-emerald-300";
      case "SUPPORTED":
        return "bg-blue-100 text-blue-800 border-blue-300";
      case "LOCAL_PRACTICE":
        return "bg-indigo-100 text-indigo-800 border-indigo-300";
      case "UNDER_REVIEW":
        return "bg-amber-100 text-amber-800 border-amber-300";
      case "DISPUTED":
        return "bg-rose-100 text-rose-800 border-rose-300";
      case "UNVERIFIED":
        return "bg-slate-100 text-slate-800 border-slate-300";
      case "DEMO":
        return "bg-purple-100 text-purple-800 border-purple-300";
      case "ARCHIVED":
        return "bg-gray-200 text-gray-700 border-gray-400";
      default:
        return "bg-gray-100 text-gray-800 border-gray-300";
    }
  };

  const getEvidenceLabel = (level: string) => {
    switch (level) {
      case "VERIFIED":
        return "موثق معتمد";
      case "SUPPORTED":
        return "مدعوم بالأدلة";
      case "LOCAL_PRACTICE":
        return "ممارسة محلية";
      case "UNDER_REVIEW":
        return "قيد المراجعة";
      case "DISPUTED":
        return "متعارض";
      case "UNVERIFIED":
        return "غير موثق";
      case "DEMO":
        return "تجريبي";
      case "ARCHIVED":
        return "مؤرشف";
      default:
        return level;
    }
  };

  return (
    <div className="p-6 dir-rtl text-right font-sans max-w-7xl mx-auto space-y-6">
      <header className="border-b pb-4 mb-6 flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">سجل المعرفة والأعراف الموثقة</h1>
          <p className="text-sm text-slate-600 mt-1">
            استعراض وتصفية السجلات والأعراف الموثقة مع تتبع المصادر ومستوى الأدلة ونطاق التطبيق.
          </p>
        </div>
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-xs text-amber-800 max-w-md">
          تنبيه: النظام مساعد استشاري ولا يقدم أحكامًا قبلية أو نهائية. جميع البيانات تخضع للتوثيق والتحقيق.
        </div>
      </header>

      {/* Filter and Search Bar */}
      <div className="bg-white p-4 rounded-xl shadow-sm border border-slate-200 flex flex-wrap gap-4 items-center">
        <div className="flex flex-col space-y-1 flex-1 min-w-[200px]">
          <label className="text-xs font-semibold text-slate-700">البحث:</label>
          <input
            type="text"
            placeholder="ابحث عن عرف أو وصف أو نطاق..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="px-3 py-1.5 border border-slate-300 rounded-md text-sm focus:ring-2 focus:ring-emerald-500"
          />
        </div>

        <div className="flex flex-col space-y-1">
          <label className="text-xs font-semibold text-slate-700">مستوى الأدلة / حالة التوثيق:</label>
          <select
            value={filterEvidence}
            onChange={(e) => setFilterEvidence(e.target.value)}
            className="px-3 py-1.5 border border-slate-300 rounded-md text-sm focus:ring-2 focus:ring-emerald-500"
          >
            <option value="">جميع المستويات</option>
            <option value="VERIFIED">موثق (VERIFIED)</option>
            <option value="SUPPORTED">مدعوم (SUPPORTED)</option>
            <option value="LOCAL_PRACTICE">ممارسة محلية (LOCAL_PRACTICE)</option>
            <option value="UNDER_REVIEW">قيد المراجعة (UNDER_REVIEW)</option>
            <option value="DISPUTED">متعارض (DISPUTED)</option>
            <option value="UNVERIFIED">غير موثق (UNVERIFIED)</option>
            <option value="DEMO">تجريبي (DEMO)</option>
            <option value="ARCHIVED">مؤرشف (ARCHIVED)</option>
          </select>
        </div>

        <div className="flex flex-col space-y-1">
          <label className="text-xs font-semibold text-slate-700">النطاق الجغرافي:</label>
          <input
            type="text"
            placeholder="مثال: صنعاء، عدن..."
            value={filterGeo}
            onChange={(e) => setFilterGeo(e.target.value)}
            className="px-3 py-1.5 border border-slate-300 rounded-md text-sm focus:ring-2 focus:ring-emerald-500"
          />
        </div>

        <button
          onClick={loadCustoms}
          className="mr-auto px-4 py-2 bg-slate-800 text-white rounded-md text-sm hover:bg-slate-700 transition"
        >
          تحديث السجلات
        </button>
      </div>

      {/* Main Content Area */}
      {loading ? (
        <div className="p-12 text-center text-slate-500">جاري تحميل قاعدة المعرفة...</div>
      ) : filteredCustoms.length === 0 ? (
        <div className="p-12 bg-white rounded-xl shadow-sm border border-slate-200 text-center space-y-3">
          <div className="text-3xl">📜</div>
          <h3 className="text-lg font-semibold text-slate-800">لا توجد معرفة موثقة معتمدة حاليًا.</h3>
          <p className="text-sm text-slate-500 max-w-lg mx-auto">
            قاعدة المعرفة الإنتاجية خالية أو لا تطابق خيارات التصفية الحالية. يتم إدخال الأعراف فقط عبر مصادر موثقة ومراجعة بشريًا.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* List of Knowledge Entries */}
          <div className="md:col-span-1 space-y-3 max-h-[70vh] overflow-y-auto pl-2">
            {filteredCustoms.map((c) => (
              <div
                key={c.id}
                onClick={() => setSelectedCustom(c)}
                className={`p-4 rounded-xl border transition cursor-pointer ${
                  selectedCustom?.id === c.id
                    ? "bg-emerald-50 border-emerald-500 shadow-sm"
                    : "bg-white border-slate-200 hover:border-slate-300"
                }`}
              >
                <div className="flex justify-between items-start mb-2">
                  <span className="font-semibold text-slate-900 text-sm">{c.reference_name || `عرف #${c.id}`}</span>
                  <span
                    className={`px-2 py-0.5 rounded text-xs border font-medium ${getEvidenceBadgeClass(
                      c.evidence_level
                    )}`}
                  >
                    {getEvidenceLabel(c.evidence_level)}
                  </span>
                </div>
                <p className="text-xs text-slate-600 line-clamp-2 mb-2">{c.description}</p>
                <div className="flex justify-between items-center text-[11px] text-slate-400">
                  <span>النطاق: {c.geographic_scope || "عام"}</span>
                  <span>الثقة: {(c.documentation_confidence * 100).toFixed(0)}%</span>
                </div>
              </div>
            ))}
          </div>

          {/* Knowledge Entry Detail Modal / Panel */}
          <div className="md:col-span-2 bg-white p-6 rounded-xl shadow-sm border border-slate-200">
            {selectedCustom ? (
              <div className="space-y-6">
                <div className="border-b pb-4 flex justify-between items-start">
                  <div>
                    <h2 className="text-xl font-bold text-slate-900">
                      {selectedCustom.reference_name || `سجل عرفي #${selectedCustom.id}`}
                    </h2>
                    <p className="text-xs text-slate-500 mt-1">توصية مبنية على قاعدة المعرفة الموثقة</p>
                  </div>
                  <span
                    className={`px-3 py-1 rounded-md text-xs border font-semibold ${getEvidenceBadgeClass(
                      selectedCustom.evidence_level
                    )}`}
                  >
                    {getEvidenceLabel(selectedCustom.evidence_level)}
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-4 text-xs">
                  <div className="bg-slate-50 p-3 rounded-lg">
                    <span className="font-semibold text-slate-700 block mb-1">اسم المرجعية:</span>
                    <span className="text-slate-900">{selectedCustom.reference_name || "—"}</span>
                  </div>
                  <div className="bg-slate-50 p-3 rounded-lg">
                    <span className="font-semibold text-slate-700 block mb-1">النطاق الجغرافي:</span>
                    <span className="text-slate-900">{selectedCustom.geographic_scope || "غير محدد (عام)"}</span>
                  </div>
                  <div className="bg-slate-50 p-3 rounded-lg">
                    <span className="font-semibold text-slate-700 block mb-1">المجتمع:</span>
                    <span className="text-slate-900">{selectedCustom.community_scope || "عام"}</span>
                  </div>
                  <div className="bg-slate-50 p-3 rounded-lg">
                    <span className="font-semibold text-slate-700 block mb-1">مستوى التوافق:</span>
                    <span className="text-slate-900">{selectedCustom.agreement_level || "—"}</span>
                  </div>
                </div>

                <div>
                  <h4 className="text-xs font-bold text-slate-800 mb-1">وصف العرف:</h4>
                  <p className="text-xs text-slate-700 bg-slate-50 p-3 rounded-lg leading-relaxed">
                    {selectedCustom.description}
                  </p>
                </div>

                <div>
                  <h4 className="text-xs font-bold text-slate-800 mb-1">شروط التطبيق:</h4>
                  <p className="text-xs text-slate-700 bg-slate-50 p-3 rounded-lg leading-relaxed">
                    {selectedCustom.conditions_of_application}
                  </p>
                </div>

                {selectedCustom.exceptions && selectedCustom.exceptions.length > 0 && (
                  <div>
                    <h4 className="text-xs font-bold text-slate-800 mb-1">الاستثناءات:</h4>
                    <ul className="list-disc list-inside text-xs text-slate-700 bg-slate-50 p-3 rounded-lg space-y-1">
                      {selectedCustom.exceptions.map((ex: any, idx: number) => (
                        <li key={idx}>
                          {ex.exception_desc} (التجاوز: {ex.logic_override})
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="grid grid-cols-3 gap-3 text-xs">
                  <div className="bg-slate-50 p-3 rounded-lg">
                    <span className="font-semibold text-slate-700 block mb-1">الفترة التاريخية:</span>
                    <span className="text-slate-900">{selectedCustom.historical_period || "معاصر"}</span>
                  </div>
                  <div className="bg-slate-50 p-3 rounded-lg">
                    <span className="font-semibold text-slate-700 block mb-1">درجة الثقة في التوثيق:</span>
                    <span className="text-slate-900">
                      {(selectedCustom.documentation_confidence * 100).toFixed(0)}%
                    </span>
                  </div>
                  <div className="bg-slate-50 p-3 rounded-lg">
                    <span className="font-semibold text-slate-700 block mb-1">المراجع والمراجعة:</span>
                    <span className="text-slate-900">
                      {selectedCustom.reviewer || "—"} ({selectedCustom.review_date || "قيد التقييم"})
                    </span>
                  </div>
                </div>

                {selectedCustom.conflicting_sources && selectedCustom.conflicting_sources.length > 0 && (
                  <div className="bg-rose-50 border border-rose-200 p-3 rounded-lg">
                    <h4 className="text-xs font-bold text-rose-800 mb-1">المراجع المتعارضة (Disputed Sources):</h4>
                    <p className="text-xs text-rose-700">{selectedCustom.conflicting_sources.join("، ")}</p>
                  </div>
                )}

                {selectedCustom.provenance && selectedCustom.provenance.length > 0 && (
                  <div>
                    <h4 className="text-xs font-bold text-slate-800 mb-2">المصدر الموثق والصلة (Provenance):</h4>
                    <div className="space-y-2">
                      {selectedCustom.provenance.map((p: any, idx: number) => (
                        <div key={idx} className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-xs">
                          <div className="font-semibold text-slate-800">{p.source_title || `مصدر #${p.source_id}`}</div>
                          <div className="text-slate-500 text-[11px] mt-0.5">
                            النوع: {p.relationship_type} | الصفحات/القسم: {p.page_section || "عام"}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="text-center py-20 text-slate-400 text-sm">
                اختر عرفًا أو سجلاً من القائمة لعرض كامل بيانات التوثيق والأدلة والمراجع.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default KnowledgeBase;
