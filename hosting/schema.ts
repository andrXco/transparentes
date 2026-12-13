import { sqliteTable, text, integer, uniqueIndex, index } from 'drizzle-orm/sqlite-core'

// Every successful command appends one record. Unique sequence detects racing writers.
export const operations=sqliteTable('operations',{
  workspace:text('workspace').notNull(),
  sequence:integer('sequence').notNull(),
  requestKey:text('request_key').notNull(),
  fingerprint:text('fingerprint').notNull(),
  salt:text('salt'),
  subject:text('subject'),
  unit:text('unit').notNull(),
  provider:text('provider'),
  ref:text('ref').notNull(),
  snapshot:text('snapshot').notNull(),
  proof:text('proof'),
  status:text('status').notNull(),
  month:text('month').notNull(),
},t=>[
  uniqueIndex('one_command').on(t.workspace,t.requestKey),
  uniqueIndex('write_version').on(t.workspace,t.sequence),
  uniqueIndex('provider_once').on(t.workspace,t.provider),
  uniqueIndex('one_proof').on(t.proof),
  index('lookup_case').on(t.ref,t.sequence)
])
