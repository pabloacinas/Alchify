import { beforeEach, describe, expect, it, vi } from 'vitest';

const client = vi.hoisted(() => ({ query: vi.fn() }));

vi.mock('server-only', () => ({}));
vi.mock('./auth', () => ({
  requireSession: vi.fn().mockResolvedValue({ id: 1, username: 'admin' }),
  auditContext: vi.fn().mockResolvedValue({ session: { id: 1, username: 'admin' }, metadata: {} }),
}));
vi.mock('./db', () => ({
  query: vi.fn(),
  transaction: vi.fn(async (work: (client: unknown) => Promise<unknown>) => work(client)),
}));
vi.mock('./document-storage', () => ({
  readDocumentObject: vi.fn(),
  writeDocumentObject: vi.fn(),
  deleteDocumentObject: vi.fn(),
}));

import { query } from './db';
import { requireSession } from './auth';
import { readDocumentObject, writeDocumentObject } from './document-storage';
import { createAdminDocument, getAdminDocument, updateAdminDocument } from './documents';

const row = { id: '7', restaurant_id: 'alchi-burger', resource_type: 'context_document', object_path: 'context/grupos.txt', content_type: 'text/plain', enabled: true, required: false, sha256: null };

beforeEach(() => {
  vi.clearAllMocks();
  client.query.mockImplementation(async (sql: string) => {
    if (sql.includes('SELECT id, restaurant_id')) return { rows: [row] };
    return { rows: [] };
  });
});

describe('admin restaurant documents', () => {
  it('scopes a read to the requested restaurant and assistant documents', async () => {
    vi.mocked(query).mockResolvedValueOnce([row]);
    vi.mocked(readDocumentObject).mockResolvedValueOnce({ bytes: Buffer.from('Grupos'), generation: '10', contentType: 'text/plain' });
    const result = await getAdminDocument('alchi-burger', 7);
    expect(result.bytes.toString()).toBe('Grupos');
    expect(vi.mocked(query).mock.calls[0][1]).toEqual([7, 'alchi-burger']);
    expect(vi.mocked(query).mock.calls[0][0]).toContain("resource_type IN ('system_prompt', 'restaurant_instructions', 'context_document')");
  });

  it('does not read a document without an admin session', async () => {
    vi.mocked(requireSession).mockRejectedValueOnce(new Error('No autorizado'));
    await expect(getAdminDocument('alchi-burger', 7)).rejects.toThrow('No autorizado');
    expect(query).not.toHaveBeenCalled();
    expect(readDocumentObject).not.toHaveBeenCalled();
  });

  it('rejects an update when the object version changed', async () => {
    vi.mocked(readDocumentObject).mockResolvedValueOnce({ bytes: Buffer.from('nuevo'), generation: '11', contentType: 'text/plain' });
    await expect(updateAdminDocument('alchi-burger', 7, 'texto', 'a'.repeat(64))).rejects.toThrow('Recarga');
    expect(writeDocumentObject).not.toHaveBeenCalled();
  });

  it('restores the prior object if the database audit fails', async () => {
    const previous = Buffer.from('anterior');
    const version = (await import('node:crypto')).createHash('sha256').update(previous).digest('hex');
    vi.mocked(readDocumentObject).mockResolvedValueOnce({ bytes: previous, generation: '11', contentType: 'text/plain' });
    vi.mocked(writeDocumentObject).mockResolvedValue({ generation: '12' });
    client.query.mockImplementation(async (sql: string) => {
      if (sql.includes('SELECT id, restaurant_id')) return { rows: [row] };
      if (sql.includes('INSERT INTO admin_audit_log')) throw new Error('audit failed');
      return { rows: [] };
    });
    await expect(updateAdminDocument('alchi-burger', 7, 'nuevo', version)).rejects.toThrow('audit failed');
    expect(writeDocumentObject).toHaveBeenNthCalledWith(2, 'alchi-burger', row.object_path, previous, '12', 'text/plain; charset=utf-8');
  });

  it('validates a new filename before accessing the database or bucket', async () => {
    await expect(createAdminDocument('alchi-burger', '../otro.txt', 'texto')).rejects.toThrow('nombre');
    expect(client.query).not.toHaveBeenCalled();
    expect(writeDocumentObject).not.toHaveBeenCalled();
  });

  it('creates a manifest row and audit entry for the chosen restaurant', async () => {
    vi.mocked(writeDocumentObject).mockResolvedValueOnce({ generation: '13' });
    client.query.mockImplementation(async (sql: string) => {
      if (sql.includes('SELECT id FROM restaurantes')) return { rows: [{ id: 'alchi-burger' }] };
      if (sql.includes('INSERT INTO restaurant_resources')) return { rows: [row] };
      return { rows: [] };
    });
    await createAdminDocument('alchi-burger', 'grupos.txt', 'Grupos');
    expect(writeDocumentObject).toHaveBeenCalledWith('alchi-burger', 'context/grupos.txt', Buffer.from('Grupos'), '0', 'text/plain; charset=utf-8');
    const audit = client.query.mock.calls.find(([sql]) => String(sql).includes('INSERT INTO admin_audit_log'));
    expect(audit?.[1]).toContain('alchi-burger');
    expect(audit?.[1]).toContain('document.created');
  });
});
