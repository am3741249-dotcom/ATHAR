import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  ArrowLeft,
  ArrowRight,
  Award,
  BookOpen,
  Briefcase,
  Bug,
  Cloud,
  Code2,
  ExternalLink,
  FileSearch,
  FileUp,
  Layers,
  Lock,
  Network,
  Radar,
  Shield,
  ShieldCheck,
  Terminal,
  Wrench,
} from 'lucide-react';
import { ComponentType, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CareerPathSummary,
  fetchCareerPaths,
  fetchLearningResources,
  fetchMajorDetail,
  fetchMajors,
  fetchSkills,
} from '../../shared/api/catalog';
import { CyberBackdrop, CyberShieldGraphic } from '../../shared/components/CyberVisuals';

export interface CyberPathGuide {
  id: string;
  title_ar: string;
  title_en: string;
  icon: ComponentType<{ className?: string }>;
  matchers: string[];
  overview_ar: string;
  educational_skills: string[];
  tools: string[];
  roadmap: string[];
  suggested_projects: string[];
  career_roles: string[];
}

export const CYBER_PATH_GUIDES: CyberPathGuide[] = [
  {
    id: 'pentest',
    title_ar: 'اختبار الاختراق',
    title_en: 'Penetration Testing',
    icon: Bug,
    matchers: ['penetration', 'pentest', 'ethical-hack', 'اختبار الاختراق'],
    overview_ar:
      'تقييم صلابة الأنظمة والشبكات وتطبيقات الويب عبر محاكاة هجمات أخلاقية موثقة لاكتشاف الثغرات قبل استغلالها.',
    educational_skills: ['استطلاع الشبكات والأنظمة', 'استغلال الثغرات المنهجي', 'كتابة تقارير المخاطر الأمنية'],
    tools: ['Nmap', 'Burp Suite', 'Metasploit', 'Wireshark', 'OWASP ZAP'],
    roadmap: [
      'إتقان أساسيات الشبكات وأنظمة Linux وبروتوكولات TCP/IP',
      'التدرّب على ثغرات الويب OWASP Top 10 واختبار واجهات API',
      'ممارسة تحديات CTF وتوثيق تقارير الفحص والترقيع',
    ],
    suggested_projects: [
      'تقرير فحص وتقييم ثغرات بيئة مختبرية محلية موثق بالتوصيات',
      'أتمتة فحص المنافذ والخدمات بلغة Python مع تصنيف المخاطر',
    ],
    career_roles: ['مختبر اختراق (Penetration Tester)', 'باحث ثغرات (Security Researcher)', 'مختص Red Team'],
  },
  {
    id: 'network-security',
    title_ar: 'أمن الشبكات',
    title_en: 'Network Security',
    icon: Network,
    matchers: ['network-security', 'network & security', 'أمن الشبكات', 'شبكات وأمن'],
    overview_ar:
      'تصميم وحماية البنية التحتية الشبكية، تحليل حركة البيانات، وعزل الشبكات ومنع التسلل عبر الجدران النارية وأنظمة IDS/IPS.',
    educational_skills: ['تحليل حزم الشبكات', 'إعداد جدران الحماية وVLAN/VPN', 'رصد التسلل الشبكي'],
    tools: ['Wireshark', 'Zeek', 'Snort / Suricata', 'pfSense', 'Cisco Packet Tracer'],
    roadmap: [
      'فهم نموذج OSI والتوجيه والتبديل وبروتوكولات DNS/HTTP/TLS',
      'تهيئة سياسات جدران الحماية وتقسيم الشبكات الآمن',
      'تحليل ملفات PCAP ورصد الأنشطة الشاذة في الشبكة',
    ],
    suggested_projects: [
      'تصميم بنية شبكة معزولة (DMZ) مع قواعد تصفية موثقة',
      'مختبر تحليل هجمات شبكية عبر ملفات PCAP وإعداد تنبيهات Suricata',
    ],
    career_roles: ['مهندس أمن شبكات', 'محلل شبكات وأمن معلومات', 'مختص حماية البنية التحتية'],
  },
  {
    id: 'digital-forensics',
    title_ar: 'التحليل الجنائي الرقمي',
    title_en: 'Digital Forensics',
    icon: FileSearch,
    matchers: ['forensic', 'التحليل الجنائي'],
    overview_ar:
      'جمع الأدلة الرقمية وحفظ سلسلة الحيازة وتحليل الذاكرة والأقراص وسجلات النظام لتتبع أثر الهجمات بدقة علمية.',
    educational_skills: ['حفظ الأدلة وسلسلة الحيازة', 'تحليل الذاكرة العشوائية RAM', 'فحص سجلات أنظمة التشغيل'],
    tools: ['Autopsy', 'Volatility', 'FTK Imager', 'KAPE', 'YARA'],
    roadmap: [
      'فهم أنظمة الملفات (NTFS/ext4) وبنية سجلات Windows وLinux',
      'اكتساب صور الأقراص والذاكرة مع التحقق بالتجزئة (Hashing)',
      'إعادة بناء الخط الزمني للحادثة وكتابة التقرير الجنائي',
    ],
    suggested_projects: [
      'تحليل صورة قرص وذاكرة لحادثة محاكاة واستخراج مؤشرات الاختراق (IoCs)',
      'بناء أداة فحص توقيعات ملفات مشبوهة باستخدام قواعد YARA',
    ],
    career_roles: ['محلل جنائي رقمي (DFIR Analyst)', 'محقق جرائم سيبرانية', 'مختص فحص البرمجيات الخبيثة'],
  },
  {
    id: 'incident-response',
    title_ar: 'الاستجابة للحوادث',
    title_en: 'Incident Response',
    icon: Activity,
    matchers: ['incident-response', 'incident response', 'الاستجابة للحوادث'],
    overview_ar:
      'الاستعداد للحوادث الأمنية، اكتشاف الاختراقات، احتواء الأضرار بسرعة، استئصال التهديدات، والتعافي الآمن للخدمات.',
    educational_skills: ['إدارة دورة الاستجابة للحوادث', 'الاحتواء والعزل الفوري', 'استخلاص الدروس وتقوية الأنظمة'],
    tools: ['TheHive', 'Velociraptor', 'ELK Stack', 'Splunk', 'MITRE ATT&CK'],
    roadmap: [
      'إتقان مراحل الاستجابة (NIST / SANS) ومصفوفة MITRE ATT&CK',
      'تحليل السجلات والربط الزمني للأحداث عبر أدوات SIEM',
      'تنفيذ تمارين محاكاة حوادث (Playbooks) وتوثيق خطط التعافي',
    ],
    suggested_projects: [
      'إعداد دليل استجابة قياسي (IR Playbook) لهجوم تصيّد أو برمجية فدية',
      'محاكاة حادثة في مختبر محلي وتوثيق مراحل الاحتواء والتعافي',
    ],
    career_roles: ['مستجيب حوادث (Incident Responder)', 'قائد فريق DFIR', 'مهندس مرونة سيبرانية'],
  },
  {
    id: 'app-security',
    title_ar: 'أمن التطبيقات',
    title_en: 'Application Security',
    icon: Code2,
    matchers: ['application-security', 'application security', 'appsec', 'أمن التطبيقات'],
    overview_ar:
      'تضمين الأمان في دورة حياة تطوير البرمجيات (SDLC)، ومراجعة الشيفرة، وحماية تطبيقات الويب وواجهات API.',
    educational_skills: ['البرمجة الآمنة ومراجعة الشيفرة', 'حماية المصادقة والجلسات وAPI', 'الفحص الآلي SAST/DAST'],
    tools: ['Semgrep', 'OWASP ZAP', 'Snyk', 'GitHub CodeQL', 'Postman'],
    roadmap: [
      'فهم آليات المصادقة الحديثة (JWT/Cookies/CSRF) والتحكم بالصلاحيات',
      'اكتشاف ومعالجة ثغرات الحقن وXSS وIDOR في تطبيقات حقيقية',
      'دمج فحوصات الأمان الآلية داخل مسار CI/CD',
    ],
    suggested_projects: [
      'تحصين واجهة API بإغلاق ثغرات IDOR وCSRF مع كتابة اختبارات أمان آلية',
      'دمج أداة SAST في مستودع برمجي وتوثيق إصلاح التنبيهات',
    ],
    career_roles: ['مهندس أمن تطبيقات (AppSec Engineer)', 'مراجع شيفرة آمنة', 'مختص DevSecOps'],
  },
  {
    id: 'cloud-security',
    title_ar: 'أمن السحابة',
    title_en: 'Cloud Security',
    icon: Cloud,
    matchers: ['cloud-security', 'cloud security', 'أمن السحابة', 'الحوسبة السحابية الآمنة'],
    overview_ar:
      'حماية البنية السحابية والحاويات والخدمات المدارة عبر إدارة الهويات والصلاحيات (IAM) وتأمين البنية كشيفرة (IaC).',
    educational_skills: ['إدارة الهوية والوصول السحابي IAM', 'تأمين الحاويات والشبكات السحابية', 'حوكمة الامتثال السحابي'],
    tools: ['Trivy', 'Checkov', 'Terraform', 'AWS IAM / Azure RBAC', 'ScoutSuite'],
    roadmap: [
      'فهم نموذج المسؤولية المشتركة وبنية الشبكات السحابية (VPC)',
      'تطبيق مبدأ أقل صلاحية (Least Privilege) وتشفير البيانات والأسرار',
      'فحص قوالب Terraform والحاويات لاكتشاف أخطاء التهيئة',
    ],
    suggested_projects: [
      'بناء بنية سحابية معزولة باستخدام IaC وفحصها بأداة Checkov',
      'فحص صور حاويات Docker بـ Trivy ومعالجة الثغرات الحرجة',
    ],
    career_roles: ['مهندس أمن سحابي (Cloud Security Engineer)', 'مهندس DevSecOps', 'مختص أمن الحاويات'],
  },
  {
    id: 'soc',
    title_ar: 'مركز العمليات الأمنية (SOC)',
    title_en: 'Security Operations Center (SOC)',
    icon: Radar,
    matchers: ['soc', 'security-operations', 'مركز العمليات'],
    overview_ar:
      'المراقبة المستمرة للأنظمة على مدار الساعة، فرز التنبيهات الأمنية، تقليل الإنذارات الكاذبة، وتصعيد التهديدات الحقيقية.',
    educational_skills: ['تحليل سجلات SIEM وEDR', 'فرز التنبيهات وصيد التهديدات', 'كتابة قواعد الرصد والكشف'],
    tools: ['Wazuh', 'Splunk', 'Microsoft Sentinel', 'Sigma Rules', 'Sysmon'],
    roadmap: [
      'فهم سجلات Windows Event Logs وLinux Syslog ومصادر القياس',
      'إتقان لغة استعلامات SIEM وتحليل التنبيهات في المستوى الأول (Tier 1)',
      'كتابة قواعد كشف (Detection Rules) بصيغة Sigma وربطها بـ MITRE ATT&CK',
    ],
    suggested_projects: [
      'إعداد مختبر مراقبة مصغر باستخدام Wazuh + Sysmon ورصد محاولات الدخول الفاشلة',
      'كتابة 5 قواعد كشف Sigma موثقة مع حالات اختبار عملية',
    ],
    career_roles: ['محلل مركز عمليات أمنية (SOC Analyst L1/L2)', 'مهندس رصد وتنبيهات', 'صائد تهديدات (Threat Hunter)'],
  },
];

