export type FeedCategory =
  | 'All'
  | 'Tax & VAT'
  | 'Labour & Safety'
  | 'Food & Quality'
  | 'Environment'
  | 'Corporate & Trade';

export type FeedVerificationBadge =
  | 'OFFICIAL PORTAL'
  | 'LEGAL VERIFICATION REQUIRED'
  | 'DEMO / HYPOTHETICAL';

export interface RegulatoryFeedPost {
  id: string;
  authority: string;
  handle: string;
  initials: string;
  avatarUrl: string;
  category: Exclude<FeedCategory, 'All'>;
  jurisdiction: string;
  publishedAt: string;
  readTime: string;
  title: string;
  summary: string;
  keyPoints: string[];
  relatedSop: string;
  sourceUrl: string;
  sourceLabel: string;
  imageUrl: string;
  imageAlt: string;
  verificationStatus: FeedVerificationBadge;
  isLiveBackend?: boolean;
}

export const FEED_CATEGORIES: FeedCategory[] = [
  'All',
  'Tax & VAT',
  'Labour & Safety',
  'Food & Quality',
  'Environment',
  'Corporate & Trade',
];

export const OFFICIAL_PORTALS = [
  { name: 'National Board of Revenue (NBR)', handle: 'nbr.gov.bd', url: 'https://nbr.gov.bd/regulations/sros/vat-sros/contents/eng' },
  { name: 'Laws of Bangladesh (BDLaws)', handle: 'bdlaws.minlaw.gov.bd', url: 'https://bdlaws.minlaw.gov.bd/' },
  { name: 'Bangladesh Government Gazette', handle: 'gazettes.dpp.gov.bd', url: 'https://gazettes.dpp.gov.bd/' },
  { name: 'DIFE Factory Inspection', handle: 'dife.gov.bd', url: 'https://dife.gov.bd/' },
  { name: 'Dept. of Environment (DoE)', handle: 'doe.gov.bd', url: 'https://doe.gov.bd/' },
  { name: 'Fire Service & Civil Defence', handle: 'fireservice.gov.bd', url: 'https://fireservice.gov.bd/' },
];

