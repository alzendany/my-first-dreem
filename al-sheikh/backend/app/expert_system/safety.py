from typing import Any, Dict, Optional, Tuple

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
