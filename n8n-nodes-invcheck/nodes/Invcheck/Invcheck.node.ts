import type { IExecuteFunctions, INodeExecutionData, INodeType, INodeTypeDescription } from 'n8n-workflow';

export class Invcheck implements INodeType {
  description: INodeTypeDescription = {
    displayName: 'invcheck', name: 'invcheck', group: ['transform'], version: 1,
    description: 'Verify extracted invoice JSON', defaults: { name: 'invcheck' },
    inputs: ['main'], outputs: ['main'], properties: [
      { displayName: 'Invoice JSON', name: 'invoice', type: 'json', default: '{}', required: true },
    ],
  };
  async execute(this: IExecuteFunctions): Promise<INodeExecutionData[][]> {
    const items = this.getInputData();
    return [items.map(item => ({ json: { ...item.json, invcheck: { status: 'delegated', message: 'Install invcheck and call verifyInvoice in your workflow runtime.' } } }))];
  }
}