export const CURATED_SME_NEWS: RegulatoryFeedPost[] = [
  {
    id: 'nbr-vat-sro-portal',
    authority: 'National Board of Revenue (NBR)',
    handle: '@NBR_BD',
    initials: 'NB',
    avatarUrl: '/news/avatars/nbr.svg',
    category: 'Tax & VAT',
    jurisdiction: 'Bangladesh',
    publishedAt: '2026-12-25T09:00:00Z',
    readTime: '3 min read',
    title: 'NBR VAT SRO Portal: Verify Active Mushak-6.3, 9.1 & Withholding Rules Before Filing',
    summary:
      'Manufacturing and trading SMEs should cross-check current VAT SROs and Finance Act updates directly against the official NBR VAT SRO index before claiming input tax credit or submitting monthly returns.',
    keyPoints: [
      'Confirm every taxable sale carries a compliant Mushak-6.3 tax invoice matching the delivery challan.',
      'Reconcile supplier TIN/BIN and TDS/VDS deductions prior to vendor payments.',
      'Confirm exact statutory return deadlines with an External Tax Consultant (TC) and active SRO text.',
    ],
    relatedSop: 'SOP-05 (Tax, VAT & Customs)',
    sourceUrl: 'https://nbr.gov.bd/regulations/sros/vat-sros/contents/eng',
    sourceLabel: 'nbr.gov.bd · Official VAT SRO Portal',
    imageUrl: '/news/nbr-tax-vat.jpg',
    imageAlt: 'Finance and VAT compliance desk in Dhaka with ledgers and legal binders',
    verificationStatus: 'OFFICIAL PORTAL',
  },
  {
    id: 'nbr-income-tax-act-2023',
    authority: 'National Board of Revenue (NBR)',
    handle: '@NBR_Tax',
    initials: 'IT',
    avatarUrl: '/news/avatars/nbr-tax.svg',
    category: 'Tax & VAT',
    jurisdiction: 'Bangladesh',
    publishedAt: '2026-12-24T11:30:00Z',
    readTime: '4 min read',
    title: 'Income Tax Act Portal: Corporate Return Prep, Salary TDS & Annual Audit Trail',
    summary:
      'SMEs maintaining monthly payroll and supplier payments should align bookkeeping ledgers with the official Income Tax Acts portal published by NBR to avoid withholding mismatches during annual assessment.',
    keyPoints: [
      'Maintain signed payment vouchers, bank statements, and treasury challans for at least 7 years.',
      'Verify salary TDS deductions independently before monthly payroll authorization.',
      'Review Finance Act updates annually before finalizing corporate tax drafts.',
    ],
    relatedSop: 'SOP-04 & SOP-12 (Payroll & Finance)',
    sourceUrl: 'https://nbr.gov.bd/regulations/acts/income-tax-acts/eng/eng',
    sourceLabel: 'nbr.gov.bd · Income Tax Acts Portal',
    imageUrl: '/news/nbr-income-tax.jpg',
    imageAlt: 'Motijheel commercial and financial district skyline in Dhaka, Bangladesh',
    verificationStatus: 'OFFICIAL PORTAL',
  },
  {
    id: 'bdlaws-labour-act-2006',
    authority: 'Laws of Bangladesh (Ministry of Law)',
    handle: '@BDLaws_MinLaw',
    initials: 'BL',
    avatarUrl: '/news/avatars/bdlaws.svg',
    category: 'Labour & Safety',
    jurisdiction: 'Bangladesh',
    publishedAt: '2026-12-23T14:15:00Z',
    readTime: '4 min read',
    title: 'Bangladesh Labour Act, 2006 (Act XLII of 2006): Core Factory & HR Obligations',
    summary:
      'The official consolidated Bangladesh Labour Act remains the primary statutory reference for appointment letters, attendance, overtime approvals, leave tracking, grievances, and workplace safety across SMEs.',
    keyPoints: [
      'Issue written appointment letters and maintain Employee Master, Attendance, and Leave registers.',
      'Require written pre-approval for planned overtime and preserve signed wage/payslip evidence.',
      'Verify any recent statutory amendments (e.g., 2026 amendment provisions) directly against the Gazette.',
    ],
    relatedSop: 'SOP-03 (HR & Employment)',
    sourceUrl: 'https://bdlaws.minlaw.gov.bd/act-952.html',
    sourceLabel: 'bdlaws.minlaw.gov.bd · Act 952',
    imageUrl: '/news/bdlaws-labour.jpg',
    imageAlt: 'Illuminated Supreme Court of Bangladesh building in Dhaka',
    verificationStatus: 'OFFICIAL PORTAL',
  },
  {
    id: 'bsti-packaging-labeling',
    authority: 'Bangladesh Standards & Testing Institution (BSTI)',
    handle: '@BSTI_BD',
    initials: 'BS',
    avatarUrl: '/news/avatars/bsti.svg',
    category: 'Food & Quality',
    jurisdiction: 'Bangladesh',
    publishedAt: '2026-12-22T10:00:00Z',
    readTime: '3 min read',
    title: 'BSTI Mandatory Certification & Packaging Label Checks for Consumer Goods SMEs',
    summary:
      'Before releasing packaged consumer or food products to market, manufacturing SMEs must verify SKU-level mandatory Certification Marks (CM) eligibility and accurate net-weight, MRP, and expiry labeling.',
    keyPoints: [
      'Maintain a SKU-to-BSTI mandatory product matrix before launching new commercial batches.',
      'Inspect net weight on calibrated scales and verify Batch ID, Mfg/Exp date, and MRP on every label.',
      'Quarantine non-conforming batches physically and document root cause via NCR/CAPA.',
    ],
    relatedSop: 'SOP-09 (Quality Assurance)',
    sourceUrl: 'https://bsti.gov.bd/',
    sourceLabel: 'bsti.gov.bd · Official BSTI Portal',
    imageUrl: '/news/food-safety-bsti.jpg',
    imageAlt: 'Food quality assurance laboratory testing jars of spices and packaging weights',
    verificationStatus: 'LEGAL VERIFICATION REQUIRED',
  },
  {
    id: 'bfsa-food-safety-traceability',
    authority: 'Bangladesh Food Safety Authority (BFSA)',
    handle: '@BFSA_BD',
    initials: 'BF',
    avatarUrl: '/news/avatars/bfsa.svg',
    category: 'Food & Quality',
    jurisdiction: 'Bangladesh',
    publishedAt: '2026-12-21T16:40:00Z',
    readTime: '4 min read',
    title: 'Food Safety & Batch Traceability: Hygiene Controls for Agro & Spice Processors',
    summary:
      'Food and spice processing SMEs should enforce forward and backward batch traceability, food-handler hygiene clearance, and quarantine/recall readiness aligned with the Food Safety Act, 2013.',
    keyPoints: [
      'Assign unique Batch IDs linking raw spice supplier lots directly to finished cartons.',
      'Document incoming purity, moisture, and pest-free checks prior to releasing stock to production.',
      'Keep emergency recall distribution logs ready for rapid buyer notification if defects arise.',
    ],
    relatedSop: 'SOP-07 & SOP-09 (Production & Food Safety)',
    sourceUrl: 'https://bfsa.gov.bd/',
    sourceLabel: 'bfsa.gov.bd · Official BFSA Portal',
    imageUrl: '/news/bfsa-food-safety.jpg',
    imageAlt: 'Local outdoor food and spice market stall inspected for quality and hygiene',
    verificationStatus: 'LEGAL VERIFICATION REQUIRED',
  },
  {
    id: 'dife-factory-licensing',
    authority: 'Dept. of Inspection for Factories & Establishments',
    handle: '@DIFE_BD',
    initials: 'DI',
    avatarUrl: '/news/avatars/dife.svg',
    category: 'Labour & Safety',
    jurisdiction: 'Bangladesh',
    publishedAt: '2026-12-20T09:30:00Z',
    readTime: '3 min read',
    title: 'DIFE Factory Inspection Readiness: Active Licenses, PPE Logs & Safety Walkdowns',
    summary:
      'Manufacturing sites should maintain active DIFE factory license records, machine guard inspections, documented PPE issuance, and unlocked emergency exits for routine or unannounced inspections.',
    keyPoints: [
      'Post active license copies at plant noticeboards and track renewal windows 45–60 days ahead.',
      'Conduct monthly safety walkdowns covering electrical panels, guards, first-aid, and exits.',
      'Verify inspector credentials politely and retain signed copies of any inspection report.',
    ],
    relatedSop: 'SOP-02 & SOP-08 (Licensing & OHS)',
    sourceUrl: 'https://dife.gov.bd/',
    sourceLabel: 'dife.gov.bd · Official DIFE Portal',
    imageUrl: '/news/dife-factory.jpg',
    imageAlt: 'Industrial manufacturing factory facility',
    verificationStatus: 'OFFICIAL PORTAL',
  },
  {
    id: 'doe-ecr-2023',
    authority: 'Department of Environment (DoE)',
    handle: '@DoE_BD',
    initials: 'DE',
    avatarUrl: '/news/avatars/doe.svg',
    category: 'Environment',
    jurisdiction: 'Bangladesh',
    publishedAt: '2026-12-19T12:00:00Z',
    readTime: '4 min read',
    title: 'DoE Environmental Clearance & Waste Segregation Checklist for Manufacturing Units',
    summary:
      'Operating units must verify their industrial category and Environmental Clearance Certificate (ECC) renewal schedule directly under Environment Conservation Rules, 2023, replacing outdated 1997 references.',
    keyPoints: [
      'Confirm Schedule-1 category and whether washdown/process effluent requires ETP review.',
      'Segregate recyclable, organic, and hazardous waste into labeled covered bins away from drains.',
      'Hand industrial waste only to authorized municipal or licensed collectors and archive receipts.',
    ],
    relatedSop: 'SOP-11 (Environmental Compliance)',
    sourceUrl: 'https://doe.gov.bd/',
    sourceLabel: 'doe.gov.bd · Official DoE Portal',
    imageUrl: '/news/doe-ecr-2023.jpg',
    imageAlt: 'Industrial wastewater and environmental treatment plant facility',
    verificationStatus: 'OFFICIAL PORTAL',
  },
  {
    id: 'fscd-fire-license-drills',
    authority: 'Fire Service & Civil Defence (FSCD)',
    handle: '@FSCD_BD',
    initials: 'FS',
    avatarUrl: '/news/avatars/fscd.svg',
    category: 'Labour & Safety',
    jurisdiction: 'Bangladesh',
    publishedAt: '2026-12-18T08:45:00Z',
    readTime: '3 min read',
    title: 'Fire Safety & Emergency Evacuation Readiness: Extinguishers, Clear Aisles & Drills',
    summary:
      'Industrial facilities and regional depots should keep fire licenses current, preserve unobstructed 1m clearance around panels and extinguishers, and log semi-annual evacuation drills.',
    keyPoints: [
      'Track fire license renewal reminders inside the central License & Permit Register.',
      'Log extinguisher service tags, evacuation timing, and worker headcounts during drills.',
      'Display emergency contact numbers (Fire Service / 999) visibly across every shift floor.',
    ],
    relatedSop: 'SOP-08 (Health, Safety & Emergency)',
    sourceUrl: 'https://fireservice.gov.bd/',
    sourceLabel: 'fireservice.gov.bd · Official FSCD Portal',
    imageUrl: '/news/fscd-fire.jpg',
    imageAlt: 'Fire safety extinguisher equipment for workplace emergency readiness',
    verificationStatus: 'OFFICIAL PORTAL',
  },
  {
    id: 'dncrp-consumer-protection',
    authority: 'Directorate of National Consumer Rights Protection',
    handle: '@DNCRP_BD',
    initials: 'DN',
    avatarUrl: '/news/avatars/dncrp.svg',
    category: 'Food & Quality',
    jurisdiction: 'Bangladesh',
    publishedAt: '2026-12-17T15:10:00Z',
    readTime: '3 min read',
    title: 'Consumer Rights & Pricing Controls: MRP Discipline and Batch-Linked Complaint Logs',
    summary:
      'Consumer goods distributors and SMEs selling domestically must avoid overpricing above printed MRP, ensure honest ingredient/product descriptions, and log every complaint linked to its Batch ID.',
    keyPoints: [
      'Acknowledge customer complaints promptly and record defect photos plus exact Batch ID.',
      'Inspect retention samples before authorizing replacements, refunds, or credit notes.',
      'Escalate any DNCRP notice or safety complaint immediately to MD and External Legal Counsel.',
    ],
    relatedSop: 'SOP-14 (Sales & Consumer Protection)',
    sourceUrl: 'https://dncrp.gov.bd/',
    sourceLabel: 'dncrp.gov.bd · Official DNCRP Portal',
    imageUrl: '/news/dncrp-consumer.jpg',
    imageAlt: 'Dhaka New Market retail commercial hub in Bangladesh',
    verificationStatus: 'LEGAL VERIFICATION REQUIRED',
  },
  {
    id: 'dpp-gazette-rjsc-governance',
    authority: 'Bangladesh Government Press & RJSC',
    handle: '@DPP_Gazette',
    initials: 'BG',
    avatarUrl: '/news/avatars/gazette.svg',
    category: 'Corporate & Trade',
    jurisdiction: 'Bangladesh',
    publishedAt: '2026-12-16T10:20:00Z',
    readTime: '3 min read',
    title: 'Official Bangladesh Gazette & Corporate Governance: Track Amendments Without Guesswork',
    summary:
      'Always validate enacted Acts, Ordinances, SROs, and company filing deadlines against primary Bangladesh Government Press Gazette PDFs rather than secondary blog summaries or unverified AI outputs.',
    keyPoints: [
      'Preserve original PDFs with SHA-256 hashes inside your regulatory change archive.',
      'Record board/management review minutes in writing within 5 working days of decisions.',
      'Route high-risk regulatory interpretations and statutory notices to External Legal Counsel.',
    ],
    relatedSop: 'SOP-01 & SOP-17 (Governance & Monitoring)',
    sourceUrl: 'https://gazettes.dpp.gov.bd/',
    sourceLabel: 'gazettes.dpp.gov.bd · Official Gazette',
    imageUrl: '/news/dpp-gazette.jpg',
    imageAlt: 'Jatiya Sangsad Bhaban — National Parliament House of Bangladesh in Dhaka',
    verificationStatus: 'OFFICIAL PORTAL',
  },
];
