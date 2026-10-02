import 'server-only';
import { createHash } from 'node:crypto';
import { CONFIGURATION_BODY_LIMIT, PROMPT_FIELDS, renderTemplate, type RestaurantResource } from '../lib/restaurant-configuration';

export const resourceDigest = (bytes: Buffer) => createHash('sha256').update(bytes).digest('hex');

export function validateGreetingWav(bytes: Buffer) {
  const invalid = () => { throw new Error('El saludo debe ser un WAV PCM válido, no vacío, de uno o dos canales.'); };
  if (bytes.length < 44 || bytes.toString('ascii', 0, 4) !== 'RIFF' || bytes.toString('ascii', 8, 12) !== 'WAVE' || bytes.readUInt32LE(4) + 8 !== bytes.length) invalid();
  let validFormat = false, validData = false, blockAlign = 0;
  for (let offset = 12; offset + 8 <= bytes.length;) {
    const name = bytes.toString('ascii', offset, offset + 4), size = bytes.readUInt32LE(offset + 4), start = offset + 8;
    if (start + size > bytes.length) invalid();
    if (name === 'fmt ') {
      if (size < 16) invalid();
      const channels = bytes.readUInt16LE(start + 2), rate = bytes.readUInt32LE(start + 4), bits = bytes.readUInt16LE(start + 14);
      blockAlign = bytes.readUInt16LE(start + 12);
      validFormat = bytes.readUInt16LE(start) === 1 && [1, 2].includes(channels) && [8, 16, 24, 32].includes(bits) && rate > 0 && blockAlign === channels * bits / 8;
      if (!validFormat) invalid();
    }
    if (name === 'data') { validData = validFormat && size > 0 && size % blockAlign === 0; if (!validData) invalid(); }
    offset = start + size + (size % 2);
  }
  if (!validFormat || !validData) invalid();
}

export async function validateResourceBytes(resource: Pick<RestaurantResource, 'resource_type' | 'object_path'>, bytes: Buffer) {
  if (!bytes.length || bytes.length > CONFIGURATION_BODY_LIMIT) throw new Error('El archivo está vacío o supera 4 MiB.');
  const extension = resource.object_path.split('.').pop()?.toLowerCase();
  if (resource.resource_type === 'greeting_audio') {
    if (extension !== 'wav') throw new Error('Un audio de saludo debe tener extensión .wav.');
    validateGreetingWav(bytes); return { contentType: 'audio/wav', text: '' };
  }
  let text: string, contentType: string;
  if (extension === 'pdf') {
    const { getDocument } = await import('pdfjs-dist/legacy/build/pdf.mjs');
    const loading = getDocument({ data: new Uint8Array(bytes), useSystemFonts: false });
    try {
      const document = await loading.promise;
      if (document.numPages > 200) throw new Error('El PDF supera 200 páginas.');
      const pages: string[] = [];
      for (let page = 1; page <= document.numPages; page++) {
        const content = await (await document.getPage(page)).getTextContent();
        pages.push(content.items.map((item) => 'str' in item ? item.str : '').join(' '));
      }
      text = pages.join('\n'); contentType = 'application/pdf';
    } catch { throw new Error('El PDF no es legible, está protegido o supera 200 páginas.'); }
    finally { await loading.destroy(); }
  } else {
    if (!['txt', 'md'].includes(extension || '')) throw new Error('Usa un archivo TXT, Markdown o PDF para los documentos.');
    try { text = new TextDecoder('utf-8', { fatal: true }).decode(bytes); }
    catch { throw new Error('El texto debe estar codificado en UTF-8.'); }
    if (!text.trim() || text.length > 100_000) throw new Error('El texto debe tener entre 1 y 100.000 caracteres.');
    contentType = extension === 'md' ? 'text/markdown' : 'text/plain';
  }
  if (resource.resource_type === 'system_prompt') {
    if (!text.trim()) throw new Error('El prompt principal está vacío.');
    renderTemplate(text, Object.fromEntries(PROMPT_FIELDS.map((name) => [name, name])));
  }
  return { text, contentType };
}
