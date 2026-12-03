export type MajorCategoryFilter = 'all' | 'computing' | 'ai' | 'business';

export interface IntroductoryMajorGuide {
  slug: string;
  categoryKey: Exclude<MajorCategoryFilter, 'all'>;
  categoryLabelAr: string;
  taglineAr: string;
  whatYouLearn: string[];
  coreKnowledgeAreas: Array<{ title: string; summary: string }>;
  practicalSkills: string[];
  careerOpportunities: string[];
  suggestedProjects: string[];
}

export const MAJOR_INTRO_GUIDES: Record<string, IntroductoryMajorGuide> = {
  'information-technology': {
    slug: 'information-technology',
    categoryKey: 'computing',
    categoryLabelAr: 'الحوسبة وتقنية المعلومات',
    taglineAr: 'تطبيق التقنية في بناء الأنظمة، إدارة الشبكات، قواعد البيانات، والحوسبة السحابية.',
    whatYouLearn: [
      'تطوير تطبيقات الويب والأنظمة المؤسسية وربطها بقواعد البيانات',
      'تصميم وإدارة شبكات الحاسب وتطبيق ضوابط أمن المعلومات الأساسية',
      'نشر الخدمات السحابية وأتمتة بيئات التشغيل والاختبار',
      'تحليل احتياجات المستخدمين وتحويلها إلى حلول تقنية عملية وموثوقة',
    ],
    coreKnowledgeAreas: [
      {
        title: 'تطوير التطبيقات وقواعد البيانات',
        summary: 'بناء الواجهات والخوادم وتصميم مخططات البيانات العلائقية واستعلامات SQL.',
      },
      {
        title: 'الشبكات والبنية التحتية',
        summary: 'فهم البروتوكولات، التوجيه، وإدارة الخوادم وأنظمة التشغيل.',
      },
      {
        title: 'أمن المعلومات والسحابة',
        summary: 'تطبيق مبادئ حماية الأنظمة ونشر الخدمات على البيئات السحابية.',
      },
    ],
    practicalSkills: [
      'بناء واجهات برمجة تطبيقات (REST APIs) وربطها بقواعد البيانات',
      'إعداد وتشخيص شبكات محلية وتحليل حركة الحزم',
      'نشر التطبيقات عبر الحاويات والخدمات السحابية',
      'تطبيق ضوابط المصادقة والتحقق من سلامة البيانات',
    ],
    careerOpportunities: [
      'مهندس نظم وتقنية معلومات (IT Systems Engineer)',
      'مطور تطبيقات ويب متكاملة (Full-Stack Developer)',
      'مسؤول شبكات وأنظمة (Network & Systems Administrator)',
      'مهندس سحابة وعمليات تطوير (Cloud / DevOps Engineer)',
    ],
    suggestedProjects: [
      'منصة إدارة خدمات جامعية بقاعدة بيانات علائقية ولوحة تحكم مؤمّنة',
      'نظام مراقبة حالة الخوادم وتنبيهات الشبكة مع تقارير أداء دورية',
    ],
  },
  'computer-science': {
    slug: 'computer-science',
    categoryKey: 'computing',
    categoryLabelAr: 'الحوسبة وتقنية المعلومات',
    taglineAr: 'الأساس العلمي والرياضي للحوسبة، الخوارزميات، بناء المترجمات، والأنظمة المتقدمة.',
    whatYouLearn: [
      'تصميم الخوارزميات وتحليل التعقيد الزمني والمكاني للمشكلات الحاسوبية',
      'إتقان هياكل البيانات المتقدمة والبرمجة الكائنية والمنهجية',
      'فهم معمارية الحاسوب وأنظمة التشغيل وإدارة الذاكرة والعمليات المتزامنة',
      'الأسس الرياضية للحوسبة: المنطق، نظرية الاحتساب، والرسوم البيانية',
    ],
    coreKnowledgeAreas: [
      {
        title: 'الخوارزميات وهياكل البيانات',
        summary: 'تحليل الكفاءة، البحث والفرز، خوارزميات الرسوم البيانية، والبرمجة الديناميكية.',
      },
      {
        title: 'أنظمة التشغيل ومعمارية الحاسوب',
        summary: 'جدولة المعالج، الذاكرة الافتراضية، التزامن، وبنية المعالجات.',
      },
      {
        title: 'هندسة البرمجيات ولغات البرمجة',
        summary: 'أنماط التصميم، المترجمات، واختبار البرمجيات والتحقق المنطقي.',
      },
    ],
    practicalSkills: [
      'حل المشكلات الخوارزمية وتحسين أداء الشيفرة البرمجية',
      'كتابة برمجيات نظم متزامنة وآمنة الذاكرة',
      'تصميم معماريات برمجية قابلة للاختبار والتوسع',
      'تحليل وتصميم لغات برمجة مصغرة أو محركات معالجة نصوص',
    ],
    careerOpportunities: [
      'مهندس برمجيات (Software Engineer)',
      'مهندس أنظمة خلفية وموزعة (Backend / Distributed Systems Engineer)',
      'باحث ومطور خوارزميات (Algorithms Engineer)',
      'مهندس أنظمة مدمجة ومترجمات (Systems / Compiler Engineer)',
    ],
    suggestedProjects: [
      'محرك فهرسة وبحث نصي سريع يطبق هياكل البيانات والأشجار المتوازنة',
      'محاكي جدولة عمليات أنظمة التشغيل مع قياس زمن الاستجابة والإنتاجية',
    ],
  },
  'business-administration': {
    slug: 'business-administration',
    categoryKey: 'business',
    categoryLabelAr: 'الإدارة والأعمال',
    taglineAr: 'القيادة المؤسسية، التخطيط الاستراتيجي، التحليل المالي، وإدارة العمليات والتسويق.',
    whatYouLearn: [
      'تحليل البيئات التنافسية وصياغة الخطط الاستراتيجية واتخاذ القرار الإداري',
      'قراءة القوائم المالية وإعداد الموازنات وتقييم الجدوى الاقتصادية للمشاريع',
      'إدارة العمليات وسلاسل الإمداد وتحسين جودة الأداء المؤسسي',
      'تخطيط الحملات التسويقية وفهم سلوك المستهلك وإدارة رأس المال البشري',
    ],
    coreKnowledgeAreas: [
      {
        title: 'الإدارة الاستراتيجية والقيادة',
        summary: 'الحوكمة، إدارة التغيير، التخطيط التشغيلي، وبناء نماذج الأعمال.',
      },
      {
        title: 'المالية والمحاسبة الإدارية',
        summary: 'التحليل المالي، إدارة التدفقات النقدية، وتقييم الاستثمارات.',
      },
      {
        title: 'التسويق وتحليل الأعمال',
        summary: 'أبحاث السوق، مؤشرات الأداء (KPIs)، وإدارة تجربة العملاء.',
      },
    ],
    practicalSkills: [
      'إعداد دراسات الجدوى ونماذج التنبؤ المالي والتشغيلي',
      'بناء لوحات مؤشرات الأداء وتحليل بيانات المبيعات والعملاء',
      'تصميم خطط تسويقية رقمية متكاملة وقياس عائد الاستثمار',
      'قيادة فرق العمل وإدارة المشاريع وفق منهجيات حديثة',
    ],
    careerOpportunities: [
      'محلل أعمال ومشاريع (Business Analyst)',
      'مدير مشاريع ومنتجات (Project / Product Manager)',
      'أخصائي تطوير أعمال وتسويق رقمي (Business Development / Marketing Specialist)',
      'محلل مالي وإداري (Financial & Operations Analyst)',
    ],
    suggestedProjects: [
      'دراسة جدوى وخطة إطلاق متكاملة لمشروع رقمي ناشئ مع نموذج مالي',
      'لوحة قياس مؤشرات أداء (KPI Dashboard) لتحليل كفاءة سلسلة إمداد أو مبيعات',
    ],
  },
  'artificial-intelligence': {
    slug: 'artificial-intelligence',
    categoryKey: 'ai',
    categoryLabelAr: 'الذكاء الاصطناعي والبيانات',
    taglineAr: 'بناء الأنظمة الذكية، تعلم الآلة، الشبكات العصبية العميقة، ومعالجة اللغات والرؤية.',
    whatYouLearn: [
      'بناء وتقييم نماذج تعلم الآلة الخاضعة للإشراف وغير الخاضعة للإشراف',
      'تصميم الشبكات العصبية العميقة لتطبيقات معالجة اللغة العربية والرؤية الحاسوبية',
      'إعداد خطوط تجهيز البيانات وهندسة الميزات والتحقق من جودة النماذج',
      'الأسس الرياضية: الجبر الخطي، الاحتمالات، التفاضل، ونظرية التحسين وأخلاقيات الذكاء الاصطناعي',
    ],
    coreKnowledgeAreas: [
      {
        title: 'تعلم الآلة والتعلم العميق',
        summary: 'النماذج الإحصائية، أشجار القرار، المحولات (Transformers)، وضبط المعاملات.',
      },
      {
        title: 'معالجة اللغات الطبيعية والرؤية الحاسوبية',
        summary: 'تحليل النصوص العربية، التصنيف، الاسترجاع الدلالي، وتحليل الصور.',
      },
      {
        title: 'هندسة البيانات وتشغيل النماذج (MLOps)',
        summary: 'تنظيف البيانات، تقييم الانحياز، ومراقبة دقة النماذج بعد النشر.',
      },
    ],
    practicalSkills: [
      'تطوير وتدريب النماذج باستخدام Python ومكتبات التعلم الآلي الحديثة',
      'إجراء التحليل الاستكشافي للبيانات وتقييم النماذج بمقاييس علمية دقيقة',
      'نشر نماذج الاستدلال عبر واجهات برمجية قابلة للقياس والمراقبة',
      'اكتشاف الهلوسة والانحياز وتطبيق ضوابط الموثوقية في الأنظمة الذكية',
    ],
    careerOpportunities: [
      'مهندس تعلم آلة (Machine Learning Engineer)',
      'عالم بيانات (Data Scientist)',
      'مهندس معالجة لغات طبيعية أو رؤية حاسوبية (NLP / CV Engineer)',
      'مهندس أنظمة ذكاء اصطناعي وتكامل (AI Solutions / MLOps Engineer)',
    ],
    suggestedProjects: [
      'نظام تصنيف وتحليل نصوص أكاديمية عربية مع تقرير دقة ومصفوفة التباس موثقة',
      'نموذج تنبؤ بجودة الأداء أو استهلاك الموارد مع خط أنابيب تدريب وتقييم قابل للتكرار',
    ],
  },
};

export function getMajorIntroGuide(slug: string): IntroductoryMajorGuide | undefined {
  return MAJOR_INTRO_GUIDES[slug.trim().toLowerCase()];
}

export function getMajorCategoryKey(
  slug: string,
  nameEn = '',
  nameAr = '',
): Exclude<MajorCategoryFilter, 'all'> {
  const guide = getMajorIntroGuide(slug);
  if (guide) return guide.categoryKey;
  const haystack = `${slug} ${nameEn} ${nameAr}`.toLowerCase();
  if (
    haystack.includes('business') ||
    haystack.includes('management') ||
    haystack.includes('إدارة') ||
    haystack.includes('أعمال')
  ) {
    return 'business';
  }
  if (
    haystack.includes('artificial-intelligence') ||
    haystack.includes('machine-learning') ||
    haystack.includes('الذكاء الاصطناعي')
  ) {
    return 'ai';
  }
  return 'computing';
}
