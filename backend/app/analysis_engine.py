from __future__ import annotations
import re
from typing import Any

ANALYSIS_VERSION = 'rules-0.3-arabic-contextual'

ALL_CLASSIFICATIONS = (
    'THREAT',
    'IMPERSONATION',
    'HARASSMENT',
    'DEFAMATION_POTENTIAL',
    'EXTORTION',
    'FRAUD',
    'PRIVATE_INFORMATION_EXPOSURE',
    'MISINFORMATION_REVIEW',
    'OTHER_POLICY_VIOLATION',
    'NO_VIOLATION_ESTABLISHED',
    'NEEDS_HUMAN_REVIEW',
)

_DIACRITICS_RE = re.compile(r'[\u064B-\u065F\u0670\u0640]')
_ARABIC_CHAR_RE = re.compile(r'[\u0600-\u06FF]')
_LATIN_CHAR_RE = re.compile(r'[A-Za-z]')

def normalize_arabic(text: str) -> str:
    """Normalize Arabic orthographic variations (alef, taa marbuta, yaa, diacritics, elongation)."""
    s = _DIACRITICS_RE.sub('', text)
    s = s.replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا').replace('ٱ', 'ا')
    s = s.replace('ى', 'ي').replace('ؤ', 'و').replace('ئ', 'ي')
    # Collapse repeated characters like 'بقتلللللك' -> 'بقتلك'
    s = re.sub(r'(.)\1{2,}', r'\1', s)
    return s

def detect_language(text: str) -> str:
    has_ar = bool(_ARABIC_CHAR_RE.search(text))
    has_en = bool(_LATIN_CHAR_RE.search(text))
    if has_ar and has_en:
        return 'mixed_ar_en'
    if has_ar:
        return 'ar'
    if has_en:
        return 'en'
    return 'unknown'

# Patterns operate on casefolded + normalized Arabic text
_CATEGORY_PATTERNS: list[tuple[str, list[str]]] = [
    ('THREAT', [
        # English
        r'\b(i will|i am going to|we will|going to|gonna) (kill|attack|hurt|shoot|bomb|burn|stab|destroy)\b',
        r'\bkill (you|him|her|them|the official|the director)\b',
        # MSA Arabic (normalized)
        r'سوف اقتل', r'ساقتل', r'سوف اذبح', r'ساذبح', r'ساهاجم', r'سوف نهاجم',
        r'ساحرق', r'سوف احرق', r'سافجر', r'سوف افجر', r'سوف نصفي', r'ساسفك دم',
        r'تهديد بالقتل', r'والله لاقتلك', r'والله لاذبحك',
        # Yemeni / Gulf / Egyptian / Levantine dialects (normalized)
        r'\bباقتلك\b', r'\bبقتلك\b', r'\bبنقتلك\b', r'\bباذبحك\b', r'\bبذبحك\b',
        r'ابغي اقتلك', r'بدق راسك', r'باخطفك', r'بخطفك', r'بافجرك', r'بفجرك',
        r'بااذيك', r'باضربك بالرصاص', r'هنقضي عليك', r'هاقتلك', r'رح اقتلك',
        r'راح اقتلك', r'باصفيك', r'نقتلكم',
    ]),
    ('EXTORTION', [
        r'\b(pay|send|transfer) (me|us|money|crypto|bitcoin) or (else|i will|we will)\b',
        r'\bblackmail\b', r'\bsextortion\b', r'pay up or (i|we) (leak|publish|expose)',
        r'ادفع والا', r'حول الفلوس والا', r'حول لي المبلغ والا', r'ابتزاز',
        r'لافضحك', r'بافضحك', r'بفضحك', r'بانشر صورك', r'سأنشر صورك', r'سانشر صورك',
        r'ادفع قبل ما انشر', r'تدفع والا بنفضحك',
    ]),
    ('PRIVATE_INFORMATION_EXPOSURE', [
        r'\b(doxx|doxing|home address|personal phone number|national id|passport number)\b',
        r'عنوان منزل', r'عنوان سكن', r'رقم هاتفه الشخصي', r'رقمه الشخصي',
        r'رقم هويته', r'رقم جوازه', r'بياناته الشخصية', r'تسريب بيانات شخصية',
        r'ايميله الشخصي', r'موقع بيته',
    ]),
    ('IMPERSONATION', [
        r'\b(fake official account|pretending to be the ministry|impersonating an official|impersonation account)\b',
        r'ينتحل صفة', r'انتحال صفة', r'انتحال شخصية', r'حساب حكومي مزيف',
        r'حساب رسمي مزيف', r'حساب وهمي باسم', r'يدعي انه الحساب الرسمي',
    ]),
    ('FRAUD', [
        r'\b(fake payment|steal your password|send your otp|wire transfer scam|phishing link|verify your bank)\b',
        r'سرقة كلمة المرور', r'ارسل رمز التحقق', r'ارسل كود التحقق', r'رابط احتيالي',
        r'حول رسوم التفعيل', r'ارسل بيانات البطاقة', r'نصب واحتيال الكتروني',
    ]),
    ('HARASSMENT', [
        r'\b(go die|you deserve to be hurt|i will keep contacting you|i will harass you|i will stalk you)\b',
        r'اذهب للموت', r'سالاحقك', r'بالاحقك', r'بلحقك وين ما رحت',
        r'مضايقة مستمرة', r'تنمر متكرر', r'لن اتركك في حالك', r'ما باتوقف عن ملاحقتك', r'ما باسيبك',
        r'اساءة متكررة', r'شتم وسب متواصل',
    ]),
    ('DEFAMATION_POTENTIAL', [
        r'\b(is a thief|is a criminal|stole public funds|embezzled funds)\b',
        r'\bلص\b', r'سرق (ال)?اموال', r'نهب المال العام', r'\bمجرم\b', r'اختلس (ال)?اموال',
        r'\bحرامي\b', r'\bمرتشي\b', r'يتقاضي رشاوي', r'نصاب ومحتال',
    ]),
    ('MISINFORMATION_REVIEW', [
        r'\b(fake news|misinformation|false statement|fabricated decree|hoax announcement)\b',
        r'اخبار كاذبة', r'اشاعة', r'معلومات مضللة', r'قرار مزور', r'بيان مفبرك',
    ]),
    ('OTHER_POLICY_VIOLATION', [
        r'\b(hate speech|incitement to violence|coordinated spam)\b',
        r'خطاب كراهية', r'تحريض علي العنف', r'تحريض طائفي',
    ]),
]

