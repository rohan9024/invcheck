import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { verifyInvoice } from '../src/index.js';

test('shared conformance corpus has 500 cases and matching validity', () => {
  const dir = path.resolve(process.cwd(), '..', 'fixtures', 'cases');
  const files = fs.readdirSync(dir).filter(file => file.endsWith('.json')).sort();
  assert.equal(files.length, 500);
  for (const file of files) {
    const payload = JSON.parse(fs.readFileSync(path.join(dir, file), 'utf8'));
    const result = verifyInvoice(payload);
    assert.equal(result.isValid, payload.expected.is_valid, file);
  }
});
