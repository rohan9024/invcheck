import { mkdir, writeFile } from 'node:fs/promises';

const exportsList = [
  'MCP_TOOLS', 'PROFILES', 'PreciseDecimal', 'applyPatches', 'currencyMinorUnits',
  'fromAzure', 'fromDocling', 'fromGoogleDocumentAI', 'fromLLM', 'fromMarkItDown',
  'fromTextract', 'getProfile', 'handleMcpCall', 'isNormalizedInvoice',
  'matchDocuments', 'normalizeInvoice', 'parseCleanNumber', 'parseXmlInvoice',
  'repairInvoice', 'serveMcp', 'solveTaxInclusive', 'suggestPatches',
  'toLLMFeedback', 'validateABN', 'validateExtraction', 'validateFrenchVAT',
  'validateGermanVAT', 'validateIBAN', 'validateUKVAT', 'validateUSEIN',
  'verifyInvoice', 'verifyNormalizedInvoice', 'verifyQrPayload', 'zodMiddleware'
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
