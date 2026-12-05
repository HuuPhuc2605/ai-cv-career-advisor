# Workflow schema on Supabase

Run `migrations/202610060001_create_workflow_tables.sql` in the Supabase SQL Editor for the intended project. It maps the four current JPA entities, uses timestamptz for Instant and bigint identity for Long IDs. Enum values use varchar with CHECK constraints. Computed getProgress() has no database column.

This is an atomic fresh install: it fails if a target table already exists, rather than modifying existing tables. Child task_id columns reference workflows. user_id remains opaque for pseudonymization; cv_id has no FK until the Parser-owned schema is verified.

RLS is enabled, anon/authenticated access is revoked, and service_role receives backend access. No frontend access policies are created.

A Data API secret key cannot create tables through PostgREST. Automatic DDL needs an authenticated management connection. As of 2026-10-06, this migration has NOT been applied: the key returns HTTP 401 Invalid API key and no management connection is available. Missing tables do not explain Invalid API key.

Creating these tables does not switch the Java JPA repositories to REST/RPC. That implementation remains outstanding; transactional state/history changes must use RPC when moving to the Data API.

## HTTP implementation update

Apply both migrations in order. Java repositories now use REST and RPC; see ../architecture/supabase-database-setup.md. Earlier notes about JPA repositories being unchanged are superseded. Remote application remains blocked by credentials/management access.

## Workflow primary key update - 2026-10-06

User requested workflows.id instead of workflows.task_id. PostgREST workflow filters/order/JSON mapping and fresh-install SQL/RPC now use id. API/event taskId remains the correlation identifier, mapped to workflows.id; child tables retain task_id referencing workflows.id. data.sql already defines workflows.id; its other legacy schema differences are not migrated here. No remote DDL was executed. This supersedes earlier workflow primary key task_id decisions.