export function matchCyberCareerPath(
  guide: CyberPathGuide,
  careerPaths: CareerPathSummary[],
): CareerPathSummary | undefined {
  return careerPaths.find((cp) => {
    const haystack = `${cp.slug} ${cp.title_en} ${cp.title_ar}`.toLowerCase();
    return guide.matchers.some((m) => haystack.includes(m.toLowerCase()));
  });
}

export function CybersecurityMajorPage() {
  const [selectedGuideId, setSelectedGuideId] = useState<string>(CYBER_PATH_GUIDES[0].id);

  const majorsQuery = useQuery({
    queryKey: ['majors'],
    queryFn: fetchMajors,
    retry: false,
  });

  const cyberMajorMeta = (majorsQuery.data ?? []).find((m) => {
    const h = `${m.slug} ${m.name_en} ${m.name_ar}`.toLowerCase();
    return h.includes('cyber') || h.includes('الأمن السيبراني');
  });

  const cyberDetailQuery = useQuery({
    queryKey: ['major', cyberMajorMeta?.slug || 'cybersecurity'],
    queryFn: () => fetchMajorDetail(cyberMajorMeta?.slug || 'cybersecurity'),
    retry: false,
  });

  const careerPathsQuery = useQuery({
    queryKey: ['career-paths'],
    queryFn: fetchCareerPaths,
    retry: false,
  });

  const skillsQuery = useQuery({
    queryKey: ['skills'],
    queryFn: fetchSkills,
    retry: false,
  });

  const resourcesQuery = useQuery({
    queryKey: ['learning-resources'],
    queryFn: () => fetchLearningResources(),
    retry: false,
  });

  const careerPaths = careerPathsQuery.data ?? [];
  const allSkills = skillsQuery.data ?? [];
  const allResources = resourcesQuery.data ?? [];
  const cyberDetail = cyberDetailQuery.data;

  const securityDbSkills = allSkills.filter(
    (s) => s.category === 'security' || s.category === 'networking' || s.category === 'cloud',
  );

  const selectedGuide =
    CYBER_PATH_GUIDES.find((g) => g.id === selectedGuideId) ?? CYBER_PATH_GUIDES[0];
  const matchedLivePath = matchCyberCareerPath(selectedGuide, careerPaths);
  const SelectedIcon = selectedGuide.icon;

  const relatedDbResources = allResources.filter((r) =>
    r.skill_ids.some((sid) => securityDbSkills.some((s) => s.id === sid)),
  );

  return (
    <div className="space-y-10">
      <div>
        <Link
          to="/majors"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-cyan-300 hover:text-cyan-200"
        >
          <ArrowRight className="h-3.5 w-3.5" />
          <span>العودة إلى دليل التخصصات</span>
        </Link>
      </div>

      {/* Hero Section */}
      <section className="relative overflow-hidden rounded-3xl border border-cyan-500/35 bg-athar-deep/95 p-6 md:p-10 shadow-[0_0_65px_rgba(6,182,212,0.14)]">
        <CyberBackdrop variant="cyber" />
        <div className="relative z-10 grid items-center gap-8 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-8">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-400/35 bg-cyan-500/10 px-3 py-1 text-xs font-semibold text-cyan-200">
                <Shield className="h-3.5 w-3.5 text-cyan-300" />
                بوابة تخصص الأمن السيبراني — Cybersecurity
              </span>
              {cyberDetail ? (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-950/70 px-3 py-1 text-xs text-emerald-300">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  مُدرج في قاعدة بيانات النظام
                </span>
              ) : (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/40 bg-amber-950/60 px-3 py-1 text-xs text-amber-200">
                  <Lock className="h-3.5 w-3.5" />
                  دليل تعريفي تعليمي — الخطة الجامعية الرسمية لم تُضف بعد
                </span>
              )}
            </div>

            <h1 className="text-3xl md:text-4xl font-bold leading-snug text-white">
              تخصص <span className="text-cyan-300">الأمن السيبراني</span> والدفاع الرقمي المتقدم
            </h1>

            <p className="text-sm md:text-base leading-relaxed text-slate-300">
              {cyberDetail?.major.description_ar ??
                'بوابة متخصصة تجمع المسارات المهنية السبعة في الأمن السيبراني، وتربط بين المهارات والمقررات والمصادر المتاحة فعليًا في قاعدة بيانات ATHAR وبين الدليل التعليمي الاسترشادي للمجال.'}
            </p>

            <div className="flex flex-wrap gap-3 pt-2">
              <a
                href="#cyber-paths-explorer"
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-l from-cyan-400 to-blue-400 px-5 py-2.5 text-sm font-bold text-athar-deep shadow-[0_0_24px_rgba(34,211,238,0.3)] transition hover:brightness-110"
              >
                <span>استكشف المسارات السبعة</span>
                <ArrowLeft className="h-4 w-4" />
              </a>
              <Link
                to="/study-plan"
                className="inline-flex items-center gap-2 rounded-xl border border-athar-gold/50 bg-athar-gold/10 px-4 py-2.5 text-sm font-semibold text-athar-goldSoft transition hover:bg-athar-gold/20"
              >
                <FileUp className="h-4 w-4" />
                <span>تحليل خطتك الدراسية</span>
              </Link>
            </div>
          </div>

          <div className="flex justify-center lg:col-span-4">
            <CyberShieldGraphic size="lg" label="درع الحماية السيبرانية — ATHAR" />
          </div>
        </div>
      </section>

      {/* Live DB Academic Data if Cybersecurity major exists in DB */}
      {cyberDetail && (
        <section className="rounded-2xl border border-emerald-500/35 bg-athar-navy/75 p-6 space-y-4">
          <h2 className="flex items-center gap-2 text-lg font-bold text-emerald-300">
            <Layers className="h-5 w-5" />
            <span>البيانات الأكاديمية الفعلية من قاعدة البيانات</span>
          </h2>
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-800 bg-athar-black/50 p-4">
              <div className="text-xs text-athar-slate">الخطط المرجعية المنشورة</div>
              <div className="mt-1 text-xl font-bold text-white">{cyberDetail.reference_plans.length}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-athar-black/50 p-4">
              <div className="text-xs text-athar-slate">المقررات المرجعية</div>
              <div className="mt-1 text-xl font-bold text-cyan-300">{cyberDetail.featured_courses.length}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-athar-black/50 p-4">
              <div className="text-xs text-athar-slate">المهارات المرتبطة</div>
              <div className="mt-1 text-xl font-bold text-athar-gold">{cyberDetail.featured_skills.length}</div>
            </div>
          </div>
        </section>
      )}

      {/* Interactive 7 Career Paths Section */}
      <section id="cyber-paths-explorer" className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-xl md:text-2xl font-bold text-white">
              <Briefcase className="h-5 w-5 text-cyan-300" />
              <span>مسارات الأمن السيبراني التخصصية (7 مسارات)</span>
            </h2>
            <p className="mt-1 text-xs text-athar-slate">
              اختر أي مسار لعرض تفاصيله، الأدوات العملية، خارطة التعلم، والمشاريع المقترحة مع بيان حالته الفعلية في قاعدة البيانات.
            </p>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {CYBER_PATH_GUIDES.map((guide, index) => {
            const Icon = guide.icon;
            const livePath = matchCyberCareerPath(guide, careerPaths);
            const isSelected = guide.id === selectedGuide.id;

            return (
              <button
                key={guide.id}
                type="button"
                onClick={() => setSelectedGuideId(guide.id)}
                aria-pressed={isSelected}
                className={`text-right rounded-2xl border p-4 transition ${
                  isSelected
                    ? 'border-cyan-300 bg-cyan-950/35 shadow-[0_0_28px_rgba(34,211,238,0.2)]'
                    : 'border-slate-800 bg-athar-navy/70 hover:border-cyan-500/45'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div
                    className={`flex h-9 w-9 items-center justify-center rounded-xl border ${
                      isSelected
                        ? 'border-cyan-300/60 bg-cyan-500/20 text-cyan-200'
                        : 'border-slate-700 bg-athar-black/60 text-cyan-300'
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                  </div>
                  <span className="font-mono text-[11px] text-cyan-400/70">0{index + 1}</span>
                </div>
                <h3 className="mt-3 text-sm font-bold text-white">{guide.title_ar}</h3>
                <p className="font-mono text-[11px] text-athar-slate">{guide.title_en}</p>
                <div className="mt-3">
                  {livePath ? (
                    <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/40 bg-emerald-950/70 px-2 py-0.5 text-[10px] text-emerald-300">
                      <ShieldCheck className="h-3 w-3" />
                      متاح في النظام
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full border border-slate-700 bg-slate-900/80 px-2 py-0.5 text-[10px] text-slate-400">
                      دليل تعريفي تعليمي
                    </span>
                  )}
                </div>
              </button>
            );
          })}
        </div>

        {/* Selected Path Detail Workbench */}
        <div className="cyber-glass rounded-3xl border border-cyan-500/30 p-6 md:p-8 space-y-6">
          <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-800 pb-5">
            <div className="flex items-start gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-cyan-400/40 bg-cyan-500/15 text-cyan-300">
                <SelectedIcon className="h-6 w-6" />
              </div>
              <div>
                <p className="font-mono text-xs text-cyan-300">{selectedGuide.title_en}</p>
                <h3 className="text-xl md:text-2xl font-bold text-white">{selectedGuide.title_ar}</h3>
              </div>
            </div>

            {matchedLivePath ? (
              <Link
                to={`/career-paths/${matchedLivePath.slug}`}
                className="inline-flex items-center gap-2 rounded-xl bg-emerald-500/15 border border-emerald-400/45 px-4 py-2 text-xs font-bold text-emerald-200 hover:bg-emerald-500/25"
              >
                <span>فتح المسار الموثق في النظام ({matchedLivePath.title_ar})</span>
                <ArrowLeft className="h-3.5 w-3.5" />
              </Link>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-xl border border-amber-500/35 bg-amber-950/40 px-3 py-1.5 text-xs text-amber-200">
                <Lock className="h-3.5 w-3.5" />
                بيانات أكاديمية غير مضافة بعد — العرض التالي استرشادي تعليمي وليس منهجًا رسميًا
              </span>
            )}
          </div>

          <p className="text-sm leading-relaxed text-slate-200">
            {matchedLivePath ? matchedLivePath.description_ar : selectedGuide.overview_ar}
          </p>

          <div className="grid gap-5 md:grid-cols-2">
            {/* Required Skills */}
            <div className="rounded-2xl border border-slate-800 bg-athar-black/50 p-5 space-y-3">
              <h4 className="flex items-center gap-2 text-sm font-bold text-cyan-300">
                <Award className="h-4 w-4" />
                <span>المهارات المطلوبة</span>
              </h4>
              <ul className="space-y-1.5 text-xs text-slate-300 list-disc list-inside">
                {selectedGuide.educational_skills.map((sk) => (
                  <li key={sk}>{sk}</li>
                ))}
              </ul>
              {securityDbSkills.length > 0 && (
                <div className="pt-2 border-t border-slate-800">
                  <p className="text-[11px] text-emerald-300 mb-1.5">مهارات مرتبطة مسجلة في النظام:</p>
                  <div className="flex flex-wrap gap-1.5">
                    {securityDbSkills.map((s) => (
                      <span
                        key={s.id}
                        className="rounded-lg border border-emerald-500/35 bg-emerald-950/40 px-2.5 py-1 text-[11px] text-emerald-200"
                      >
                        {s.name_ar}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Practical Tools */}
            <div className="rounded-2xl border border-slate-800 bg-athar-black/50 p-5 space-y-3">
              <h4 className="flex items-center gap-2 text-sm font-bold text-athar-gold">
                <Wrench className="h-4 w-4" />
                <span>الأدوات والتقنيات العملية</span>
              </h4>
              <div className="flex flex-wrap gap-2">
                {selectedGuide.tools.map((tool) => (
                  <span
                    key={tool}
                    dir="ltr"
                    className="rounded-lg border border-cyan-500/25 bg-athar-navy/80 px-3 py-1 font-mono text-xs text-cyan-200"
                  >
                    {tool}
                  </span>
                ))}
              </div>
              <div className="pt-2 border-t border-slate-800">
                <p className="text-[11px] text-athar-slate mb-1.5">الفرص والأدوار الوظيفية:</p>
                <div className="flex flex-wrap gap-1.5">
                  {selectedGuide.career_roles.map((role) => (
                    <span
                      key={role}
                      className="rounded-lg border border-slate-700 bg-slate-900/80 px-2.5 py-1 text-[11px] text-slate-200"
                    >
                      {role}
                    </span>
                  ))}
                </div>
              </div>
            </div>

            {/* Learning Roadmap */}
            <div className="rounded-2xl border border-slate-800 bg-athar-black/50 p-5 space-y-3">
              <h4 className="flex items-center gap-2 text-sm font-bold text-blue-300">
                <Terminal className="h-4 w-4" />
                <span>خارطة التعلم المقترحة</span>
              </h4>
              <ol className="space-y-2 text-xs text-slate-300">
                {selectedGuide.roadmap.map((step, i) => (
                  <li key={step} className="flex items-start gap-2">
                    <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-blue-500/20 font-mono text-[10px] text-blue-200">
                      {i + 1}
                    </span>
                    <span>{step}</span>
                  </li>
                ))}
              </ol>
            </div>

            {/* Suggested Projects */}
            <div className="rounded-2xl border border-slate-800 bg-athar-black/50 p-5 space-y-3">
              <h4 className="flex items-center gap-2 text-sm font-bold text-emerald-300">
                <ShieldCheck className="h-4 w-4" />
                <span>مشاريع تطبيقية مقترحة</span>
              </h4>
              <ul className="space-y-2 text-xs text-slate-300 list-disc list-inside">
                {selectedGuide.suggested_projects.map((proj) => (
                  <li key={proj}>{proj}</li>
                ))}
              </ul>
            </div>
          </div>

          {/* Learning Resources from DB */}
          <div className="rounded-2xl border border-slate-800 bg-athar-black/40 p-5 space-y-3">
            <h4 className="flex items-center gap-2 text-sm font-bold text-athar-gold">
              <BookOpen className="h-4 w-4" />
              <span>مصادر التعلم الموثقة في النظام ({relatedDbResources.length})</span>
            </h4>
            {relatedDbResources.length === 0 ? (
              <p className="text-xs text-athar-slate">
                لا توجد مصادر تعلم مرتبطة بمهارات الأمن والشبكات مسجلة في قاعدة البيانات حاليًا.
              </p>
            ) : (
              <div className="grid gap-3 md:grid-cols-2">
                {relatedDbResources.map((res) => (
                  <a
                    key={res.id}
                    href={res.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-start justify-between gap-2 rounded-xl border border-slate-800 bg-athar-navy/70 p-3.5 transition hover:border-cyan-400/50"
                  >
                    <div>
                      <div className="text-xs font-semibold text-white">{res.title_ar}</div>
                      <div className="mt-1 text-[11px] text-athar-slate">
                        {res.provider} • {res.resource_type} • {res.is_free ? 'مجاني' : 'مدفوع'}
                      </div>
                    </div>
                    <ExternalLink className="h-4 w-4 shrink-0 text-cyan-300" />
                  </a>
                ))}
              </div>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
