import test from 'node:test';
import assert from 'node:assert/strict';
import { parseXmlInvoice } from '../src/index.js';

test('XML rejects DTD and excessive nesting', () => {
  assert.throws(() => parseXmlInvoice('<!DOCTYPE Invoice><Invoice/>'));
  assert.throws(() => parseXmlInvoice('<!ENTITY x "boom"><Invoice/>'));
  assert.throws(() => parseXmlInvoice('<a>'.repeat(65) + '</a>'.repeat(65)));
});
