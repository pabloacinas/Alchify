import 'server-only';

import { verify, hash } from '@node-rs/argon2';
import { SignJWT, jwtVerify } from 'jose';
import { cookies, headers } from 'next/headers';
import { redirect } from 'next/navigation';

import { query, transaction } from './db';

const COOKIE = 'alchify_admin_session';
const encoder = new TextEncoder();

function sessionSecret() {
  const secret = process.env.ADMIN_SESSION_SECRET;
  if (!secret || secret.length < 32) throw new Error('ADMIN_SESSION_SECRET debe tener al menos 32 caracteres');
  return encoder.encode(secret);
}

export type AdminSession = { id: number; username: string; sessionVersion: number };

export async function createSession(user: { id: number; username: string; session_version: number }) {
  const token = await new SignJWT({ username: user.username, sv: user.session_version })
    .setProtectedHeader({ alg: 'HS256' })
    .setSubject(String(user.id))
    .setIssuedAt()
    .setExpirationTime('8h')
    .sign(sessionSecret());
  const store = await cookies();
  store.set(COOKIE, token, { httpOnly: true, secure: process.env.NODE_ENV === 'production', sameSite: 'strict', path: '/', maxAge: 8 * 60 * 60 });
}

export async function getSession(): Promise<AdminSession | null> {
  const token = (await cookies()).get(COOKIE)?.value;
  if (!token) return null;
  try {
    const { payload } = await jwtVerify(token, sessionSecret());
    const id = Number(payload.sub);
    const sessionVersion = Number(payload.sv);
    if (!Number.isInteger(id) || !Number.isInteger(sessionVersion)) return null;
    const rows = await query<{ id: number; username: string; session_version: number }>(
      'SELECT id, username, session_version FROM admin_users WHERE id = $1 AND active = true',
      [id],
    );
    const user = rows[0];
    return user && user.session_version === sessionVersion ? { id: user.id, username: user.username, sessionVersion: user.session_version } : null;
  } catch {
    return null;
  }
}

export async function requireSession() {
  const session = await getSession();
  if (!session) redirect('/login');
  return session;
}

export async function logout() {
  const session = await getSession();
  if (session) {
    await transaction(async (client) => {
      await client.query('UPDATE admin_users SET session_version = session_version + 1, updated_at = now() WHERE id = $1', [session.id]);
      await client.query(
        `INSERT INTO admin_audit_log (admin_user_id, username_snapshot, action, entity_type, entity_id, metadata)
         VALUES ($1, $2, 'auth.logout', 'admin_user', $3, '{}'::jsonb)`,
        [session.id, session.username, String(session.id)],
      );
    });
  }
  (await cookies()).delete(COOKIE);
}

export async function login(username: string, password: string) {
  const normalized = username.trim().toLowerCase();
  const user = await transaction(async (client) => {
    const rows = await client.query<{
      id: number; username: string; password_hash: string; active: boolean;
      failed_login_attempts: number; locked_until: string | null; session_version: number;
    }>(
      'SELECT id, username, password_hash, active, failed_login_attempts, locked_until, session_version FROM admin_users WHERE username = $1 FOR UPDATE',
      [normalized],
    );
    const found = rows.rows[0];
    const now = new Date();
    if (!found || !found.active || (found.locked_until && new Date(found.locked_until) > now)) return null;
    const valid = await verify(found.password_hash, password);
    if (!valid) {
      await client.query(
        `UPDATE admin_users SET failed_login_attempts = failed_login_attempts + 1,
          locked_until = CASE WHEN failed_login_attempts + 1 >= 5 THEN now() + interval '15 minutes' ELSE locked_until END,
          updated_at = now() WHERE id = $1`,
        [found.id],
      );
      await client.query(
        `INSERT INTO admin_audit_log (admin_user_id, username_snapshot, action, entity_type, entity_id, metadata)
         VALUES ($1, $2, 'auth.login_failed', 'admin_user', $3, $4::jsonb)`,
        [found.id, normalized, String(found.id), JSON.stringify({ failed_attempt: found.failed_login_attempts + 1 })],
      );
      return null;
    }
    await client.query('UPDATE admin_users SET failed_login_attempts = 0, locked_until = NULL, last_login_at = now(), updated_at = now() WHERE id = $1', [found.id]);
    await client.query(
      `INSERT INTO admin_audit_log (admin_user_id, username_snapshot, action, entity_type, entity_id, metadata)
       VALUES ($1, $2, 'auth.login_success', 'admin_user', $3, '{}'::jsonb)`,
      [found.id, normalized, String(found.id)],
    );
    return found;
  });
  if (!user) return false;
  await createSession(user);
  return true;
}

export async function auditContext() {
  const session = await requireSession();
  const requestHeaders = await headers();
  return {
    session,
    metadata: {
      user_agent: requestHeaders.get('user-agent')?.slice(0, 300) ?? null,
      forwarded_for: requestHeaders.get('x-forwarded-for')?.split(',')[0]?.trim() ?? null,
    },
  };
}

export async function updatePassword(currentPassword: string, newPassword: string) {
  const { session, metadata } = await auditContext();
  const passwordHash = await hash(newPassword);
  await transaction(async (client) => {
    const rows = await client.query<{ password_hash: string }>('SELECT password_hash FROM admin_users WHERE id = $1 FOR UPDATE', [session.id]);
    if (!rows.rows[0] || !(await verify(rows.rows[0].password_hash, currentPassword))) throw new Error('La contraseña actual no es correcta');
    await client.query('UPDATE admin_users SET password_hash = $1, session_version = session_version + 1, updated_at = now() WHERE id = $2', [passwordHash, session.id]);
    await client.query(
      `INSERT INTO admin_audit_log (admin_user_id, username_snapshot, action, entity_type, entity_id, before_snapshot, after_snapshot, metadata)
       VALUES ($1, $2, 'admin.password_changed', 'admin_user', $3, '{}'::jsonb, '{}'::jsonb, $4::jsonb)`,
      [session.id, session.username, String(session.id), JSON.stringify(metadata)],
    );
  });
  await logout();
}
