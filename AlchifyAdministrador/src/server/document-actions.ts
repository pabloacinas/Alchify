'use server';

import { revalidatePath } from 'next/cache';
import { createAdminDocument, deleteAdminDocument, updateAdminDocument } from './documents';

function value(form: FormData, name: string) { return String(form.get(name) ?? ''); }
function message(error: unknown) { return error instanceof Error ? error.message : 'No se pudo completar la operación.'; }

export async function createAdminDocumentAction(form: FormData) {
  const restaurantId = value(form, 'restaurantId');
  try {
    const document = await createAdminDocument(restaurantId, value(form, 'filename'), value(form, 'content'));
    revalidatePath(`/restaurantes/${restaurantId}`);
    return { ok: true, id: document.id };
  } catch (error) { return { error: message(error) }; }
}

export async function updateAdminDocumentAction(form: FormData) {
  const restaurantId = value(form, 'restaurantId');
  const documentId = Number(value(form, 'documentId'));
  try {
    const document = await updateAdminDocument(restaurantId, documentId, value(form, 'content'), value(form, 'version'));
    revalidatePath(`/restaurantes/${restaurantId}`);
    return { ok: true, version: document.sha256 ?? '' };
  } catch (error) { return { error: message(error) }; }
}

export async function deleteAdminDocumentAction(form: FormData) {
  const restaurantId = value(form, 'restaurantId');
  const documentId = Number(value(form, 'documentId'));
  try {
    await deleteAdminDocument(restaurantId, documentId, value(form, 'version'));
    revalidatePath(`/restaurantes/${restaurantId}`);
    return { ok: true };
  } catch (error) { return { error: message(error) }; }
}