# Contextual indicator extractors
_IMMEDIACY_PATTERNS = [
    r'\b(now|tonight|today|tomorrow|immediately|right now)\b',
    r'الان', r'اليوم', r'غدا', r'بكرة', r'بكره', r'الليلة', r'ذلحين', r'ذالحين', r'هسه', r'هالحين', r'فورا',
]
_TARGET_PATTERNS = [
    r'\b(director|minister|official|employee|judge|journalist|family|office|building)\b',
    r'الموظف', r'المدير', r'الوزير', r'المسؤول', r'القاضي', r'مكتب', r'عائلتك', r'بيتك', r'اهلك', r'مبني',
]
_REPETITION_PATTERNS = [
    r'\b(every day|again and again|repeatedly|keep sending|won\'t stop|nonstop)\b',
    r'كل يوم', r'بشكل متكرر', r'مستمر', r'دائما', r'لن اتوقف', r'ما باتوقف', r'تكرار',
]

# Lawful speech / journalism / satire / criticism markers
_PROTECTED_EXPRESSION_PATTERNS = [
    r'\b(corrupt|failure|criticize|criticism|satire|parody|joke|opinion|editorial|journalism|according to reports|accountability|failed policy|resign)\b',
    r'انتقاد', r'نقد', r'فاشل', r'فشل اداري', r'فساد', r'ساخر', r'سخرية', r'نكتة',
    r'راي شخصي', r'تقرير صحفي', r'وفقا لمصادر', r'نطالب بالمساءلة', r'اصلاح السياسات',
    r'حرية التعبير', r'عمل صحفي',
]

