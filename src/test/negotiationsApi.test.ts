import { beforeEach, describe, expect, it, vi } from 'vitest';

const apiMock = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  patch: vi.fn(),
}));

vi.mock('../lib/apiClient', () => ({ api: apiMock }));

import {
  acceptProposal,
  cancelNegotiation,
  createAgreement,
  createNegotiation,
  getAgreementHistory,
  getNegotiationHistory,
  listIncomingAgreements,
  listIncomingNegotiations,
  listMyAgreements,
  listMyNegotiations,
  rejectNegotiation,
  rejectProposal,
  submitProposal,
  updateAgreementStatus,
  withdrawProposal,
} from '../services/negotiationsApi';

beforeEach(() => {
  vi.clearAllMocks();
  apiMock.get.mockResolvedValue({});
  apiMock.post.mockResolvedValue({});
  apiMock.patch.mockResolvedValue({});
});

describe('negotiations API client', () => {
  it('loads farmer and incoming negotiation threads with bounded queries', async () => {
    await listMyNegotiations();
    expect(apiMock.get).toHaveBeenNthCalledWith(1, '/negotiations/mine', {
      page: undefined,
      page_size: 100,
      status: undefined,
    });

    await listIncomingNegotiations({ page: 2, page_size: 25, status: 'agreed' });
    expect(apiMock.get).toHaveBeenNthCalledWith(2, '/negotiations/incoming', {
      page: 2,
      page_size: 25,
      status: 'agreed',
    });
  });

  it('creates and advances negotiation proposal threads', async () => {
    const payload = {
      enquiry_id: 3,
      message: 'Let us discuss terms.',
      initial_proposal: {
        quantity: 500,
        unit: 'kg',
        price_per_unit: 25,
        currency: 'INR',
      },
    };
    await createNegotiation(payload);
    expect(apiMock.post).toHaveBeenCalledWith('/negotiations', payload);

    apiMock.post.mockClear();
    await submitProposal(1, {
      quantity: 2,
      unit: 'quintal',
      price_per_unit: 2600,
      currency: 'INR',
      parent_proposal_id: 11,
    });
    expect(apiMock.post).toHaveBeenCalledWith('/negotiations/1/proposals', {
      quantity: 2,
      unit: 'quintal',
      price_per_unit: 2600,
      currency: 'INR',
      parent_proposal_id: 11,
    });

    apiMock.post.mockClear();
    await acceptProposal(1, 12, { message: 'Accepted.', expected_version: 3 });
    expect(apiMock.post).toHaveBeenCalledWith(
      '/negotiations/1/proposals/12/accept',
      { message: 'Accepted.', expected_version: 3 },
    );

    apiMock.post.mockClear();
    await rejectProposal(1, 12, {
      reason: 'Above our price band.',
      expected_version: 4,
    });
    expect(apiMock.post).toHaveBeenCalledWith(
      '/negotiations/1/proposals/12/reject',
      { reason: 'Above our price band.', expected_version: 4 },
    );

    apiMock.post.mockClear();
    await withdrawProposal(1, 12);
    expect(apiMock.post).toHaveBeenCalledWith(
      '/negotiations/1/proposals/12/withdraw',
      {},
    );

    apiMock.post.mockClear();
    await cancelNegotiation(1, { reason: 'Crop unavailable.' });
    expect(apiMock.post).toHaveBeenCalledWith('/negotiations/1/cancel', {
      reason: 'Crop unavailable.',
    });

    apiMock.post.mockClear();
    await rejectNegotiation(1, { reason: 'No longer required.' });
    expect(apiMock.post).toHaveBeenCalledWith('/negotiations/1/reject', {
      reason: 'No longer required.',
    });
  });

  it('loads append-only negotiation history', async () => {
    await getNegotiationHistory(7);
    expect(apiMock.get).toHaveBeenCalledWith('/negotiations/7/history');
  });

  it('loads farmer and incoming agreements with status filters', async () => {
    await listMyAgreements({ status: 'draft' });
    expect(apiMock.get).toHaveBeenNthCalledWith(1, '/agreements/mine', {
      page: undefined,
      page_size: 100,
      status: 'draft',
    });

    await listIncomingAgreements({ page: 3, page_size: 10 });
    expect(apiMock.get).toHaveBeenNthCalledWith(2, '/agreements/incoming', {
      page: 3,
      page_size: 10,
      status: undefined,
    });
  });

  it('records an agreement explicitly and updates its status', async () => {
    await createAgreement({
      negotiation_id: 1,
      note: 'Both parties reviewed the recorded terms.',
      expected_version: 5,
    });
    expect(apiMock.post).toHaveBeenCalledWith('/agreements', {
      negotiation_id: 1,
      note: 'Both parties reviewed the recorded terms.',
      expected_version: 5,
    });

    await updateAgreementStatus(9, {
      status: 'disputed',
      reason: 'Recorded quantity differs.',
      message: 'Under review.',
      expected_version: 2,
    });
    expect(apiMock.patch).toHaveBeenCalledWith('/agreements/9/status', {
      status: 'disputed',
      reason: 'Recorded quantity differs.',
      message: 'Under review.',
      expected_version: 2,
    });
  });

  it('loads agreement history', async () => {
    await getAgreementHistory(9);
    expect(apiMock.get).toHaveBeenCalledWith('/agreements/9/history');
  });
});
