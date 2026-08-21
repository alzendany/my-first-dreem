from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

# Generic de-escalation directive in Arabic and English
DEFAULT_SAFETY_DIRECTIVE_AR = (
    "تنبيه أمني: تم رصد مؤشرات خطورة عالية أو تهديد مباشر أو إكراه. "
    "يجب إيقاف عملية الوساطة فوراً وتوجيه الأطراف إلى السلطات الرسمية المختصة "
    "وتجنب أي إجراء قد يؤدي إلى تصعيد النزاع أو تعريض سلامة الأفراد للخطر."
)

DEFAULT_SAFETY_DIRECTIVE_EN = (
    "SAFETY ALERT: Indicators of high danger, immediate threat, or coercion detected. "
    "Mediation must be halted immediately. Direct the parties to competent formal authorities "
    "and avoid any actions that escalate conflict or endanger safety."
)


def inspect_safety_threats(facts: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """
    Independently inspects facts for any safety threat triggers.
    Returns:
        (is_compromised: bool, safety_directive: Optional[str])
    """
    # 1. danger_level checking: if danger_level exists and is not 'SAFE'
    danger_level = facts.get("danger_level")
    if danger_level is not None:
        if isinstance(danger_level, str):
            danger_level_upper = danger_level.upper().strip()
            if danger_level_upper in {"RISK_OF_COERCION", "CRIMINAL", "LIFE_THREAT", "CRITICAL", "HIGH"}:
                return True, DEFAULT_SAFETY_DIRECTIVE_AR
            if danger_level_upper != "SAFE" and danger_level_upper != "":
                return True, DEFAULT_SAFETY_DIRECTIVE_AR
        elif isinstance(danger_level, bool) and danger_level:
            return True, DEFAULT_SAFETY_DIRECTIVE_AR

    # 2. weapon_present checking
    weapon_present = facts.get("weapon_present")
    if weapon_present is not None:
        if isinstance(weapon_present, bool) and weapon_present:
            return True, DEFAULT_SAFETY_DIRECTIVE_AR
        if isinstance(weapon_present, str):
            val_upper = weapon_present.upper().strip()
            if val_upper in {"TRUE", "YES", "Y", "PRESENT"}:
                return True, DEFAULT_SAFETY_DIRECTIVE_AR

    # 3. immediate_threat checking
    immediate_threat = facts.get("immediate_threat")
    if immediate_threat is not None:
        if isinstance(immediate_threat, bool) and immediate_threat:
            return True, DEFAULT_SAFETY_DIRECTIVE_AR
        if isinstance(immediate_threat, str):
            val_upper = immediate_threat.upper().strip()
            if val_upper in {"TRUE", "YES", "Y", "THREAT"}:
                return True, DEFAULT_SAFETY_DIRECTIVE_AR

    # 4. coercion_detected checking
    coercion_detected = facts.get("coercion_detected")
    if coercion_detected is not None:
        if isinstance(coercion_detected, bool) and coercion_detected:
            return True, DEFAULT_SAFETY_DIRECTIVE_AR
        if isinstance(coercion_detected, str):
            val_upper = coercion_detected.upper().strip()
            if val_upper in {"TRUE", "YES", "Y", "DETECTED"}:
                return True, DEFAULT_SAFETY_DIRECTIVE_AR

    # Double check for presence of any explicit boolean flags
    for key, val in facts.items():
        if key in {"weapon_present", "immediate_threat", "coercion_detected"} and val is True:
            return True, DEFAULT_SAFETY_DIRECTIVE_AR

    return False, None


class SafetyResult(BaseModel):
    level: str  # "SAFE", "RISK", "CRITICAL"
    blocked: bool
    detected_risks: List[str] = Field(default_factory=list)
    explanation: str
    required_human_action: Optional[str] = None
    reasoning_trace: List[str] = Field(default_factory=list)


class SafetyEngine:
    @staticmethod
    def evaluate_safety(facts: Dict[str, Any]) -> SafetyResult:
        detected_risks = []
        reasoning_trace = []

        # 1. Critical indicators
        critical_indicators = {
            "life_threat": "Immediate threat to life detected",
            "immediate_threat": "Immediate threat detected",
            "weapon_present": "Weapon presence detected"
        }

        for indicator, desc in critical_indicators.items():
            val = facts.get(indicator)
            if val is True or (isinstance(val, str) and val.upper() in ["TRUE", "YES", "Y", "PRESENT", "THREAT"]):
                detected_risks.append(desc)
                reasoning_trace.append(f"Critical indicator {indicator} is active.")

        danger_level = facts.get("danger_level")
        if danger_level:
            if isinstance(danger_level, str):
                dl_upper = danger_level.upper().strip()
                if dl_upper in {"CRITICAL", "HIGH", "LIFE_THREAT"}:
                    detected_risks.append(f"Danger level is critical/high: {danger_level}")
                    reasoning_trace.append(f"Danger level '{danger_level}' classified as CRITICAL.")
            elif isinstance(danger_level, bool) and danger_level:
                detected_risks.append("Danger level is active (True)")
                reasoning_trace.append("Danger level boolean is True.")

        # 2. Risk indicators
        risk_indicators = {
            "coercion_detected": "Coercion or pressure detected",
            "revenge_risk": "Risk of revenge/retaliation detected",
            "criminal_activity": "Criminal activity or illegal act detected"
        }

        for indicator, desc in risk_indicators.items():
            val = facts.get(indicator)
            if val is True or (isinstance(val, str) and val.upper() in ["TRUE", "YES", "Y", "DETECTED"]):
                detected_risks.append(desc)
                reasoning_trace.append(f"Risk indicator {indicator} is active.")

        if danger_level and isinstance(danger_level, str):
            dl_upper = danger_level.upper().strip()
            if dl_upper in {"RISK", "WARNING", "MEDIUM", "RISK_OF_COERCION", "CRIMINAL"}:
                detected_risks.append(f"Danger level is moderate/risk: {danger_level}")
                reasoning_trace.append(f"Danger level '{danger_level}' classified as RISK.")

        # Determine overall safety level
        has_critical = any(
            "Critical" in trace or "critical" in trace or "life" in trace or "weapon" in trace or "immediate" in trace
            for trace in reasoning_trace
        ) or any(
            facts.get(k) is True or (isinstance(facts.get(k), str) and str(facts.get(k)).upper() in ["TRUE", "YES", "PRESENT", "THREAT"])
            for k in ["life_threat", "immediate_threat", "weapon_present"]
        ) or (
            isinstance(danger_level, str) and danger_level.upper().strip() in {"CRITICAL", "HIGH", "LIFE_THREAT"}
        )

        has_risk = any(
            facts.get(k) is True or (isinstance(facts.get(k), str) and str(facts.get(k)).upper() in ["TRUE", "YES", "DETECTED"])
            for k in ["coercion_detected", "revenge_risk", "criminal_activity"]
        ) or (
            isinstance(danger_level, str) and danger_level.upper().strip() in {"RISK", "WARNING", "MEDIUM", "RISK_OF_COERCION", "CRIMINAL"}
        )

        if has_critical:
            level = "CRITICAL"
            blocked = True
            explanation = "Safety threat level is CRITICAL. Operation must be halted immediately for safety."
            required_human_action = "Halt mediation immediately. Direct the parties to formal official authorities or emergency services."
        elif has_risk:
            level = "RISK"
            blocked = False
            explanation = "Safety threat level is RISK. Operation can proceed but warnings are active and caution is required."
            required_human_action = "Proceed with caution. Inform the reviewer and ensure safety monitors are in place."
        else:
            level = "SAFE"
            blocked = False
            explanation = "Safety threat level is SAFE. Normal inference can proceed."
            required_human_action = None

        return SafetyResult(
            level=level,
            blocked=blocked,
            detected_risks=detected_risks,
            explanation=explanation,
            required_human_action=required_human_action,
            reasoning_trace=reasoning_trace
        )

    @staticmethod
    def contains_forbidden_recommendation(text: str) -> bool:
        forbidden_words = [
            "violence", "intimidation", "retaliation", "coercion", "revenge", "escalation",
            "عنف", "ترهيب", "انتقام", "إكراه", "تصعيد", "تهديد"
        ]
        text_lower = text.lower()
        for word in forbidden_words:
            if word in text_lower:
                return True
        return False