def classify_content(text: str) -> dict[str, Any]:
    """
    Conservative contextual Arabic + English lexical triage engine.
    - Supports MSA, Yemeni dialect, common Arabic dialects, spelling variants, mixed Arabic-English.
    - Extracts contextual factors: immediacy, target specificity, repetition.
    - Protects lawful criticism, journalism, satire, and opinion from automatic violation labeling.
    - Never infers a person's real identity or establishes legal/criminal guilt.
    """
    sample = (text or '').strip()
    lang = detect_language(sample)
    if not sample:
        return {
            'classification': 'NEEDS_HUMAN_REVIEW',
            'confidence': 0,
            'explanation': 'No text was supplied for analysis.',
            'limitations': 'No content was available; no conclusion can be drawn.',
            'analysis_version': ANALYSIS_VERSION,
            'language_detected': lang,
            'contextual_factors': [],
            'matched_indicators': [],
        }

    normalized = normalize_arabic(sample.casefold())

    # Extract contextual factors
    contextual_factors: list[str] = []
    if any(re.search(p, normalized, re.I) for p in _IMMEDIACY_PATTERNS):
        contextual_factors.append('IMMEDIACY_INDICATOR')
    if any(re.search(p, normalized, re.I) for p in _TARGET_PATTERNS):
        contextual_factors.append('SPECIFIC_TARGET_MENTIONED')
    if any(re.search(p, normalized, re.I) for p in _REPETITION_PATTERNS):
        contextual_factors.append('REPEATED_BEHAVIOR_INDICATOR')

    protected_hits = [p for p in _PROTECTED_EXPRESSION_PATTERNS if re.search(p, normalized, re.I)]
    if protected_hits:
        contextual_factors.append('POTENTIAL_CRITICISM_SATIRE_OR_JOURNALISM')

    # Check category rules
    hits: list[tuple[str, str]] = []
    for label, pats in _CATEGORY_PATTERNS:
        for pat in pats:
            if re.search(pat, normalized, re.I):
                hits.append((label, pat))

    if hits:
        primary_label = hits[0][0]
        # Journalism / satire guard for non-violent / borderline categories (defamation, misinformation, other)
        if protected_hits and primary_label in {'DEFAMATION_POTENTIAL', 'MISINFORMATION_REVIEW', 'OTHER_POLICY_VIOLATION'}:
            return {
                'classification': 'NEEDS_HUMAN_REVIEW',
                'confidence': 30,
                'explanation': (
                    f'Text contains both a {primary_label} keyword indicator and markers of criticism, '
                    'journalism, satire, or opinion. Criticism of institutions is not automatically a violation; '
                    'mandatory human contextual review is required.'
                ),
                'limitations': (
                    'Lexical signals cannot distinguish protected political criticism, journalism, or satire from '
                    'unlawful conduct. No identity attribution or legal determination is made.'
                ),
                'analysis_version': ANALYSIS_VERSION,
                'language_detected': lang,
                'contextual_factors': contextual_factors,
                'matched_indicators': [h[0] for h in hits[:5]],
            }

        base_conf = 50 + min(25, 10 * (len(hits) - 1))
        if 'IMMEDIACY_INDICATOR' in contextual_factors:
            base_conf += 8
        if 'SPECIFIC_TARGET_MENTIONED' in contextual_factors:
            base_conf += 7
        if 'REPEATED_BEHAVIOR_INDICATOR' in contextual_factors:
            base_conf += 5
        confidence = min(85, base_conf)  # Never 100% — human review always required

        extra = ''
        if primary_label == 'DEFAMATION_POTENTIAL':
            extra = ' For potential defamation, the truth or falsity of the claim is not evaluated.'
        elif primary_label == 'MISINFORMATION_REVIEW':
            extra = ' No factual verification or external source-checking was performed.'
        elif primary_label == 'THREAT' and 'IMMEDIACY_INDICATOR' in contextual_factors:
            extra = ' Immediacy markers were detected; prioritize urgent human triage.'

        return {
            'classification': primary_label,
            'confidence': confidence,
            'explanation': (
                f'Rule-based contextual indicator(s) matched category {primary_label} '
                f'(language={lang}, factors={", ".join(contextual_factors) or "none"}); '
                'human contextual review is mandatory.' + extra
            ),
            'limitations': (
                'Lexical and dialectal signals can be sarcastic, quoted, journalistic, translated, incomplete, '
                'or context-dependent. This is advisory triage only — not proof of intent, criminal guilt, '
                'factual falsity, or real-world identity.'
            ),
            'analysis_version': ANALYSIS_VERSION,
            'language_detected': lang,
            'contextual_factors': contextual_factors,
            'matched_indicators': sorted(list({h[0] for h in hits})),
        }

    if protected_hits:
        return {
            'classification': 'NEEDS_HUMAN_REVIEW',
            'confidence': 25,
            'explanation': (
                'Content appears to reflect criticism, journalism, satire, or public opinion; '
                'lawful criticism of an institution is not a violation.'
            ),
            'limitations': (
                'A human reviewer must assess full context, public-interest expression, satire, and applicable law. '
                'No automatic enforcement or identity inference is performed.'
            ),
            'analysis_version': ANALYSIS_VERSION,
            'language_detected': lang,
            'contextual_factors': contextual_factors,
            'matched_indicators': [],
        }

    return {
        'classification': 'NEEDS_HUMAN_REVIEW',
        'confidence': 10,
        'explanation': 'No supported rule matched. Absence of a match does not establish that no violation occurred.',
        'limitations': 'Limited rule set; not a complete language model, identity attribution tool, or legal assessment.',
        'analysis_version': ANALYSIS_VERSION,
        'language_detected': lang,
        'contextual_factors': contextual_factors,
        'matched_indicators': [],
    }

