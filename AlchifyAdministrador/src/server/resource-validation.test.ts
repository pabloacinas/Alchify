import { describe, expect, it, vi } from 'vitest';
vi.mock('server-only', () => ({}));
import { validateGreetingWav, validateResourceBytes } from './resource-validation';

export function wav() {
  const bytes = Buffer.alloc(48); bytes.write('RIFF'); bytes.writeUInt32LE(40, 4); bytes.write('WAVE', 8); bytes.write('fmt ', 12); bytes.writeUInt32LE(16, 16); bytes.writeUInt16LE(1, 20); bytes.writeUInt16LE(1, 22); bytes.writeUInt32LE(16000, 24); bytes.writeUInt32LE(32000, 28); bytes.writeUInt16LE(2, 32); bytes.writeUInt16LE(16, 34); bytes.write('data', 36); bytes.writeUInt32LE(4, 40); return bytes;
}

describe('resource validation', () => {
  it('accepts a nonempty PCM WAV and rejects malformed or empty audio', () => {
    expect(() => validateGreetingWav(wav())).not.toThrow();
    for (const value of [Buffer.from('RIFF'), Buffer.alloc(100)]) expect(() => validateGreetingWav(value)).toThrow('WAV');
    const value = wav(); value.writeUInt16LE(3, 22); expect(() => validateGreetingWav(value)).toThrow('WAV');
  });
  it('checks prompt placeholders and UTF-8 content before writing Storage', async () => {
    const resource = { resource_type: 'system_prompt' as const, object_path: 'prompts/system.md' };
    await expect(validateResourceBytes(resource, Buffer.from('Hola {restaurant_name}, {{literal}}'))).resolves.toMatchObject({ contentType: 'text/markdown' });
    await expect(validateResourceBytes(resource, Buffer.from('{unsafe}'))).rejects.toThrow('Placeholder');
    await expect(validateResourceBytes(resource, Buffer.from([0xff, 0xfe]))).rejects.toThrow('UTF-8');
  });
  it('rejects an unreadable PDF using the actual parser', async () => {
    await expect(validateResourceBytes({ resource_type: 'context_document', object_path: 'context/menu.pdf' }, Buffer.from('%PDF broken'))).rejects.toThrow('PDF');
  });
  it('extracts text from a valid PDF with the actual parser', async () => {
    const stream = 'BT /F1 12 Tf 10 100 Td (Menu del dia) Tj ET';
    const objects = [
      '<< /Type /Catalog /Pages 2 0 R >>',
      '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
      '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
      '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
      `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`,
    ];
    let pdf = '%PDF-1.4\n'; const offsets = [0];
    objects.forEach((object, index) => { offsets.push(pdf.length); pdf += `${index + 1} 0 obj\n${object}\nendobj\n`; });
    const xref = pdf.length;
    pdf += `xref\n0 6\n0000000000 65535 f \n${offsets.slice(1).map((offset) => `${String(offset).padStart(10, '0')} 00000 n \n`).join('')}trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF`;
    await expect(validateResourceBytes({ resource_type: 'context_document', object_path: 'context/menu.pdf' }, Buffer.from(pdf))).resolves.toMatchObject({ contentType: 'application/pdf', text: 'Menu del dia' });
  });
  it('requires a WAV extension for greeting resources', async () => {
    await expect(validateResourceBytes({ resource_type: 'greeting_audio', object_path: 'audio/greeting.txt' }, wav())).rejects.toThrow('.wav');
  });
});
