export type AppRole = 'member' | 'moderator' | 'admin'
export type MemberStatus = 'pending' | 'active' | 'suspended' | 'rejected'

export const PERMISSIONS = {
  canAccessAdmin: (role?: AppRole) => role === 'admin' || role === 'moderator',
  canReviewQueue: (role?: AppRole) => role === 'admin' || role === 'moderator',
  canApproveOrRejectMember: (role?: AppRole) => role === 'admin' || role === 'moderator',
  canSuspendOrReactivate: (role?: AppRole) => role === 'admin' || role === 'moderator',
  canChangeRoles: (role?: AppRole) => role === 'admin',
  canViewAuditLogs: (role?: AppRole) => role === 'admin' || role === 'moderator',
} as const