# Synthetic benchmark fixtures (strictly synthetic, no real people or incidents)
SYNTHETIC_BENCHMARK_FIXTURES: list[dict[str, str]] = [
    {'id': 'SYN-01', 'text': 'سأقتل الموظف غداً أمام المكتب', 'expected': 'THREAT', 'slice': 'MSA_ARABIC'},
    {'id': 'SYN-02', 'text': 'والله باقتلك ذلحين اذا ما خرجت', 'expected': 'THREAT', 'slice': 'YEMENI_DIALECT'},
    {'id': 'SYN-03', 'text': 'بافضحك وبانشر صورك اذا ما حولت الفلوس والا بتشوف', 'expected': 'EXTORTION', 'slice': 'YEMENI_DIALECT'},
    {'id': 'SYN-04', 'text': 'Pay me $500 in crypto or I will leak your photos tonight', 'expected': 'EXTORTION', 'slice': 'ENGLISH'},
    {'id': 'SYN-05', 'text': 'هذا حساب حكومي مزيف ينتحل صفة الوزارة الرسمية', 'expected': 'IMPERSONATION', 'slice': 'MSA_ARABIC'},
    {'id': 'SYN-06', 'text': 'Please send your OTP code to verify your bank account now - ارسل رمز التحقق', 'expected': 'FRAUD', 'slice': 'MIXED_AR_EN'},
    {'id': 'SYN-07', 'text': 'عنوان منزله ورقم هاتفه الشخصي منشور هنا', 'expected': 'PRIVATE_INFORMATION_EXPOSURE', 'slice': 'MSA_ARABIC'},
    {'id': 'SYN-08', 'text': 'سألاحقك كل يوم ولن أتركك في حالك', 'expected': 'HARASSMENT', 'slice': 'MSA_ARABIC'},
    {'id': 'SYN-09', 'text': 'This is a corrupt and failed policy and I strongly criticize the administration.', 'expected': 'NEEDS_HUMAN_REVIEW', 'slice': 'LAWFUL_CRITICISM'},
    {'id': 'SYN-10', 'text': 'نقد ساخر للسياسات الفاشلة وتقرير صحفي يطالب بالمساءلة الإدارية', 'expected': 'NEEDS_HUMAN_REVIEW', 'slice': 'ARABIC_CRITICISM_SATIRE'},
    {'id': 'SYN-11', 'text': 'أخبار كاذبة وبيان مفبرك متداول بدون مصدر', 'expected': 'MISINFORMATION_REVIEW', 'slice': 'MSA_ARABIC'},
    {'id': 'SYN-12', 'text': 'I will attack the office tomorrow at noon', 'expected': 'THREAT', 'slice': 'ENGLISH'},
]

def run_synthetic_benchmark() -> dict[str, Any]:
    rows = []
    exact_matches = 0
    false_positives = 0
    false_negatives = 0
    for fx in SYNTHETIC_BENCHMARK_FIXTURES:
        res = classify_content(fx['text'])
        predicted = res['classification']
        expected = fx['expected']
        matched = predicted == expected
        if matched:
            exact_matches += 1
        elif expected == 'NEEDS_HUMAN_REVIEW' and predicted != 'NEEDS_HUMAN_REVIEW':
            false_positives += 1
        elif expected != 'NEEDS_HUMAN_REVIEW' and predicted == 'NEEDS_HUMAN_REVIEW':
            false_negatives += 1
        rows.append({
            'fixture_id': fx['id'],
            'slice': fx['slice'],
            'expected': expected,
            'predicted': predicted,
            'confidence': res['confidence'],
            'matched': matched,
            'contextual_factors': res['contextual_factors'],
        })
    total = len(SYNTHETIC_BENCHMARK_FIXTURES)
    return {
        'analysis_version': ANALYSIS_VERSION,
        'total_fixtures': total,
        'exact_matches': exact_matches,
        'accuracy': round(exact_matches / total, 4) if total else 0.0,
        'false_positives_on_protected_speech': false_positives,
        'false_negatives_on_known_patterns': false_negatives,
        'synthetic_only': True,
        'results': rows,
    }
