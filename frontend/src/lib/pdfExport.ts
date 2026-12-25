import jsPDF from 'jspdf';
import autoTable from 'jspdf-autotable';
import type { ActionPlanResponse } from './types';

function safeFilename(raw: string): string {
  return (raw || 'LexGOV_Audit_Report')
    .replace(/[^a-zA-Z0-9_-]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 60);
}

export function exportActionPlanPdf(plan: ActionPlanResponse, adjustedScore?: number): void {
  const doc = new jsPDF({ orientation: 'portrait', unit: 'pt', format: 'a4' });
  const pageWidth = doc.internal.pageSize.getWidth();
  const pageHeight = doc.internal.pageSize.getHeight();
  const margin = 40;
  const contentWidth = pageWidth - margin * 2;
  const teal: [number, number, number] = [13, 110, 110];
  const slate900: [number, number, number] = [15, 23, 42];
  const slate600: [number, number, number] = [71, 85, 105];

  // Header Banner
  doc.setFillColor(...teal);
  doc.rect(0, 0, pageWidth, 86, 'F');

  doc.setTextColor(255, 255, 255);
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(18);
  doc.text('LexGOV AI', margin, 36);

  doc.setFont('helvetica', 'normal');
  doc.setFontSize(10);
  doc.text('Compliance Audit Report & Corrective Action Plan', margin, 54);
  doc.setFontSize(8.5);
  doc.text(
    `Generated: ${new Date(plan.created_at || Date.now()).toLocaleDateString('en-GB', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    })}  |  Report ID: ${plan.id.slice(0, 12)}`,
    margin,
    70,
  );

  let y = 108;

  // Demo Banner if sample regulation
  if (plan.is_demo_regulation) {
    doc.setFillColor(254, 243, 199);
    doc.setDrawColor(245, 158, 11);
    doc.roundedRect(margin, y, contentWidth, 26, 4, 4, 'FD');
    doc.setTextColor(146, 64, 14);
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(8.5);
    doc.text(
      'DEMO / HYPOTHETICAL BENCHMARK — Not an official statutory order. Verify against official Bangladesh Gazette.',
      margin + 10,
      y + 16,
    );
    y += 38;
  }

  // Metadata Summary Grid
  const score = adjustedScore ?? plan.impact_score;
  autoTable(doc, {
    startY: y,
    margin: { left: margin, right: margin },
    theme: 'grid',
    styles: { fontSize: 8.5, cellPadding: 6, textColor: slate900, lineColor: [220, 233, 231] },
    headStyles: { fillColor: [240, 249, 248], textColor: teal, fontStyle: 'bold' },
    head: [['Organization', 'SOP Document', 'Regulation Benchmark', 'Impact Score', 'Urgency']],
    body: [
      [
        plan.company || '—',
        plan.document_name || '—',
        plan.regulation || '—',
        `${score} / 100`,
        (plan.urgency || 'medium').toUpperCase(),
      ],
    ],
  });

  y = (doc as unknown as { lastAutoTable: { finalY: number } }).lastAutoTable.finalY + 18;

  // Executive Summary
  doc.setTextColor(...slate900);
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(12);
  doc.text('Executive Change Summary', margin, y);
  y += 14;

  doc.setTextColor(...slate600);
  doc.setFont('helvetica', 'normal');
  doc.setFontSize(9);
  const summaryLines = doc.splitTextToSize(plan.change_summary || 'No change summary recorded.', contentWidth);
  doc.text(summaryLines, margin, y);
  y += summaryLines.length * 12 + 12;

  // Legal Source Verification Summary
  const vSum = plan.legal_source_verification_summary;
  if (vSum) {
    doc.setTextColor(...slate900);
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(11);
    doc.text('Legal Source Verification Summary', margin, y);
    y += 8;

    autoTable(doc, {
      startY: y,
      margin: { left: margin, right: margin },
      theme: 'grid',
      styles: { fontSize: 8, cellPadding: 5, halign: 'center', textColor: slate900 },
      headStyles: { fillColor: teal, textColor: [255, 255, 255], fontStyle: 'bold' },
      head: [['Total Refs', 'Verified', 'Partially Verified', 'Unverified', 'Mismatches', 'Pending Reviews']],
      body: [
        [
          vSum.total_legal_references,
          vSum.verified_references,
          vSum.partially_verified_references,
          vSum.unverified_references,
          vSum.citation_mismatches,
          vSum.pending_legal_reviews,
        ],
      ],
    });
    y = (doc as unknown as { lastAutoTable: { finalY: number } }).lastAutoTable.finalY + 18;
  }

  // Findings Table
  doc.setTextColor(...slate900);
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(12);
  doc.text(`Compliance Findings (${plan.findings.length})`, margin, y);
  y += 8;

  if (plan.findings.length > 0) {
    autoTable(doc, {
      startY: y,
      margin: { left: margin, right: margin },
      styles: { fontSize: 7.5, cellPadding: 5, valign: 'top', textColor: slate900, lineColor: [226, 232, 240] },
      headStyles: { fillColor: slate900, textColor: [255, 255, 255], fontStyle: 'bold' },
      columnStyles: {
        0: { cellWidth: 22 },
        1: { cellWidth: 52 },
        2: { cellWidth: 165 },
        3: { cellWidth: 130 },
        4: { cellWidth: 78 },
        5: { cellWidth: 68 },
      },
      head: [['#', 'Severity', 'Issue & Explanation', 'Citation / Provision', 'Verification', 'Owner']],
      body: plan.findings.map((f, idx) => [
        String(idx + 1),
        (f.severity || 'medium').toUpperCase(),
        `${f.issue}\n${f.explanation}`,
        `${f.citation?.source || 'Unverified'}\n${f.citation?.section || 'Unknown'}\n"${(f.citation?.text_snippet || '').slice(0, 140)}"`,
        (f.verification_status || (f.flagged_for_review ? 'REVIEW REQUIRED' : 'MATCHED')).replace(/_/g, ' '),
        f.action_owner || 'Unassigned',
      ]),
    });
    y = (doc as unknown as { lastAutoTable: { finalY: number } }).lastAutoTable.finalY + 18;
  } else {
    doc.setFont('helvetica', 'normal');
    doc.setFontSize(9);
    doc.setTextColor(...slate600);
    doc.text('No compliance findings recorded for this audit.', margin, y + 8);
    y += 26;
  }

  // Policy Draft Amendments
  if (plan.policy_draft && plan.policy_draft.length > 0) {
    if (y > pageHeight - 120) {
      doc.addPage();
      y = 44;
    }
    doc.setTextColor(...slate900);
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(12);
    doc.text('Draft SOP Amendments (Pending Human Legal Review)', margin, y);
    y += 8;

    autoTable(doc, {
      startY: y,
      margin: { left: margin, right: margin },
      styles: { fontSize: 8, cellPadding: 5, textColor: slate900 },
      headStyles: { fillColor: teal, textColor: [255, 255, 255] },
      columnStyles: { 0: { cellWidth: 28 } },
      head: [['#', 'Proposed Replacement Clause']],
      body: plan.policy_draft.map((clause, i) => [String(i + 1), clause]),
    });
    y = (doc as unknown as { lastAutoTable: { finalY: number } }).lastAutoTable.finalY + 18;
  }

  // Operational & Technical Fixes
  if (plan.technical_fixes && plan.technical_fixes.length > 0) {
    if (y > pageHeight - 120) {
      doc.addPage();
      y = 44;
    }
    doc.setTextColor(...slate900);
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(12);
    doc.text('Operational & System Fixes', margin, y);
    y += 8;

    autoTable(doc, {
      startY: y,
      margin: { left: margin, right: margin },
      styles: { fontSize: 8, cellPadding: 5, textColor: slate900 },
      headStyles: { fillColor: [51, 65, 85], textColor: [255, 255, 255] },
      columnStyles: { 0: { cellWidth: 28 } },
      head: [['#', 'Recommended Action']],
      body: plan.technical_fixes.map((fix, i) => [String(i + 1), fix]),
    });
    y = (doc as unknown as { lastAutoTable: { finalY: number } }).lastAutoTable.finalY + 16;
  }

  // Disclaimer Box
  if (y > pageHeight - 80) {
    doc.addPage();
    y = 44;
  }
  doc.setFillColor(248, 250, 252);
  doc.setDrawColor(203, 213, 225);
  const disclaimerText =
    plan.disclaimer ||
    'Automated compliance assistance only — not licensed legal advice. Verify every statutory requirement, deadline, and penalty against official Bangladesh Gazette sources and qualified legal counsel.';
  const dLines = doc.splitTextToSize(disclaimerText, contentWidth - 16);
  const boxH = dLines.length * 11 + 14;
  doc.roundedRect(margin, y, contentWidth, boxH, 4, 4, 'FD');
  doc.setTextColor(...slate600);
  doc.setFont('helvetica', 'italic');
  doc.setFontSize(7.5);
  doc.text(dLines, margin + 8, y + 12);

  // Page Numbers Footer
  const totalPages = doc.getNumberOfPages();
  for (let p = 1; p <= totalPages; p += 1) {
    doc.setPage(p);
    doc.setFont('helvetica', 'normal');
    doc.setFontSize(7.5);
    doc.setTextColor(148, 163, 184);
    doc.text('LexGOV AI — Bangladesh Regulatory Intelligence & Compliance Platform', margin, pageHeight - 18);
    doc.text(`Page ${p} of ${totalPages}`, pageWidth - margin, pageHeight - 18, { align: 'right' });
  }

  const outName = `LexGOV_Audit_${safeFilename(plan.company)}_${plan.id.slice(0, 8)}.pdf`;
  doc.save(outName);
}
