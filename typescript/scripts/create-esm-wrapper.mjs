import { mkdir, writeFile } from 'node:fs/promises';

const exportsList = [
  'MCP_TOOLS', 'PROFILES', 'PreciseDecimal', 'applyPatches', 'currencyMinorUnits',
  'fromAzure', 'fromDocling', 'fromGoogleDocumentAI', 'fromLLM', 'fromMarkItDown',
  'fromTextract', 'fromReducto', 'fromVeryfi', 'fromMistralOCR', 'registerExtractorAdapter', 'fromExtractor', 'getProfile', 'handleMcpCall', 'isNormalizedInvoice',
  'matchDocuments', 'normalizeInvoice', 'parseCleanNumber', 'parseXmlInvoice',
  'repairInvoice', 'serveMcp', 'solveTaxInclusive', 'suggestPatches',
  'toLLMFeedback', 'validateABN', 'validateExtraction', 'validateFrenchVAT',
  'validateGermanVAT', 'validateIBAN', 'validateUKVAT', 'validateUSEIN',
  'verifyInvoice', 'verifyNormalizedInvoice', 'verifyQrPayload', 'zodMiddleware',
  'checkFile', 'check_file', 'verifyHybridPdf', 'checkTaxId', 'validateBIC', 'validateSIREN', 'validateSIRET', 'validateCNPJ',
  'taxRates', 'isKnownTaxRate', 'validateEInvoice', 'toUblPayload', 'toCiiReadyDict', 'runOfficialValidator',
  'withInvCheck', 'invcheckSchema', 'verifyObjectResult', 'withInvCheckRetry', 'makeAuditReceipt', 'sha256', 'benchmarkCases', 'runBuiltinBenchmark', 'toUblXml', 'toCiiXml', 'to_ubl_xml', 'to_cii_xml', 'renderHtml', 'toDatevExtf', 'reconcilePayouts', 'MUTATIONS', 'corruptInvoice', 'generateFuzzSuite', 'analyzeInvoiceBatch', 'dualCurrencyCheck', 'toW3cProv', 'toOtelAttributes', 'recordOtelSpan', 'SKILL_TEXT', 'installSkill', 'doctor'
];

const lines = [
  "import core from './index.js';",
  'export default core;',
  ...exportsList.map((name) => `export const ${name} = core.${name};`),
  ''
];

await mkdir('dist', { recursive: true });
await writeFile('dist/index.mjs', lines.join('\n'), 'utf8');
await writeFile('dist/invcheck-mcp.js', '#!/usr/bin/env node\nprocess.argv[1] = "invcheck-mcp";\nrequire("./cli.js");\n', 'utf8');
