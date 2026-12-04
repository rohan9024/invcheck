import type { IExecuteFunctions, INodeExecutionData, INodeType, INodeTypeDescription } from 'n8n-workflow';
import { verifyInvoice, suggestPatches, applyPatches, matchDocuments, verifyQrPayload } from '../../../typescript/src/index.js';

export class Invcheck implements INodeType {
  description: INodeTypeDescription = {
    displayName: 'invcheck', name: 'invcheck', group: ['transform'], version: 1,
    description: 'Verify and safely repair extracted financial documents', defaults: { name: 'invcheck' },
    inputs: ['main'], outputs: ['main'], usableAsTool: true,
    properties: [
      { displayName: 'Operation', name: 'operation', type: 'options', options: [{ name: 'Verify', value: 'verify' }, { name: 'Suggest Patches', value: 'suggest' }, { name: 'Apply Patches', value: 'apply' }, { name: 'Match Documents', value: 'match' }, { name: 'Verify QR', value: 'qr' }], default: 'verify' },
      { displayName: 'Invoice JSON', name: 'invoice', type: 'json', default: '{}', required: true },
      { displayName: 'Purchase Order JSON', name: 'purchaseOrder', type: 'json', default: '{}', displayOptions: { show: { operation: ['match'] } } },
      { displayName: 'Goods Receipt JSON', name: 'goodsReceipt', type: 'json', default: '{}', displayOptions: { show: { operation: ['match'] } } },
      { displayName: 'QR Payload', name: 'qrPayload', type: 'string', default: '', displayOptions: { show: { operation: ['qr'] } } },
    ],
  };
  async execute(this: IExecuteFunctions): Promise<INodeExecutionData[][]> {
    return [this.getInputData().map(item => {
      const operation = this.getNodeParameter('operation', 0) as string;
      const invoice = this.getNodeParameter('invoice', 0) as Record<string, unknown>;
      let result: unknown;
      if (operation === 'suggest') result = suggestPatches(invoice);
      else if (operation === 'apply') result = applyPatches(invoice, suggestPatches(invoice));
      else if (operation === 'match') result = matchDocuments(invoice, this.getNodeParameter('purchaseOrder', 0) as Record<string, unknown>, this.getNodeParameter('goodsReceipt', 0) as Record<string, unknown>);
      else if (operation === 'qr') result = verifyQrPayload(String(this.getNodeParameter('qrPayload', 0)), invoice);
      else result = verifyInvoice(invoice);
      return { json: { ...item.json, invcheck: result } };
    })];
  }
}
