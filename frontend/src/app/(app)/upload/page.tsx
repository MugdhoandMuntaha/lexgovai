'use client';

import React, { useState, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import {
  UploadCloud,
  FileText,
  CheckCircle2,
  ArrowRight,
  Building2,
  Briefcase,
  Globe,
  RefreshCw,
  Sparkles,
  Scale,
  AlertCircle,
  X,
  ShieldCheck,
} from 'lucide-react';
import { createCompanyProfile, listCompanyProfiles, uploadDocument, uploadSampleDocument } from '@/lib/api';
import { loadWorkspace, saveWorkspace } from '@/lib/session';
import { DocumentUploadResponse, ApiError } from '@/lib/types';
import { StartFreshWizard } from '@/components/StartFreshWizard';
import { useAuth } from '@/context/AuthContext';
import { FeatureGate } from '@/components/FeatureGate';

const regulationsCatalog = [
  { id: 'nbr-vat-sro-4.2', title: 'NBR VAT SRO Clause 4.2 (Value Added Tax)', sector: 'Logistics / Trade', isDemo: true },
  { id: 'bangladesh-labor-act-2023', title: 'Bangladesh Labor Act (Amendment 2023)', sector: 'Human Resources / Manufacturing', isDemo: false },
  { id: 'income-tax-act-2023', title: 'Bangladesh Income Tax Act 2023 (Digital Disallowance)', sector: 'Finance / Corporate', isDemo: false },
];

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function UploadContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { openUpgradeModal } = useAuth();

  const paramRegulation = searchParams.get('regulation') || 'nbr-vat-sro-4.2';

  const [mode, setMode] = useState<'upload' | 'start_fresh'>('upload');
  const [selectedRegulation, setSelectedRegulation] = useState<string>(paramRegulation);
  const [companyName, setCompanyName] = useState('Apex Logistics Bangladesh Ltd.');
  const [industry, setIndustry] = useState('Logistics & Freight Services');
  const [country, setCountry] = useState('Bangladesh');

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const activeReg = regulationsCatalog.find((r) => r.id === selectedRegulation) || regulationsCatalog[0];

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setSelectedFile(e.target.files[0]);
      setError(null);
    }
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) {
      const ext = file.name.toLowerCase();
      if (!ext.endsWith('.pdf') && !ext.endsWith('.txt')) {
        setError('Please drop a PDF (.pdf) or Plain Text (.txt) file.');
        return;
      }
      setSelectedFile(file);
      setError(null);
    }
  };

  const finishIngestion = (companyId: string, doc: DocumentUploadResponse) => {
    const regObj = regulationsCatalog.find((r) => r.id === selectedRegulation) || regulationsCatalog[0];
    saveWorkspace({
      companyProfileId: companyId,
      companyName,
      documentId: doc.document_id,
      documentName: doc.filename,
      sections: doc.sections,
      regulationId: regObj.id,
      regulationTitle: regObj.title,
    });
    setSuccessMsg(
      `"${doc.filename}" indexed into ChromaDB: ${doc.chunk_count} chunks across ${doc.sections.length} sections. Benchmark law: ${regObj.title}. Opening pipeline...`,
    );
    setTimeout(() => router.push('/analysis'), 1500);
  };

  const resolveCompanyProfileId = async (description: string): Promise<string> => {
    const trimmed = companyName.trim().toLowerCase();
    const cached = loadWorkspace();
    if (cached?.companyProfileId && cached.companyName.trim().toLowerCase() === trimmed) {
      return cached.companyProfileId;
    }
    try {
      const existing = await listCompanyProfiles();
      const match = existing.find((c) => c.company_name.trim().toLowerCase() === trimmed);
      if (match) {
        return match.id;
      }
    } catch {
      // Fall through to creation if listing is unavailable
    }
    const profile = await createCompanyProfile({
      company_name: companyName,
      industry,
      country,
      description,
    });
    return profile.id;
  };

  const handleUsePresetSample = async () => {
    setLoading(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const profileId = await resolveCompanyProfileId(
        'Dhaka-based freight forwarding and trade logistics SME.',
      );
      const doc = await uploadSampleDocument(profileId);
      finishIngestion(profileId, doc);
    } catch (err: unknown) {
      if (err instanceof ApiError && (err.status === 403 || err.status === 429)) {
        openUpgradeModal(err.capability || 'SOP Ingestion', err.required_plan || err.upgrade_to || 'starter');
      } else {
        console.error(err);
      }
      setError(err instanceof Error ? err.message : 'Failed to ingest sample document.');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setError('Please choose a PDF or TXT file to upload.');
      return;
    }

    setLoading(true);
    setError(null);
    setSuccessMsg(null);

    try {
      const profileId = await resolveCompanyProfileId(
        `Ingested ${selectedFile.name} on ${new Date().toLocaleDateString()}`,
      );

      const doc = await uploadDocument(profileId, selectedFile);
      finishIngestion(profileId, doc);
    } catch (err: unknown) {
      if (err instanceof ApiError && (err.status === 403 || err.status === 429)) {
        openUpgradeModal(err.capability || 'SOP Upload', err.required_plan || err.upgrade_to || 'starter');
      } else {
        console.error(err);
      }
      setError(err instanceof Error ? err.message : 'Failed to complete document ingestion.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-8 py-4 sm:py-6">
      {/* Centered Editorial Header */}
      <div className="text-center space-y-3">
        <div className="inline-flex items-center gap-2 rounded-full border border-[#c7dfdd] bg-[#e8f5f4] px-3.5 py-1.5 text-xs font-semibold text-[#0d6e6e]">
          <ShieldCheck className="h-3.5 w-3.5" />
          <span>Ingestion Wizard &middot; ChromaDB Vector Indexing</span>
        </div>
        <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-slate-900">
          SOP Document <span className="text-[#0d6e6e]">Ingestion</span>
        </h1>
        <p className="mx-auto max-w-2xl text-sm text-slate-600 leading-relaxed">
          Upload your company Standard Operating Procedures (PDF or TXT) to index them for
          multi-agent regulatory benchmarking and source-verified gap analysis.
        </p>
      </div>

      {/* Mode Selector Pill Toggle */}
      <div className="flex items-center justify-center">
        <div className="inline-flex rounded-full border border-[#dce9e7] bg-[#edf4f3] p-1 shadow-2xs">
          <button
            type="button"
            onClick={() => setMode('upload')}
            className={`inline-flex h-10 items-center gap-2 rounded-full px-5 text-xs font-semibold transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] ${
              mode === 'upload'
                ? 'bg-white text-slate-900 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <FileText className={`h-4 w-4 ${mode === 'upload' ? 'text-[#0d6e6e]' : 'text-slate-400'}`} />
            <span>I have an SOP document</span>
          </button>

          <button
            type="button"
            onClick={() => setMode('start_fresh')}
            className={`inline-flex h-10 items-center gap-2 rounded-full px-5 text-xs font-semibold transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] ${
              mode === 'start_fresh'
                ? 'bg-white text-slate-900 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Sparkles className={`h-4 w-4 ${mode === 'start_fresh' ? 'text-[#0d6e6e]' : 'text-slate-400'}`} />
            <span>Start Fresh (No SOP yet)</span>
          </button>
        </div>
      </div>

      {mode === 'start_fresh' ? (
        <StartFreshWizard
          onSOPCreated={(doc) => {
            finishIngestion(doc.company_profile_id, doc);
          }}
        />
      ) : (
        <FeatureGate capability="sop_upload" featureName="SOP Document Upload & Indexing" requiredPlan="starter">
          <form onSubmit={handleSubmit} className="space-y-6">
            {/* Step 1: Target Regulation & Company Profile */}
            <div className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-8 shadow-[0_8px_28px_rgba(15,23,42,0.04)] space-y-6">
              <div className="flex items-center gap-3 border-b border-slate-100 pb-4">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#0d6e6e] text-xs font-bold text-white">
                  1
                </span>
                <div>
                  <h2 className="text-base font-bold text-slate-900">
                    Target Regulation &amp; Company Profile
                  </h2>
                  <p className="text-xs text-slate-500">
                    Choose the regulatory benchmark and confirm your organization details.
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                {/* Target Regulation Selector */}
                <div className="md:col-span-2 space-y-2">
                  <label
                    htmlFor="reg-benchmark"
                    className="block text-xs font-semibold text-slate-700"
                  >
                    Target Statutory Regulation Benchmark
                  </label>
                  <div className="relative">
                    <Scale className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-[#0d6e6e]" />
                    <select
                      id="reg-benchmark"
                      value={selectedRegulation}
                      onChange={(e) => setSelectedRegulation(e.target.value)}
                      className="h-11 w-full rounded-xl border border-[#dce5e4] bg-[#f8fbfb] pl-10 pr-4 text-xs font-semibold text-slate-900 outline-none transition-colors focus:border-[#0d6e6e] focus:bg-white focus:ring-2 focus:ring-[#0d6e6e]/15"
                    >
                      {regulationsCatalog.map((r) => (
                        <option key={r.id} value={r.id}>
                          {r.title} — [{r.sector}]
                        </option>
                      ))}
                    </select>
                  </div>
                  {activeReg.isDemo && (
                    <p className="flex items-center gap-1.5 text-[11px] text-amber-800">
                      <AlertCircle className="h-3.5 w-3.5 shrink-0 text-amber-600" />
                      <span>
                        Demo/hypothetical scenario — findings will require independent verification against official NBR publications.
                      </span>
                    </p>
                  )}
                </div>

                {/* Company Legal Name */}
                <div className="space-y-1.5">
                  <label
                    htmlFor="company-name"
                    className="block text-xs font-semibold text-slate-700"
                  >
                    Company Legal Name
                  </label>
                  <div className="relative">
                    <Building2 className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                    <input
                      id="company-name"
                      type="text"
                      value={companyName}
                      onChange={(e) => setCompanyName(e.target.value)}
                      className="h-11 w-full rounded-xl border border-[#dce5e4] bg-[#f8fbfb] pl-10 pr-3.5 text-xs font-medium text-slate-900 outline-none transition-colors focus:border-[#0d6e6e] focus:bg-white focus:ring-2 focus:ring-[#0d6e6e]/15"
                      required
                    />
                  </div>
                </div>

                {/* Industry Sector */}
                <div className="space-y-1.5">
                  <label
                    htmlFor="industry-sector"
                    className="block text-xs font-semibold text-slate-700"
                  >
                    Industry Sector
                  </label>
                  <div className="relative">
                    <Briefcase className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                    <input
                      id="industry-sector"
                      type="text"
                      value={industry}
                      onChange={(e) => setIndustry(e.target.value)}
                      className="h-11 w-full rounded-xl border border-[#dce5e4] bg-[#f8fbfb] pl-10 pr-3.5 text-xs font-medium text-slate-900 outline-none transition-colors focus:border-[#0d6e6e] focus:bg-white focus:ring-2 focus:ring-[#0d6e6e]/15"
                      required
                    />
                  </div>
                </div>

                {/* Jurisdiction */}
                <div className="md:col-span-2 space-y-1.5">
                  <label
                    htmlFor="jurisdiction"
                    className="block text-xs font-semibold text-slate-700"
                  >
                    Jurisdiction
                  </label>
                  <div className="relative">
                    <Globe className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                    <input
                      id="jurisdiction"
                      type="text"
                      value={country}
                      onChange={(e) => setCountry(e.target.value)}
                      className="h-11 w-full rounded-xl border border-[#dce5e4] bg-[#f8fbfb] pl-10 pr-3.5 text-xs font-medium text-slate-900 outline-none transition-colors focus:border-[#0d6e6e] focus:bg-white focus:ring-2 focus:ring-[#0d6e6e]/15"
                      required
                    />
                  </div>
                </div>
              </div>
            </div>

            {/* Step 2: File Upload Zone */}
            <div className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-8 shadow-[0_8px_28px_rgba(15,23,42,0.04)] space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
                <div className="flex items-center gap-3">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#0d6e6e] text-xs font-bold text-white">
                    2
                  </span>
                  <div>
                    <h2 className="text-base font-bold text-slate-900">
                      Select SOP Document
                    </h2>
                    <p className="text-xs text-slate-500">
                      Upload a PDF or Plain Text (.txt) policy document up to 10 MB.
                    </p>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={handleUsePresetSample}
                  disabled={loading}
                  className="inline-flex h-9 items-center gap-1.5 rounded-full border border-[#c7dfdd] bg-[#e8f5f4] hover:bg-[#d8eeec] px-4 text-xs font-semibold text-[#0d6e6e] transition-colors disabled:opacity-50"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  <span>Use Sample SOP</span>
                </button>
              </div>

              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setIsDragging(true);
                }}
                onDragLeave={() => setIsDragging(false)}
                onDrop={handleDrop}
                className={`rounded-2xl border-2 border-dashed p-8 sm:p-10 text-center transition-colors ${
                  isDragging
                    ? 'border-[#0d6e6e] bg-[#e8f5f4]'
                    : selectedFile
                    ? 'border-[#9ecbc7] bg-[#f2f9f8]'
                    : 'border-[#cfe2e0] bg-[#f8fbfb] hover:border-[#0d6e6e]/60 hover:bg-[#f2f9f8]'
                }`}
              >
                <input
                  type="file"
                  id="sop-file"
                  accept=".pdf,.txt"
                  onChange={handleFileChange}
                  className="hidden"
                />

                {selectedFile ? (
                  <div className="mx-auto flex max-w-md items-center justify-between gap-3 rounded-2xl border border-[#c7dfdd] bg-white px-4 py-3 text-left shadow-2xs">
                    <div className="flex items-center gap-3 min-w-0">
                      <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#e8f5f4] text-[#0d6e6e]">
                        <FileText className="h-5 w-5" />
                      </span>
                      <div className="min-w-0">
                        <div className="truncate text-xs font-bold text-slate-900">
                          {selectedFile.name}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          {formatFileSize(selectedFile.size)} &middot; Ready to index
                        </div>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSelectedFile(null)}
                      aria-label="Remove selected file"
                      className="rounded-full p-1.5 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </div>
                ) : (
                  <label htmlFor="sop-file" className="block cursor-pointer space-y-3">
                    <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-[#e8f5f4] text-[#0d6e6e] border border-[#c7dfdd]">
                      <UploadCloud className="h-6 w-6" />
                    </div>
                    <div className="space-y-1">
                      <div className="text-sm font-bold text-slate-900">
                        Click to upload <span className="font-normal text-slate-500">or drag and drop</span>
                      </div>
                      <p className="text-xs text-slate-500">
                        Supports PDF (including text extraction) or Plain Text (.txt)
                      </p>
                    </div>
                  </label>
                )}
              </div>

              {/* Compact 3-step expectation strip */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1 text-[11px] text-slate-600">
                {[
                  { num: '01', text: 'Extract & split sections into chunks' },
                  { num: '02', text: 'Generate vector embeddings in ChromaDB' },
                  { num: '03', text: 'Run 5-agent compliance & citation check' },
                ].map((s) => (
                  <div
                    key={s.num}
                    className="flex items-center gap-2 rounded-xl border border-slate-100 bg-slate-50/80 px-3 py-2"
                  >
                    <span className="font-mono text-[10px] font-bold text-[#0d6e6e]">{s.num}</span>
                    <span>{s.text}</span>
                  </div>
                ))}
              </div>
            </div>

            {error && (
              <div
                role="alert"
                className="flex items-start gap-2.5 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-xs font-medium text-rose-700"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-500" />
                <span>{error}</span>
              </div>
            )}

            {successMsg && (
              <div className="flex items-center gap-2.5 rounded-2xl border border-[#b7d6d4] bg-[#e8f5f4] p-4 text-xs font-semibold text-[#0d6e6e]">
                <CheckCircle2 className="h-4 w-4 shrink-0" />
                <span>{successMsg}</span>
              </div>
            )}

            <button
              type="submit"
              disabled={loading || !selectedFile}
              className={`flex h-12 w-full items-center justify-center gap-2 rounded-full text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] focus-visible:ring-offset-2 ${
                loading || !selectedFile
                  ? 'cursor-not-allowed bg-slate-200 text-slate-500'
                  : 'bg-[#0d6e6e] text-white shadow-[0_6px_18px_rgba(13,110,110,0.22)] hover:bg-[#0a5959]'
              }`}
            >
              {loading ? (
                <>
                  <RefreshCw className="h-4 w-4 animate-spin" />
                  <span>Processing &amp; Indexing Vector Embeddings...</span>
                </>
              ) : (
                <>
                  <span>Index SOP &amp; Proceed to Multi-Agent Analysis</span>
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
          </form>
        </FeatureGate>
      )}
    </div>
  );
}

export default function UploadPage() {
  return (
    <Suspense
      fallback={
        <div className="py-20 text-center text-xs font-medium text-slate-500">
          Loading SOP Ingestion...
        </div>
      }
    >
      <UploadContent />
    </Suspense>
  );
}
