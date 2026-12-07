import { collection, doc, serverTimestamp, writeBatch } from 'firebase/firestore'
import { db } from './firebase'
import type { AppRole } from './permissions'

export type AuditAction =
  | 'APPROVE_MEMBER'
  | 'REJECT_MEMBER'
  | 'SUSPEND_MEMBER'
  | 'REACTIVATE_MEMBER'
  | 'CHANGE_ROLE'
  | 'VERIFY_PROFILE'

export interface AuditActor {
  uid: string
  email: string
  role: Extract<AppRole, 'admin' | 'moderator'>
}

export interface AuditTarget {
  uid: string
  email: string
}

export async function recordAdminAction({
  actor,
  target,
  action,
  userUpdates,
  details,
}: {
  actor: AuditActor
  target: AuditTarget
  action: AuditAction
  userUpdates: Record<string, unknown>
  details: string
}) {
  const batch = writeBatch(db)

  const userRef = doc(db, 'users', target.uid)
  batch.update(userRef, {
    ...userUpdates,
    reviewedBy: actor.uid,
    reviewedAt: new Date().toISOString(),
  })

  const auditRef = doc(collection(db, 'auditLogs'))
  batch.set(auditRef, {
    actorUid: actor.uid,
    actorEmail: actor.email,
    actorRole: actor.role,
    action,
    targetUid: target.uid,
    targetEmail: target.email,
    details,
    createdAt: serverTimestamp(),
  })

  await batch.commit()
}