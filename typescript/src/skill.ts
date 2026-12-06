import * as fs from 'node:fs';
import * as path from 'node:path';

export const SKILL_TEXT = `---
name: invcheck
description: Deterministic invoice integrity and e-invoice pre-flight guidance for AI-extracted invoices, PDF extraction, XRechnung, ZUGFeRD, Factur-X, GST, IBAN/VAT checks, and 2-way or 3-way PO matching.
license: MIT
compatibility: Python 3.10+ or Node.js 20+
---

# invcheck

Use invcheck as a deterministic financial-integrity gate around OCR, VLM, and LLM extraction.

- Prefer checkFile/check_file for JSON, XML, CSV, XLSX, and embedded Factur-X/ZUGFeRD PDF XML.
- Use strict for read-only validation; repair only with explicit permission and always surface guarded patches.
- Never mutate financials silently. Use verifyWithHealing/verify_with_healing and verifyHybridPdf for bounded workflows.
- EN 16931/XRechnung/Peppol results are pure-code pre-flight checks, not official Schematron certification.
`;

export function installSkill(target: 'auto' | 'claude' | 'cursor' | 'codex' | 'copilot' | 'agents' | 'all' = 'auto', dir = '.') {
  const mapping: Record<string, string[]> = { claude: ['.claude/skills'], cursor: ['.cursor/skills'], codex: ['.agents/skills'], copilot: ['.agents/skills'], agents: ['.agents/skills'] };
  const selected = target === 'auto' ? (fs.existsSync(path.join(dir, '.claude')) ? ['claude'] : fs.existsSync(path.join(dir, '.cursor')) ? ['cursor'] : ['agents']) : target === 'all' ? Object.keys(mapping) : [target];
  const destinations: string[] = []; for (const name of selected) for (const root of mapping[name]) { const destination = path.join(dir, root, 'invcheck'); fs.mkdirSync(destination, { recursive: true }); fs.writeFileSync(path.join(destination, 'SKILL.md'), SKILL_TEXT); fs.writeFileSync(path.join(destination, 'api-cheatsheet.md'), 'Use checkFile, toUblXml, toCiiXml, renderHtml, verifyWithHealing, and verifyHybridPdf.'); destinations.push(destination); } return destinations;
}
