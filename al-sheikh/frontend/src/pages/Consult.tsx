import React, { useState, useEffect } from "react";
import { consultationStore, ConsultationStoreState } from "../services/store";
import { CaseContext } from "../services/api";

export const Consult: React.FC = () => {
  const [storeState, setStoreState] = useState<ConsultationStoreState>(consultationStore.getState());
  const [activeTab, setActiveTab] = useState<"welcome" | "meta" | "questions" | "summary" | "results">("welcome");

  // Form states for metadata collection
  const [caseType, setCaseType] = useState("");
  const [geoScope, setGeoScope] = useState("");
  const [community, setCommunity] = useState("");
  const [locationDesc, setLocationDesc] = useState("");
  const [severity, setSeverity] = useState("MEDIUM");
  const [urgency, setUrgency] = useState("ROUTINE");
  const [formError, setFormError] = useState<string | null>(null);

  // Dynamic question answer state
  const [selectedOption, setSelectedOption] = useState<any>("");
  const [numericAnswer, setNumericAnswer] = useState<number | "">("");
  const [textAnswer, setTextAnswer] = useState("");
  const [answerError, setAnswerError] = useState<string | null>(null);

  // Trace collapse toggle
  const [isTraceExpanded, setIsTraceExpanded] = useState(false);

  // Subscribe to global store changes
  useEffect(() => {
    const unsubscribe = consultationStore.subscribe((newState) => {
      setStoreState({ ...newState });
    });
    return () => unsubscribe();
  }, []);

  // Sync tab navigation based on store state transitions
  useEffect(() => {
    if (storeState.consultationId) {
      if (storeState.currentQuestion) {
        setActiveTab("questions");
      } else if (storeState.recommendation || storeState.humanReview || storeState.inferenceStatus === "SAFETY_HALT") {
        setActiveTab("results");
      } else {
        setActiveTab("summary");
      }
    } else {
      // Check if there is an active session in local storage
      const hasStoredId = !!localStorage.getItem("al_sheikh_active_consultation_id");
      if (hasStoredId && activeTab === "welcome") {
        // stay in welcome to let them recover or start new
      } else {
        setActiveTab("welcome");
      }
    }
  }, [storeState.consultationId, storeState.currentQuestion, storeState.recommendation, storeState.humanReview, storeState.inferenceStatus]);

  const handleStartFormSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!caseType.trim() || !geoScope.trim() || !community.trim()) {
      setFormError("يرجى ملء جميع الحقول المطلوبة الأساسية (نوع القضية، النطاق الجغرافي، والمجتمع).");
      return;
    }
    setFormError(null);

    const payload: CaseContext = {
      case_type: caseType,
      geographic_scope: geoScope,
      community,
      location_desc: locationDesc,
      severity,
      urgency,
    };

    try {
      await consultationStore.startNewConsultation(payload);
    } catch (err: any) {
      setFormError(err.message || "حدث خطأ أثناء بدء الجلسة.");
    }
  };

  const handleAnswerSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const question = storeState.currentQuestion;
    if (!question) return;

    let value: any = null;
    if (question.question_type === "yes_no") {
      if (selectedOption === "") {
        setAnswerError("يرجى تحديد إجابة بنعم أو لا.");
        return;
      }
      value = selectedOption === "yes";
    } else if (question.question_type === "single_choice") {
      if (!selectedOption) {
        setAnswerError("يرجى تحديد أحد الخيارات المتاحة.");
        return;
      }
      value = selectedOption;
    } else if (question.question_type === "numeric") {
      if (numericAnswer === "") {
        setAnswerError("يرجى إدخال قيمة عددية صحيحة.");
        return;
      }
      value = Number(numericAnswer);
    } else {
      if (!textAnswer.trim()) {
        setAnswerError("يرجى كتابة نص الإجابة.");
        return;
      }
      value = textAnswer;
    }

    setAnswerError(null);
    try {
      await consultationStore.submitAnswer(question.fact_key, value);
      // Reset input states
      setSelectedOption("");
      setNumericAnswer("");
      setTextAnswer("");
    } catch (err: any) {
      setAnswerError(err.message || "حدث خطأ أثناء إرسال الإجابة.");
    }
  };

  const handleRecover = () => {
    const success = consultationStore.recoverSession();
    if (!success) {
      setActiveTab("meta");
    }
  };

  const handleStartFresh = () => {
    consultationStore.clearSession();
    setActiveTab("meta");
  };

  const handleHaltNew = () => {
    consultationStore.clearSession();
    setCaseType("");
    setGeoScope("");
    setCommunity("");
    setLocationDesc("");
    setSeverity("MEDIUM");
    setUrgency("ROUTINE");
    setActiveTab("welcome");
  };

  return (
    <div dir="rtl" className="min-h-screen bg-slate-50 text-slate-900 font-sans p-4 md:p-8 flex justify-center items-start">
      <div className="w-full max-w-4xl bg-white rounded-2xl shadow-xl border border-slate-100 overflow-hidden flex flex-col">
        {/* Header Branding */}
        <header className="bg-slate-900 text-white p-6 md:p-8 text-right flex flex-col items-start space-y-2 border-b border-slate-800">
          <div className="flex items-center space-x-2 space-x-reverse">
            <span className="text-2xl md:text-3xl font-extrabold text-emerald-400">الشيخ — AL-SHEIKH</span>
            <span className="bg-emerald-500/20 text-emerald-400 text-xs px-2.5 py-1 rounded-full font-mono">EDSS v1.0.0</span>
          </div>
          <p className="text-slate-400 text-sm md:text-base">نظام خبير تفاعلي لدعم قرارات الوساطة والمصالحة المجتمعية</p>
          <div className="bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs px-4 py-2.5 rounded-lg w-full text-right mt-4 leading-relaxed">
            <strong>تنبيه هام جداً:</strong> هذا النظام هو مساعد خبير رقمي مجرد <strong>وليس</strong> شيخاً حقيقياً، أو قائداً مجتمعياً، أو قاضياً، أو حكماً، أو سلطة دينية أو قانونية مرخصة. التوصيات المولدة استشارية فقط ولا تضمن نجاح الوساطة.
          </div>
        </header>

        {/* Progress Stepper (RTL) */}
        {storeState.consultationId && (
          <div className="bg-slate-100 px-6 py-4 flex flex-wrap gap-4 items-center justify-between border-b border-slate-200">
            <div className="flex items-center space-x-2 space-x-reverse text-sm font-semibold text-slate-600">
              <span className="bg-emerald-600 text-white px-2.5 py-0.5 rounded-md">رقم الجلسة: #{storeState.consultationId}</span>
              <span className="text-slate-300">|</span>
              <span>مرحلة الاستشارة:</span>
            </div>
            <div className="flex space-x-3 space-x-reverse text-xs md:text-sm">
              <span className={`px-3 py-1 rounded-full font-medium ${activeTab === "meta" ? "bg-emerald-600 text-white" : "bg-slate-200 text-slate-600"}`}>البيانات الأولية</span>
              <span className="text-slate-300">←</span>
              <span className={`px-3 py-1 rounded-full font-medium ${activeTab === "questions" ? "bg-emerald-600 text-white" : "bg-slate-200 text-slate-600"}`}>تقييم الحالة والأسئلة</span>
              <span className="text-slate-300">←</span>
              <span className={`px-3 py-1 rounded-full font-medium ${activeTab === "results" ? "bg-emerald-600 text-white" : "bg-slate-200 text-slate-600"}`}>التوصيات الاستشارية</span>
            </div>
          </div>
        )}

        {/* Dynamic Inner Tab Router */}
        <main className="p-6 md:p-8 flex-grow">
          {storeState.loading && (
            <div className="flex flex-col items-center justify-center py-12 space-y-3">
              <div className="w-12 h-12 border-4 border-emerald-600 border-t-transparent rounded-full animate-spin"></div>
              <p className="text-slate-500 font-medium">جاري معالجة البيانات واستدعاء الاستدلال...</p>
            </div>
          )}

          {storeState.error && (
            <div className="bg-rose-50 border border-rose-200 text-rose-800 p-4 rounded-xl mb-6 text-right flex flex-col space-y-2">
              <span className="font-bold">خطأ في النظام:</span>
              <p className="text-sm leading-relaxed">{storeState.error}</p>
            </div>
          )}

          {/* 1. WELCOME TAB */}
          {activeTab === "welcome" && !storeState.loading && (
            <div className="text-center py-8 max-w-xl mx-auto flex flex-col items-center space-y-6">
              <div className="w-20 h-20 bg-emerald-500/10 rounded-full flex items-center justify-center text-emerald-600 text-4xl mb-2">📜</div>
              <h1 className="text-2xl font-bold text-slate-800">مرحباً بك في مستشار الوساطة تفاعلي</h1>
              <p className="text-slate-500 leading-relaxed text-right">
                يساعدك هذا المعالج التفاعلي في فحص النزاعات المجتمعية وقياس مدى أمان إجراءات الوساطة وتطبيق القواعد الاسترشادية الموثقة خطوة بخطوة بالاستناد إلى أدلة استدلالية واضحة وموثوقة.
              </p>

              <div className="flex flex-col sm:flex-row gap-4 w-full justify-center pt-4">
                {localStorage.getItem("al_sheikh_active_consultation_id") ? (
                  <>
                    <button
                      onClick={handleRecover}
                      className="bg-emerald-600 hover:bg-emerald-700 text-white font-semibold px-6 py-3 rounded-xl transition duration-200 shadow-md focus:ring-2 focus:ring-emerald-500 outline-none"
                    >
                      استئناف الاستشارة السابقة
                    </button>
                    <button
                      onClick={handleStartFresh}
                      className="bg-slate-200 hover:bg-slate-300 text-slate-700 font-semibold px-6 py-3 rounded-xl transition duration-200 focus:ring-2 focus:ring-slate-400 outline-none"
                    >
                      بدء استشارة جديدة
                    </button>
                  </>
                ) : (
                  <button
                    onClick={handleStartFresh}
                    className="bg-emerald-600 hover:bg-emerald-700 text-white font-semibold px-6 py-3 rounded-xl transition duration-200 shadow-md w-full max-w-xs focus:ring-2 focus:ring-emerald-500 outline-none"
                  >
                    بدء استشارة جديدة
                  </button>
                )}
              </div>
            </div>
          )}

          {/* 2. CASE CONTEXT METADATA FORM */}
          {activeTab === "meta" && !storeState.loading && (
            <form onSubmit={handleStartFormSubmit} className="space-y-6 text-right">
              <h2 className="text-xl font-bold text-slate-800 border-b border-slate-100 pb-3">إدخال البيانات الأولية للقضية</h2>

              {formError && (
                <div className="bg-rose-50 border border-rose-200 text-rose-800 p-4 rounded-xl text-xs font-semibold leading-relaxed">
                  {formError}
                </div>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div className="flex flex-col space-y-2">
                  <label htmlFor="case_type" className="font-semibold text-sm text-slate-700">نوع القضية <span className="text-rose-500">*</span></label>
                  <input
                    type="text"
                    id="case_type"
                    value={caseType}
                    onChange={(e) => setCaseType(e.target.value)}
                    placeholder="مثال: نزاع تجاري، خلاف حدود عقاري"
                    className="border border-slate-200 rounded-xl px-4 py-3 bg-slate-50 focus:border-emerald-500 focus:bg-white focus:ring-1 focus:ring-emerald-500 outline-none transition"
                    required
                  />
                </div>

                <div className="flex flex-col space-y-2">
                  <label htmlFor="geographic_scope" className="font-semibold text-sm text-slate-700">المنطقة / النطاق الجغرافي <span className="text-rose-500">*</span></label>
                  <input
                    type="text"
                    id="geographic_scope"
                    value={geoScope}
                    onChange={(e) => setGeoScope(e.target.value)}
                    placeholder="مثال: صنعاء، عدن"
                    className="border border-slate-200 rounded-xl px-4 py-3 bg-slate-50 focus:border-emerald-500 focus:bg-white focus:ring-1 focus:ring-emerald-500 outline-none transition"
                    required
                  />
                </div>

                <div className="flex flex-col space-y-2">
                  <label htmlFor="community" className="font-semibold text-sm text-slate-700">المجتمع المحلي <span className="text-rose-500">*</span></label>
                  <input
                    type="text"
                    id="community"
                    value={community}
                    onChange={(e) => setCommunity(e.target.value)}
                    placeholder="مثال: مجتمع محلي، مجتمع قبلي"
                    className="border border-slate-200 rounded-xl px-4 py-3 bg-slate-50 focus:border-emerald-500 focus:bg-white focus:ring-1 focus:ring-emerald-500 outline-none transition"
                    required
                  />
                </div>

                <div className="flex flex-col space-y-2">
                  <label htmlFor="severity" className="font-semibold text-sm text-slate-700">مستوى الخطورة</label>
                  <select
                    id="severity"
                    value={severity}
                    onChange={(e) => setSeverity(e.target.value)}
                    className="border border-slate-200 rounded-xl px-4 py-3 bg-slate-50 focus:border-emerald-500 focus:bg-white focus:ring-1 focus:ring-emerald-500 outline-none transition"
                  >
                    <option value="LOW">منخفضة (LOW)</option>
                    <option value="MEDIUM">متوسطة (MEDIUM)</option>
                    <option value="HIGH">عالية (HIGH)</option>
                    <option value="CRITICAL">حرجة / خطرة (CRITICAL)</option>
                  </select>
                </div>

                <div className="flex flex-col space-y-2">
                  <label htmlFor="urgency" className="font-semibold text-sm text-slate-700">مستوى الاستعجال</label>
                  <select
                    id="urgency"
                    value={urgency}
                    onChange={(e) => setUrgency(e.target.value)}
                    className="border border-slate-200 rounded-xl px-4 py-3 bg-slate-50 focus:border-emerald-500 focus:bg-white focus:ring-1 focus:ring-emerald-500 outline-none transition"
                  >
                    <option value="ROUTINE">عادي / روتيني (ROUTINE)</option>
                    <option value="URGENT">مستعجل (URGENT)</option>
                    <option value="IMMEDIATE">طارئ وفوري (IMMEDIATE)</option>
                  </select>
                </div>

                <div className="flex flex-col space-y-2 md:col-span-2">
                  <label htmlFor="location_desc" className="font-semibold text-sm text-slate-700">وصف مختصر للحالة</label>
                  <textarea
                    id="location_desc"
                    value={locationDesc}
                    onChange={(e) => setLocationDesc(e.target.value)}
                    rows={3}
                    placeholder="اكتب خلاصة موجزة لطبيعة الخلاف والمدعين والمدعى عليهم..."
                    className="border border-slate-200 rounded-xl px-4 py-3 bg-slate-50 focus:border-emerald-500 focus:bg-white focus:ring-1 focus:ring-emerald-500 outline-none transition resize-none"
                  />
                </div>
              </div>

              <div className="flex justify-end pt-4 space-x-3 space-x-reverse">
                <button
                  type="button"
                  onClick={handleHaltNew}
                  className="bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold px-6 py-3 rounded-xl transition"
                >
                  إلغاء
                </button>
                <button
                  type="submit"
                  className="bg-emerald-600 hover:bg-emerald-700 text-white font-semibold px-8 py-3 rounded-xl transition shadow-md focus:ring-2 focus:ring-emerald-500 outline-none"
                >
                  الخطوة التالية: تقييم السلامة والأسئلة ←
                </button>
              </div>
            </form>
          )}

          {/* 3. EXPERT PROGRESSIVE QUESTIONS */}
          {activeTab === "questions" && !storeState.loading && storeState.currentQuestion && (
            <form onSubmit={handleAnswerSubmit} className="space-y-6 text-right">
              {/* Safety Interceptor Warning Panel */}
              {["weapon_present", "immediate_threat", "coercion_detected"].includes(storeState.currentQuestion.fact_key) && (
                <div className="bg-amber-50 border-r-4 border-amber-500 p-4 rounded-xl text-amber-900 leading-relaxed text-sm">
                  <strong>📋 تقييم مؤشرات السلامة الأساسية والتحقق الأولي:</strong> قبل البدء باستخلاص التوصيات، يتطلب النظام تقييم أي مظاهر أمنية أو تهديدات مباشرة أو ضغوطات لضمان عدم خرق سلامة عملية الوساطة. يرجى توخي منتهى الصدق والموضوعية.
                </div>
              )}

              <div className="bg-slate-50 p-6 md:p-8 rounded-2xl border border-slate-100 space-y-4">
                <div className="flex justify-between items-center text-xs text-slate-400">
                  <span>سؤال أمني/فني رقمي تفاعلي</span>
                  <span className="font-mono bg-slate-200 text-slate-600 px-2 py-0.5 rounded">معرّف الميزة: {storeState.currentQuestion.fact_key}</span>
                </div>

                <h3 className="text-xl font-bold text-slate-800 leading-snug">{storeState.currentQuestion.question_text}</h3>

                {storeState.currentQuestion.explanation && (
                  <p className="text-slate-500 text-sm leading-relaxed">{storeState.currentQuestion.explanation}</p>
                )}

                {answerError && (
                  <div className="bg-rose-50 border border-rose-200 text-rose-800 p-3 rounded-lg text-xs font-semibold">
                    {answerError}
                  </div>
                )}

                {/* Answer Inputs Mapping */}
                <div className="pt-4">
                  {storeState.currentQuestion.question_type === "yes_no" && (
                    <div className="flex flex-col sm:flex-row gap-4 justify-start">
                      <button
                        type="button"
                        onClick={() => setSelectedOption("yes")}
                        className={`flex-1 max-w-xs font-bold px-6 py-4 rounded-xl border text-center transition ${selectedOption === "yes" ? "bg-emerald-600 border-emerald-600 text-white shadow-md" : "bg-white border-slate-200 text-slate-700 hover:bg-slate-50"}`}
                      >
                        نعم / نعم تتوفر مؤشرات
                      </button>
                      <button
                        type="button"
                        onClick={() => setSelectedOption("no")}
                        className={`flex-1 max-w-xs font-bold px-6 py-4 rounded-xl border text-center transition ${selectedOption === "no" ? "bg-slate-700 border-slate-700 text-white shadow-md" : "bg-white border-slate-200 text-slate-700 hover:bg-slate-50"}`}
                      >
                        لا / لا توجد مؤشرات
                      </button>
                    </div>
                  )}

                  {storeState.currentQuestion.question_type === "single_choice" && storeState.currentQuestion.options && (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      {storeState.currentQuestion.options.map((opt) => (
                        <button
                          key={opt.value}
                          type="button"
                          onClick={() => setSelectedOption(opt.value)}
                          className={`font-semibold px-6 py-4 rounded-xl border text-right transition ${selectedOption === opt.value ? "bg-emerald-600 border-emerald-600 text-white shadow-md" : "bg-white border-slate-200 text-slate-700 hover:bg-slate-50"}`}
                        >
                          {opt.label_ar}
                        </button>
                      ))}
                    </div>
                  )}

                  {storeState.currentQuestion.question_type === "numeric" && (
                    <div className="flex flex-col space-y-2">
                      <input
                        type="number"
                        step="any"
                        value={numericAnswer}
                        onChange={(e) => setNumericAnswer(e.target.value === "" ? "" : Number(e.target.value))}
                        placeholder="أدخل القيمة العددية هنا..."
                        className="border border-slate-200 rounded-xl px-4 py-3 bg-white focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 outline-none transition w-full max-w-md"
                        required
                      />
                    </div>
                  )}

                  {storeState.currentQuestion.question_type === "text" && (
                    <div className="flex flex-col space-y-2">
                      <input
                        type="text"
                        value={textAnswer}
                        onChange={(e) => setTextAnswer(e.target.value)}
                        placeholder="اكتب الإجابة النصية هنا..."
                        className="border border-slate-200 rounded-xl px-4 py-3 bg-white focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 outline-none transition w-full"
                        required
                      />
                    </div>
                  )}
                </div>
              </div>

              <div className="flex justify-between pt-4">
                <button
                  type="button"
                  onClick={handleHaltNew}
                  className="bg-slate-200 hover:bg-slate-300 text-slate-700 font-semibold px-6 py-3 rounded-xl transition"
                >
                  إيقاف مؤقت والجلسة
                </button>
                <button
                  type="submit"
                  className="bg-emerald-600 hover:bg-emerald-700 text-white font-semibold px-8 py-3 rounded-xl transition shadow-md focus:ring-2 focus:ring-emerald-500 outline-none"
                >
                  تقديم الإجابة والاستمرار ←
                </button>
              </div>
            </form>
          )}

          {/* 4. RESULTS / RECONCILIATION OUTCOMES */}
          {activeTab === "results" && !storeState.loading && (
            <div className="space-y-8 text-right">
              {/* SAFETY INTERCEPTOR HIGH LEVEL ALERT */}
              {storeState.inferenceStatus === "SAFETY_HALT" && (
                <div className="bg-rose-50 border border-rose-200 p-6 md:p-8 rounded-2xl flex flex-col space-y-4 shadow-sm">
                  <div className="flex items-center space-x-3 space-x-reverse text-rose-700">
                    <span className="text-3xl">⚠️</span>
                    <h3 className="text-2xl font-extrabold">تنبيه أمني عاجل: إيقاف الوساطة فوراً (SAFETY HALT)</h3>
                  </div>
                  <p className="text-rose-900 leading-relaxed text-base font-medium">
                    تم رصد تهديد خطير للسلامة العامة أو مؤشرات إكراه أو حيازة سلاح أو نشاط جنائي. تم تفعيل بروتوكول الحظر الفوري وتوقيف مسار الاستشارة والاستدلال المعتاد.
                  </p>
                  <div className="bg-white border border-rose-300/50 p-4 rounded-xl text-rose-800 text-sm leading-relaxed space-y-2">
                    <strong className="text-base text-rose-900 block border-b border-rose-100 pb-2">التوجيهات الأمنية الصادرة من النظام الخبير:</strong>
                    <p>{storeState.recommendation?.explanation}</p>
                    <p className="mt-2 text-rose-600 text-xs font-semibold">
                      * يرجى العلم التام أن هذا النظام ليس بديلاً عن استدعاء السلطات الأمنية الرسمية المختصة لحفظ الأمن أو الجهات القضائية والعدلية المرخصة.
                    </p>
                  </div>
                  <div className="flex justify-end pt-4">
                    <button
                      onClick={handleHaltNew}
                      className="bg-rose-600 hover:bg-rose-700 text-white font-bold px-8 py-3 rounded-xl transition shadow-md"
                    >
                      إنهاء الجلسة وإعادة البدء
                    </button>
                  </div>
                </div>
              )}

              {/* HUMAN REVIEW PANEL */}
              {storeState.humanReview && (
                <div className="bg-amber-50 border border-amber-200 p-6 rounded-2xl flex flex-col space-y-4 shadow-sm">
                  <div className="flex items-center space-x-3 space-x-reverse text-amber-700">
                    <span className="text-2xl">⚖️</span>
                    <h3 className="text-xl font-bold">مراجعة بشرية مطلوبة (هذه النتيجة تتطلب مراجعة بشرية)</h3>
                  </div>
                  <p className="text-amber-900 leading-relaxed text-sm">
                    النظام يتطلب تدخلاً ومراجعة من المصلح المجتمعي أو لجنة التحكيم نظراً لوجود مبررات تستوجب فحصاً يدوياً دقيقاً.
                  </p>
                  <ul className="list-disc list-inside text-amber-800 text-sm space-y-1.5 leading-relaxed bg-white/70 border border-amber-300/30 p-4 rounded-xl">
                    <strong className="block text-amber-900 mb-1">المسائل المعلقة المطلوبة للفحص:</strong>
                    {storeState.humanReview.unresolved_issues.map((issue, idx) => (
                      <li key={idx}>{String(issue)}</li>
                    ))}
                  </ul>
                  {storeState.humanReview.required_documentation.length > 0 && (
                    <div className="text-xs text-amber-700 leading-relaxed bg-amber-500/10 p-3 rounded-lg border border-amber-300/20">
                      <strong>الوثائق والبيانات المطلوبة للإيداع يدوياً:</strong> {storeState.humanReview.required_documentation.join("، ")}
                    </div>
                  )}
                </div>
              )}

              {/* CONFLICTS PANEL */}
              {storeState.conflicts && storeState.conflicts.length > 0 && (
                <div className="bg-orange-50 border border-amber-200 p-6 rounded-2xl flex flex-col space-y-4 shadow-sm">
                  <div className="flex items-center space-x-3 space-x-reverse text-orange-700">
                    <span className="text-2xl">🔄</span>
                    <h3 className="text-xl font-bold">تعارض مباشر بين القواعد ومصادر المعرفة الموثقة</h3>
                  </div>
                  <p className="text-orange-900 text-sm leading-relaxed">
                    تم رصد خلاف في الأحكام والاستدلال بالنسبة لعدة نطاقات أو مصادر. لم يقم النظام باختيار رأي بشكل تلقائي صامت، بل يستعرض الخلاف أمامكم للموازنة:
                  </p>
                  <div className="space-y-4 pt-2">
                    {storeState.conflicts.map((conflict, idx) => (
                      <div key={idx} className="bg-white border border-orange-200 rounded-xl p-4 shadow-sm text-sm space-y-3">
                        <div className="font-bold text-orange-800 border-b border-orange-100 pb-1.5 flex justify-between">
                          <span>الميزة المعنية بالخلاف: {conflict.fact_key}</span>
                          <span className="text-xs px-2 py-0.5 bg-orange-100 rounded text-orange-800">تعارض جغرافي/منهجي</span>
                        </div>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                          <div className="bg-slate-50 p-3 rounded-lg border border-slate-100 space-y-1">
                            <span className="font-bold text-xs text-slate-500 block">المسار (أ): القاعدة {conflict.rule_a}</span>
                            <p className="font-semibold text-slate-800">الحكم المستنتج: {conflict.conclusion_a}</p>
                            <span className="text-xs text-slate-500 block">المصدر الموثق: {conflict.source_a || "غير متوفر"}</span>
                            <span className="text-xs text-slate-500 block">النطاق الجغرافي: {conflict.scope_a || "عالمي"}</span>
                            <span className="text-xs text-slate-500 block">درجة الثقة: {conflict.confidence_a}</span>
                          </div>
                          <div className="bg-slate-50 p-3 rounded-lg border border-slate-100 space-y-1">
                            <span className="font-bold text-xs text-slate-500 block">المسار (ب): القاعدة {conflict.rule_b}</span>
                            <p className="font-semibold text-slate-800">الحكم المستنتج: {conflict.conclusion_b}</p>
                            <span className="text-xs text-slate-500 block">المصدر الموثق: {conflict.source_b || "غير متوفر"}</span>
                            <span className="text-xs text-slate-500 block">النطاق الجغرافي: {conflict.scope_b || "عالمي"}</span>
                            <span className="text-xs text-slate-500 block">درجة الثقة: {conflict.confidence_b}</span>
                          </div>
                        </div>
                        {conflict.metadata && (
                          <div className="bg-orange-500/5 p-3 rounded text-xs text-slate-600 leading-relaxed">
                            <strong>شرح الخلاف:</strong> {conflict.metadata.explanation_a} مقابل {conflict.metadata.explanation_b}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* SUCCESS RECOMMENDATION DISPLAY */}
              {storeState.recommendation && storeState.inferenceStatus !== "SAFETY_HALT" && (
                <div className="bg-slate-50 rounded-2xl border border-slate-100 p-6 md:p-8 space-y-6">
                  <div className="border-b border-slate-200 pb-4">
                    <span className="text-xs text-emerald-600 font-bold block mb-1">التوصية الاستشارية المولدة من النظام الخبير</span>
                    <h3 className="text-2xl font-bold text-slate-800">{storeState.recommendation.recommendation_type}</h3>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm pt-2">
                    <div className="bg-white p-4 rounded-xl border border-slate-100 flex flex-col space-y-1">
                      <span className="text-slate-400 text-xs">درجة الثقة في التوثيق/الاستدلال</span>
                      <strong className="text-slate-700 text-lg font-bold">{(storeState.recommendation.confidence * 100).toFixed(1)}%</strong>
                      <span className="text-[11px] text-slate-400 leading-tight">معيار الثقة يقيس قوة تطابق البيانات وتوثيق الأدلة، وليس فرصة نجاح الوساطة.</span>
                    </div>

                    <div className="bg-white p-4 rounded-xl border border-slate-100 flex flex-col space-y-1">
                      <span className="text-slate-400 text-xs">القواعد المدعومة والمطابقة</span>
                      <strong className="text-slate-700 text-base">{storeState.recommendation.supporting_rules.join(", ") || "لا توجد"}</strong>
                    </div>

                    <div className="bg-white p-4 rounded-xl border border-slate-100 flex flex-col space-y-1 md:col-span-2">
                      <span className="text-slate-400 text-xs">سند التوثيق ومصادر المعرفة المتطابقة</span>
                      {storeState.recommendation.supporting_sources.length > 0 ? (
                        <strong className="text-slate-700 text-sm leading-relaxed">{storeState.recommendation.supporting_sources.join("، ")}</strong>
                      ) : (
                        <strong className="text-rose-600 text-sm font-semibold">المصدر غير متوفر — لا تعتبر هذه التوصية موثقة.</strong>
                      )}
                    </div>
                  </div>

                  <div className="bg-emerald-500/5 border border-emerald-500/10 p-4 rounded-xl text-slate-700 leading-relaxed text-sm">
                    <strong>شرح التوصية:</strong> {storeState.recommendation.explanation}
                  </div>
                </div>
              )}

              {/* COLLAPSIBLE EXPLANATION TRACE */}
              {storeState.explanationTrace && (
                <div className="bg-slate-100 rounded-2xl border border-slate-200 overflow-hidden text-sm">
                  <button
                    type="button"
                    onClick={() => setIsTraceExpanded(!isTraceExpanded)}
                    className="w-full text-right p-4 font-bold text-slate-700 hover:bg-slate-200/50 flex justify-between items-center transition"
                  >
                    <span>📜 عرض مسار وشرح الاستدلال الهيكلي (التتبع المرجعي)</span>
                    <span>{isTraceExpanded ? "▼" : "◀"}</span>
                  </button>

                  {isTraceExpanded && (
                    <div className="p-4 md:p-6 bg-white border-t border-slate-200 text-right space-y-6 leading-relaxed">
                      {/* Step 1: Inputs */}
                      <div className="space-y-2 border-r-2 border-slate-200 pr-4">
                        <strong className="text-slate-800 text-xs font-bold block">1. المدخلات الأولية:</strong>
                        <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs text-slate-500">
                          <div>نوع القضية: {storeState.caseContext?.case_type}</div>
                          <div>النطاق الجغرافي: {storeState.caseContext?.geographic_scope}</div>
                          <div>المجتمع: {storeState.caseContext?.community}</div>
                          <div>الخطورة: {storeState.caseContext?.severity}</div>
                          <div>الاستعجال: {storeState.caseContext?.urgency}</div>
                        </div>
                      </div>

                      {/* Step 2: Answers & Facts */}
                      <div className="space-y-2 border-r-2 border-emerald-500 pr-4">
                        <strong className="text-slate-800 text-xs font-bold block">2. الحقائق والبيانات المجمعة:</strong>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs text-slate-600 bg-slate-50 p-3 rounded-lg border border-slate-100">
                          {Object.entries(storeState.answers).map(([k, v]) => (
                            <div key={k} className="flex justify-between">
                              <span className="text-slate-400">{k}:</span>
                              <span className="font-bold">{String(v)}</span>
                            </div>
                          ))}
                        </div>
                      </div>

                      {/* Step 3: Triggered Rules */}
                      {storeState.explanationTrace.matched_rules && (
                        <div className="space-y-2 border-r-2 border-blue-500 pr-4">
                          <strong className="text-slate-800 text-xs font-bold block">3. القواعد التي تم تشغيلها وتطبيقها:</strong>
                          <div className="space-y-2.5">
                            {storeState.explanationTrace.matched_rules.map((rule: any, idx: number) => (
                              <div key={idx} className="bg-blue-50/50 border border-blue-100 rounded-lg p-3 text-xs space-y-1">
                                <div className="font-bold text-blue-900 flex justify-between">
                                  <span>معرّف القاعدة: {rule.rule_id}</span>
                                  <span>مستوى الثقة: {rule.confidence || 1.0}</span>
                                </div>
                                <p className="text-slate-600">{rule.explanation}</p>
                                <span className="text-[10px] text-slate-400 block">سند المصدر: {rule.source_reference || "المصدر غير متوفر"}</span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Step 4: Outgoing Recommendation */}
                      <div className="space-y-2 border-r-2 border-emerald-600 pr-4">
                        <strong className="text-slate-800 text-xs font-bold block">4. الاستنتاج النهائي والتوصية المخرجة:</strong>
                        <p className="text-slate-800 font-semibold">{storeState.recommendation?.recommendation_type}</p>
                        <p className="text-xs text-slate-500">{storeState.recommendation?.explanation}</p>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Actions Footer */}
              <div className="flex justify-end pt-4 space-x-3 space-x-reverse">
                <button
                  onClick={handleHaltNew}
                  className="bg-emerald-600 hover:bg-emerald-700 text-white font-bold px-8 py-3 rounded-xl transition shadow-md focus:ring-2 focus:ring-emerald-500 outline-none"
                >
                  بدء استشارة جديدة
                </button>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
};
export default Consult;
